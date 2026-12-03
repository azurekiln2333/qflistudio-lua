/* Hosted-only white-box regressions for narrow races that need deterministic
   scheduling. Production driver has no test hooks or additional wire keys. */
#include <sys/types.h>
#include <sys/wait.h>
static pid_t hosted_waitpid(pid_t child, int *status, int options);
#define waitpid hosted_waitpid
#define main qfli_driver_program_main
#include "driver.c"
#undef main
#undef waitpid

static int defer_reap;
static pid_t deferred_child;
static unsigned nonblocking_reaps;

static void unit_require(int okay, const char *message) {
  if (!okay) { fprintf(stderr, "%s\n", message); exit(1); }
}

static pid_t hosted_waitpid(pid_t child, int *status, int options) {
  unit_require(options & WNOHANG, "Driver attempted an unbounded worker reap");
  ++nonblocking_reaps;
  if (defer_reap) { deferred_child = child; return 0; }
  return waitpid(child, status, options);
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
  cancelled = 0; nonblocking_reaps = 0; deferred_child = -1; defer_reap = 1;
  int64_t started = monotonic_ms();
  int code = execute(&r, &writer, started + 50);
  int64_t elapsed = monotonic_ms() - started;
  defer_reap = 0;
  unit_require(dup2(saved, STDOUT_FILENO) >= 0, "Cannot restore unit stdout"); close(saved);
  /* The syscall shim withholds reap confirmation despite a killed child. */
  unit_require(code == 124 && elapsed < 3500 && nonblocking_reaps > 1 && deferred_child > 0,
               "Worker cleanup escaped its bounded WNOHANG budget");
  int status = 0, reaped = 0; int64_t until = monotonic_ms() + 2000;
  while (monotonic_ms() < until) {
    pid_t found = waitpid(deferred_child, &status, WNOHANG);
    if (found == deferred_child) { reaped = 1; break; }
    unit_require(found >= 0 || errno == EINTR, "Cannot reclaim deferred unit child");
    struct timespec pause = {0, 1000000}; (void)nanosleep(&pause, NULL);
  }
  unit_require(reaped, "Deferred unit child did not exit after SIGKILL");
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
  bounded_reap_case(root);
  close(root); unit_require(!rmdir(directory), "Cannot retire owned unit directory");
}
