/* Hosted-only white-box regressions for narrow races that need deterministic
   scheduling. Production driver has no test hooks or additional wire keys. */
#include <fcntl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
static pid_t hosted_waitpid(pid_t child, int *status, int options);
static pid_t hosted_fork(void);
static int hosted_dup2(int source, int target);
static int hosted_pipe2(int descriptors[2], int flags);
static ssize_t hosted_read(int fd, void *buffer, size_t size);
#define waitpid hosted_waitpid
#define fork hosted_fork
#define dup2 hosted_dup2
#define pipe2 hosted_pipe2
#define read hosted_read
#define main qfli_driver_program_main
#include "driver.c"
#undef main
#undef read
#undef pipe2
#undef dup2
#undef fork
#undef waitpid

static int defer_reap;
static pid_t deferred_child;
static unsigned nonblocking_reaps;
static int close_worker_streams;
static pid_t fixture_parent;
static pid_t fixture_worker_pid = -1;
static int fixture_worker_reaped;
static int64_t fixture_deadline;
static int64_t fixture_cleanup_deadline;
static unsigned runtime_pipe_count;
static int runtime_stdout_read = -1, runtime_stderr_read = -1, runtime_result_read = -1;
static int runtime_result_write = -1;
static unsigned runtime_eof_mask;
static int fixture_project_fd = -1;
static int lua_loop_marker_seen;
static int worker_alive_after_stream_eof;

static pid_t hosted_fork(void) {
  pid_t child = fork();
  if (child > 0 && (close_worker_streams || defer_reap)) {
    fixture_worker_pid = child;
    fixture_worker_reaped = 0;
    fixture_cleanup_deadline = 0;
  }
  return child;
}

static int hosted_dup2(int source, int target) {
  int result = dup2(source, target);
  if (result >= 0 && close_worker_streams && getpid() != fixture_parent &&
      (target == STDOUT_FILENO || target == STDERR_FILENO)) {
    if (close(target)) _exit(91);
    /* The worker owns this descriptor after fork. Close it before the Lua
       loop so result EOF also proves that the worker need not write a result. */
    if (runtime_result_write >= 0) {
      if (close(runtime_result_write)) _exit(92);
      runtime_result_write = -1;
    }
  }
  return result;
}

static int hosted_pipe2(int descriptors[2], int flags) {
  int result = pipe2(descriptors, flags);
  if (result == 0 && close_worker_streams) {
    /* execute() creates stdin, stdout, stderr and result pipes in that order. */
    if (runtime_pipe_count == 1) runtime_stdout_read = descriptors[0];
    if (runtime_pipe_count == 2) runtime_stderr_read = descriptors[0];
    if (runtime_pipe_count == 3) {
      runtime_result_read = descriptors[0]; runtime_result_write = descriptors[1];
    }
    ++runtime_pipe_count;
  }
  return result;
}

static ssize_t hosted_read(int fd, void *buffer, size_t size) {
  ssize_t result = read(fd, buffer, size);
  if (result == 0 && close_worker_streams) {
    if (fd == runtime_stdout_read) runtime_eof_mask |= 1u;
    if (fd == runtime_stderr_read) runtime_eof_mask |= 2u;
    if (fd == runtime_result_read) runtime_eof_mask |= 4u;
  }
  return result;
}

static int retire_fixture_worker(void) {
  if (fixture_worker_pid <= 0 || fixture_worker_reaped) return 1;
  int status, killed = 0;
  if (!fixture_cleanup_deadline) fixture_cleanup_deadline = monotonic_ms() + 2000;
  while (monotonic_ms() < fixture_cleanup_deadline) {
    pid_t found = waitpid(fixture_worker_pid, &status, WNOHANG);
    if (found == fixture_worker_pid || (found < 0 && errno == ECHILD)) {
      fixture_worker_reaped = 1;
      return 1;
    }
    if (found < 0 && errno != EINTR) return 0;
    if (!found && !killed) {
      if (kill(fixture_worker_pid, SIGKILL) && errno != ESRCH) return 0;
      killed = 1;
    }
    struct timespec pause = {0, 1000000}; (void)nanosleep(&pause, NULL);
  }
  return 0;
}

static void unit_require(int okay, const char *message) {
  if (!okay) {
    if (!retire_fixture_worker()) fprintf(stderr, "Fixture worker exceeded its cleanup budget\n");
    fprintf(stderr, "%s\n", message); exit(1);
  }
}

static pid_t hosted_waitpid(pid_t child, int *status, int options) {
  unit_require(options & WNOHANG, "Driver attempted an unbounded worker reap");
  ++nonblocking_reaps;
  if (defer_reap) { deferred_child = child; return 0; }
  pid_t result = waitpid(child, status, options);
  if (result > 0 && result == fixture_worker_pid) fixture_worker_reaped = 1;
  if (close_worker_streams && result == 0) {
    struct stat marker;
    if (fixture_project_fd >= 0 &&
        !fstatat(fixture_project_fd, "worker-loop", &marker, AT_SYMLINK_NOFOLLOW))
      lua_loop_marker_seen = 1;
    if (runtime_eof_mask == 7u && lua_loop_marker_seen && monotonic_ms() < fixture_deadline)
      worker_alive_after_stream_eof = 1;
  }
  return result;
}

static void fixture_file(int root, const char *path, const char *bytes) {
  int fd = openat(root, path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
  unit_require(fd >= 0 && write_bytes(fd, bytes, strlen(bytes)), "Cannot write owned unit fixture");
  unit_require(!close(fd), "Cannot close owned unit fixture");
}

static void expect_code(const char *actual, const char *expected) {
  unit_require(actual && !strcmp(actual, expected), "Unexpected snapshot validation result");
}

static void snapshot_read_cases(int root) {
  Request r = {0}; r.project_fd = root;
  fixture_file(root, "main.lua", "io.write('old')");
  fixture_file(root, "input.txt", "first");
  fixture_file(root, "alternate.lua", "io.write('new')");
  int retained = open_beneath(root, "main.lua", O_RDONLY);
  unit_require(retained >= 0, "Cannot retain original entry fixture");
  unit_require(!renameat(root, "main.lua", root, "saved.lua") &&
               !renameat(root, "alternate.lua", root, "main.lua"), "Cannot replace entry fixture");
  int64_t deadline = monotonic_ms() + 10000;
  unit_require(!snapshot_check(&r, 0, deadline), "Cannot inventory replacement tree");
  unsigned char *bytes = NULL; size_t size = 0;
  expect_code(read_snapshot_regular(&r, "main.lua", retained, &bytes, &size, SOURCE_LIMIT, deadline),
              "payload_integrity");
  close(retained);
  /* Both tree scans see the new path, so a post scan alone misses the old fd. */
  unit_require(!snapshot_check(&r, 1, deadline), "Stable replacement tree should verify");
  int current = open_beneath(root, "main.lua", O_RDONLY);
  unit_require(current >= 0 && !read_snapshot_regular(&r, "main.lua", current, &bytes, &size, SOURCE_LIMIT, deadline),
               "Matching snapshot entry was rejected");
  unit_require(size == strlen("io.write('new')") && !memcmp(bytes, "io.write('new')", size),
               "Wrong entry bytes read");
  free(bytes); bytes = NULL; close(current);

  /* Same inode/stat tuple is not enough: verify the actual consumed digest. */
  SnapshotFile *entry = NULL;
  for (size_t i = 0; i < r.snapshot_count; ++i)
    if (!strcmp(r.snapshot[i].path, "main.lua")) entry = &r.snapshot[i];
  unit_require(entry != NULL, "Entry missing from unit inventory");
  char original = entry->sha256[0]; entry->sha256[0] = original == '0' ? '1' : '0';
  current = open_beneath(root, "main.lua", O_RDONLY);
  expect_code(read_snapshot_regular(&r, "main.lua", current, &bytes, &size, SOURCE_LIMIT, deadline),
              "payload_integrity");
  unit_require(!bytes && !size, "Mismatching bytes were retained");
  entry->sha256[0] = original; close(current);

  /* Fallback input uses the same identity/digest binding as the entry. */
  int fallback = open_beneath(root, "input.txt", O_RDONLY);
  unit_require(!renameat(root, "input.txt", root, "input.saved"), "Cannot move fallback fixture");
  fixture_file(root, "input.txt", "second");
  int changed = open_beneath(root, "input.txt", O_RDONLY);
  expect_code(read_snapshot_regular(&r, "input.txt", changed, &bytes, &size, INPUT_LIMIT, deadline),
              "payload_integrity");
  close(changed); close(fallback);
  free(r.snapshot);
  unit_require(!unlinkat(root, "main.lua", 0) && !unlinkat(root, "saved.lua", 0) &&
               !unlinkat(root, "input.txt", 0) && !unlinkat(root, "input.saved", 0), "Cannot retire unit fixtures");
}

static void closed_worker_stream_timeout_case(int root) {
  Request r = {0};
  r.project_fd = root; r.output_fd = root; r.assets_fd = dup(root);
  r.entry_fd = -1; r.artifact_fd = r.temp_fd = -1;
  const char json[] = "{\"sessionId\":\"0123456789abcdef0123456789abcdef\",\"entry\":\"main.lua\"}";
  unit_require(qj_parse(&r.json, (const unsigned char *)json, sizeof(json) - 1), "Cannot parse closed-stream envelope");
  r.root = &r.json.nodes[r.json.root];
  r.session = qj_get(&r.json, r.root, "sessionId"); r.entry = qj_get(&r.json, r.root, "entry");
  r.source = (unsigned char *)
      "debug.sethook(function() local f=assert(io.open('worker-loop','w')); "
      "assert(f:close()); debug.sethook() end,'',1000); while true do end";
  r.source_size = strlen((char *)r.source);
  r.input = (unsigned char *)"";
  Writer writer = {0}; writer.request = &r;
  FILE *capture = tmpfile(); int saved = dup(STDOUT_FILENO);
  unit_require(capture && saved >= 0 && dup2(fileno(capture), STDOUT_FILENO) >= 0,
               "Cannot capture closed-stream terminal");

  fixture_parent = getpid(); fixture_project_fd = root; runtime_pipe_count = 0;
  fixture_worker_pid = -1; fixture_worker_reaped = 0;
  runtime_stdout_read = runtime_stderr_read = runtime_result_read = runtime_result_write = -1;
  runtime_eof_mask = 0;
  lua_loop_marker_seen = 0; worker_alive_after_stream_eof = 0; close_worker_streams = 1;
  cancelled = 0; nonblocking_reaps = 0;
  int64_t started = monotonic_ms();
  fixture_deadline = started + 1000;
  int code = execute(&r, &writer, fixture_deadline);
  int64_t elapsed = monotonic_ms() - started;
  close_worker_streams = 0;
  /* Keep test ownership even if execute regresses and returns before reaping. */
  int retired = retire_fixture_worker();

  unit_require(dup2(saved, STDOUT_FILENO) >= 0, "Cannot restore closed-stream stdout");
  close(saved);
  unit_require(retired && fixture_worker_pid > 0 && fixture_worker_reaped,
               "Cannot retire closed-stream worker within the fixture cleanup budget");
  unit_require(code == 124 && elapsed >= 1000 && elapsed < 3500,
               "Live Lua worker did not report the actual execution deadline");
  unit_require(runtime_pipe_count == 4 && runtime_stdout_read >= 0 && runtime_stderr_read >= 0 &&
               runtime_result_read >= 0 && runtime_eof_mask == 7u && lua_loop_marker_seen &&
               worker_alive_after_stream_eof,
               "All three runtime pipes must reach EOF with the Lua loop running before its deadline");
  unit_require(!fseek(capture, 0, SEEK_SET), "Cannot read closed-stream terminal");
  unsigned char frame[1024]; size_t frame_size = fread(frame, 1, sizeof(frame), capture);
  QjDocument terminal_json;
  unit_require(frame_size > 0 && frame_size < sizeof(frame) &&
               qj_parse(&terminal_json, frame, frame_size), "Closed-stream terminal is not JSON");
  const QjNode *terminal_root = &terminal_json.nodes[terminal_json.root];
  const QjNode *exit_code = qj_get(&terminal_json, terminal_root, "exitCode");
  unit_require(qj_equal(qj_get(&terminal_json, terminal_root, "event"), "error") &&
               qj_equal(qj_get(&terminal_json, terminal_root, "code"), "timeout") &&
               exit_code && exit_code->integer_valid && exit_code->integer == 124,
               "Closed-stream worker did not emit its typed timeout terminal");
  qj_free(&terminal_json);
  unit_require(!unlinkat(root, "worker-loop", 0), "Cannot retire Lua loop rendezvous file");
  fixture_project_fd = -1;
  fclose(capture); close(r.assets_fd); qj_free(&r.json);
}

static void bounded_reap_case(int root) {
  Request r = {0};
  r.project_fd = root; r.output_fd = root; r.assets_fd = dup(root);
  r.entry_fd = -1; r.artifact_fd = r.temp_fd = -1;
  const char json[] = "{\"sessionId\":\"0123456789abcdef0123456789abcdef\",\"entry\":\"main.lua\"}";
  unit_require(qj_parse(&r.json, (const unsigned char *)json, sizeof(json) - 1), "Cannot parse unit envelope");
  r.root = &r.json.nodes[r.json.root];
  r.session = qj_get(&r.json, r.root, "sessionId"); r.entry = qj_get(&r.json, r.root, "entry");
  r.source = (unsigned char *)"while true do end"; r.source_size = strlen((char *)r.source);
  r.input = (unsigned char *)"";
  Writer writer = {0}; writer.request = &r;
  FILE *capture = tmpfile(); int saved = dup(STDOUT_FILENO);
  unit_require(capture && saved >= 0 && dup2(fileno(capture), STDOUT_FILENO) >= 0, "Cannot capture unit terminal");
  fixture_worker_pid = -1; fixture_worker_reaped = 0;
  cancelled = 0; nonblocking_reaps = 0; deferred_child = -1; defer_reap = 1;
  int64_t started = monotonic_ms();
  int code = execute(&r, &writer, started + 50);
  int64_t elapsed = monotonic_ms() - started;
  defer_reap = 0;
  int retired = retire_fixture_worker();
  unit_require(dup2(saved, STDOUT_FILENO) >= 0, "Cannot restore unit stdout"); close(saved);
  /* The syscall shim withholds reap confirmation despite a killed child. */
  unit_require(code == 124 && elapsed < 3500 && nonblocking_reaps > 1 && deferred_child > 0,
               "Worker cleanup escaped its bounded WNOHANG budget");
  unit_require(retired && fixture_worker_pid == deferred_child && fixture_worker_reaped,
               "Deferred unit child did not exit within the fixture cleanup budget");
  fclose(capture); close(r.assets_fd); qj_free(&r.json);
}

void qfli_driver_unit_tests(void) {
  unit_require(getenv("GITHUB_ACTIONS") && !strcmp(getenv("GITHUB_ACTIONS"), "true"),
               "Driver unit fixtures are hosted-only");
  char directory[] = "/tmp/qfli-driver-unit-XXXXXX";
  unit_require(mkdtemp(directory) != NULL, "Cannot create owned unit directory");
  int root = open(directory, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  unit_require(root >= 0, "Cannot open owned unit directory");
  snapshot_read_cases(root);
  closed_worker_stream_timeout_case(root);
  bounded_reap_case(root);
  close(root); unit_require(!rmdir(directory), "Cannot retire owned unit directory");
}
