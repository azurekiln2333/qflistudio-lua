#include "strict_json.h"
#include "sha256.h"
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define PROTOCOL "qfli-toolchain/1"
#define PACKAGE "com.azurekiln.qfli.script.toolchain"
#define REQUEST_LIMIT 65536u
#define INPUT_LIMIT 1048576u
#define SOURCE_LIMIT 33554432u
#define SNAPSHOT_FILES 4096u
#define PROJECT_COMPONENTS 64u
#define ARTIFACT_LIMIT 33554432u
#define TEXT_LIMIT 131072u
#define TRANSPORT_LIMIT 1048576u
#define EVENT_LIMIT 8192u
#define TEXT_CHUNK 4096u
#define FRAME_LIMIT 65536u
#define RESULT_MAGIC UINT32_C(0x51464c49)

#if defined(__aarch64__)
#define DRIVER_ABI "arm64-v8a"
#elif defined(__x86_64__)
#define DRIVER_ABI "x86_64"
#else
#error Unsupported toolchain architecture
#endif

static volatile sig_atomic_t cancelled;
static void cancel_signal(int number) { (void)number; cancelled = 1; }

static int64_t monotonic_ms(void) {
  struct timespec now;
  /* A missing monotonic clock cannot grant an unlimited execution budget. */
  if (clock_gettime(CLOCK_MONOTONIC, &now)) return INT64_MAX / 4;
  return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static int nonblocking(int fd) {
  int flags = fcntl(fd, F_GETFL);
  return flags >= 0 && fcntl(fd, F_SETFL, flags | O_NONBLOCK) == 0;
}

static int write_bytes(int fd, const void *bytes, size_t size) {
  const unsigned char *p = bytes;
  while (size) {
    ssize_t n = write(fd, p, size);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return 0;
    p += (size_t)n; size -= (size_t)n;
  }
  return 1;
}

static int lower_hex(const QjNode *n, size_t size) {
  if (!qj_cstring(n) || n->length != size) return 0;
  for (size_t i = 0; i < size; ++i) {
    unsigned char c = (unsigned char)n->text[i];
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return 0;
  }
  return 1;
}

static int decimal_version(const QjNode *n) {
  if (!qj_cstring(n) || !n->length || n->length > 19 || n->text[0] < '1' || n->text[0] > '9') return 0;
  uint64_t value = 0;
  for (size_t i = 0; i < n->length; ++i) {
    unsigned char c = (unsigned char)n->text[i];
    if (c < '0' || c > '9' || value > ((uint64_t)INT64_MAX - (c - '0')) / 10) return 0;
    value = value * 10 + c - '0';
  }
  return 1;
}

/* Amendment 5: decoded fullmatch [A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+,
   3..223 UTF-8 bytes, at least two nonempty letter-leading segments. JSON
   escapes are already decoded into n->text. The accepted alphabet is ASCII,
   so the decoded byte count is also the character count. No trimming, folding,
   normalization or truncation. */
static int package_name(const QjNode *n) {
  if (!qj_cstring(n) || n->length < 3 || n->length > 223) return 0;
  int at_start = 1, dots = 0;
  for (size_t i = 0; i < n->length; ++i) {
    unsigned char c = (unsigned char)n->text[i];
    int letter = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
    if (c == '.') {
      if (at_start) return 0;
      at_start = 1; ++dots;
    } else if (at_start) {
      if (!letter) return 0;
      at_start = 0;
    } else if (!letter && c != '_' && (c < '0' || c > '9')) {
      return 0;
    }
  }
  return !at_start && dots > 0;
}

/* Walk every component with O_NOFOLLOW, not just the final basename. */
static int path_components(const char *path, size_t limit, int absolute, unsigned component_limit) {
  size_t size = strlen(path);
  if (!size || size > limit || (absolute ? path[0] != '/' : path[0] == '/')) return 0;
  if (absolute && size == 1) return 1;
  size_t begin = absolute ? 1 : 0;
  unsigned components = 0;
  for (size_t i = begin; i <= size; ++i) {
    unsigned char c = (unsigned char)path[i];
    if (c == '/' || !c) {
      size_t length = i - begin;
      if (!length || length > 255 || (length == 1 && path[begin] == '.') ||
          (length == 2 && path[begin] == '.' && path[begin + 1] == '.')) return 0;
      if (component_limit && ++components > component_limit) return 0;
      begin = i + 1;
    } else if (c < 0x20 || c == 0x7f || c == '\\' || c == ':') return 0;
  }
  return 1;
}

static int open_beneath(int root, const char *relative, int flags) {
  char copy[4097];
  /* Traversal syntax is independent of the snapshot-relative path budget.
     An absolute request/entry path also contains session and system ancestors. */
  if (!path_components(relative, 4096, 0, 0)) { errno = EINVAL; return -1; }
  memcpy(copy, relative, strlen(relative) + 1);
  int directory = fcntl(root, F_DUPFD_CLOEXEC, 3);
  if (directory < 0) return -1;
  char *at = copy;
  for (;;) {
    char *slash = strchr(at, '/');
    if (!slash) {
      int result = openat(directory, at, flags | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
      int saved = errno; close(directory); errno = saved;
      return result;
    }
    *slash = 0;
    int next = openat(directory, at, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    int saved = errno; close(directory); errno = saved;
    if (next < 0) return -1;
    directory = next; at = slash + 1;
  }
}

static int open_absolute(const char *path, int flags) {
  if (!path_components(path, 4096, 1, 0)) { errno = EINVAL; return -1; }
  int root = open("/", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (root < 0 || !strcmp(path, "/")) return root;
  int result = open_beneath(root, path + 1, flags);
  int saved = errno; close(root); errno = saved;
  return result;
}

static int canonical_directory(const QjNode *n, int owned, int private_mode) {
  if (!qj_cstring(n) || !n->length || n->length > 4096) return -1;
  int fd = open_absolute(n->text, O_RDONLY | O_DIRECTORY);
  if (fd < 0) return -1;
  struct stat st;
  char *canonical = realpath(n->text, NULL);
  int good = canonical && !strcmp(canonical, n->text) && !fstat(fd, &st) && S_ISDIR(st.st_mode) &&
             (!owned || st.st_uid == geteuid()) && (!private_mode || (st.st_mode & 07777) == 0700);
  free(canonical);
  if (!good) { close(fd); return -1; }
  return fd;
}

typedef struct {
  char path[241], sha256[65];
  struct stat identity;
} SnapshotFile;

typedef struct {
  QjDocument json;
  const QjNode *root, *lease;
  const QjNode *session, *action, *language, *entry, *argv, *stdin_present;
  const QjNode *version, *abi, *manifest_hash, *package;
  const char *arguments[64];
  int argument_count, compile, timeout_ms;
  int project_fd, output_fd, assets_fd, entry_fd, artifact_fd, temp_fd;
  char *temp_root;
  SnapshotFile *snapshot;
  size_t snapshot_count, snapshot_bytes;
  unsigned char *source, *input;
  size_t source_size, input_size;
} Request;

static int envelope(Request *r, const char *path) {
  static const char *const keys[] = {
    "protocol","sessionId","action","language","projectRoot","entry","outputDir",
    "assetsRoot","timeoutMs","stdinPresent","argv","lease","options"
  };
  static const char *const lease_keys[] = {"packageName","longVersionCode","abi","manifestSha256"};
  int fd = open_absolute(path, O_RDONLY);
  if (fd < 0) return 0;
  struct stat st;
  if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_uid != geteuid() ||
      (st.st_mode & 07777) != 0600 || st.st_nlink != 1 || st.st_size <= 0 || st.st_size > REQUEST_LIMIT) {
    close(fd); return 0;
  }
  char parent[4097];
  size_t path_size = strlen(path);
  memcpy(parent, path, path_size + 1);
  char *slash = strrchr(parent, '/');
  if (!slash) { close(fd); return 0; }
  if (slash == parent) slash[1] = 0; else *slash = 0;
  int parent_fd = open_absolute(parent, O_PATH | O_DIRECTORY);
  int safe_parent = parent_fd >= 0 && !fstat(parent_fd, &st) && st.st_uid == geteuid() &&
                    (st.st_mode & 07777) == 0700;
  if (parent_fd >= 0) close(parent_fd);
  if (!safe_parent) { close(fd); return 0; }
  unsigned char bytes[REQUEST_LIMIT + 1];
  size_t used = 0;
  for (;;) {
    ssize_t n = read(fd, bytes + used, sizeof(bytes) - used);
    if (n < 0 && errno == EINTR) continue;
    if (n < 0) { close(fd); return 0; }
    if (!n) break;
    used += (size_t)n;
    if (used > REQUEST_LIMIT) { close(fd); return 0; }
  }
  close(fd);
  if (!qj_parse(&r->json, bytes, used)) return 0;
  r->root = &r->json.nodes[r->json.root];
  if (!qj_closed(&r->json, r->root, keys, sizeof(keys)/sizeof(keys[0]))) return 0;
  r->session = qj_get(&r->json, r->root, "sessionId");
  r->lease = qj_get(&r->json, r->root, "lease");
  if (!qj_equal(qj_get(&r->json, r->root, "protocol"), PROTOCOL) || !lower_hex(r->session, 32) ||
      !qj_closed(&r->json, r->lease, lease_keys, 4) || r->lease->count != 4) return 0;
  r->package = qj_get(&r->json, r->lease, "packageName");
  r->version = qj_get(&r->json, r->lease, "longVersionCode");
  r->abi = qj_get(&r->json, r->lease, "abi");
  r->manifest_hash = qj_get(&r->json, r->lease, "manifestSha256");
  return package_name(r->package) && decimal_version(r->version) && lower_hex(r->manifest_hash, 64) &&
         qj_equal(r->abi, DRIVER_ABI);
}

typedef struct {
  Request *request;
  unsigned seq, events;
  size_t bytes, retained;
  int truncated, failed, terminal, broken;
  char frame[32768];
  size_t used;
} Writer;

static void format(Writer *w, const char *pattern, ...) {
  if (w->failed) return;
  va_list args;
  va_start(args, pattern);
  int length = vsnprintf(w->frame + w->used, sizeof(w->frame) - w->used, pattern, args);
  va_end(args);
  if (length < 0 || (size_t)length >= sizeof(w->frame) - w->used) { w->failed = 1; return; }
  w->used += (size_t)length;
}

static void quoted(Writer *w, const char *bytes, size_t length) {
  format(w, "\"");
  for (size_t i = 0; i < length && !w->failed; ++i) {
    unsigned char c = (unsigned char)bytes[i];
    if (c == '"' || c == '\\') format(w, "\\%c", c);
    else if (c < 0x20) format(w, "\\u%04x", (unsigned)c);
    else format(w, "%c", c);
  }
  format(w, "\"");
}

static void begin_event(Writer *w, const char *event) {
  w->used = 0;
  format(w, "{\"protocol\":\"" PROTOCOL "\",\"sessionId\":\"%s\",\"seq\":%u,\"event\":\"%s\"",
         w->request->session->text, w->seq + 1, event);
}

static int finish_event(Writer *w, int terminal) {
  format(w, "}\n");
  size_t reserve = terminal ? 0 : 16384;
  if (w->failed || w->used > FRAME_LIMIT || w->bytes + w->used + reserve > TRANSPORT_LIMIT ||
      w->events + (terminal ? 1u : 3u) > EVENT_LIMIT || w->terminal) { w->failed = 1; return 0; }
  size_t at = 0;
  int64_t until = monotonic_ms() + 2000;
  while (at < w->used) {
    ssize_t n = write(STDOUT_FILENO, w->frame + at, w->used - at);
    if (n > 0) { at += (size_t)n; continue; }
    if (n < 0 && errno == EINTR) continue;
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK) && monotonic_ms() < until) {
      struct pollfd fd = {STDOUT_FILENO, POLLOUT, 0};
      (void)poll(&fd, 1, 20); continue;
    }
    w->failed = 1; w->broken = 1; return 0;
  }
  w->bytes += w->used; ++w->events; ++w->seq; w->terminal = terminal;
  return 1;
}

static int accepted(Writer *w) {
  Request *r = w->request;
  begin_event(w, "accepted");
  format(w, ",\"lease\":{\"packageName\":"); quoted(w, r->package->text, r->package->length);
  format(w, ",\"longVersionCode\":"); quoted(w, r->version->text, r->version->length);
  format(w, ",\"abi\":"); quoted(w, r->abi->text, r->abi->length);
  format(w, ",\"manifestSha256\":"); quoted(w, r->manifest_hash->text, r->manifest_hash->length);
  format(w, "}");
  return finish_event(w, 0);
}

static size_t utf8_prefix(const char *bytes, size_t size, size_t limit) {
  size_t at = 0;
  while (at < size) {
    int width = qj_utf8_scalar((const unsigned char *)bytes + at, size - at);
    if (width <= 0 || (size_t)width > limit - at) break;
    at += (size_t)width;
    if (at == limit) break;
  }
  return at;
}

static void text_event(Writer *w, const char *event, const char *text, size_t size) {
  if (w->failed || w->truncated) return;
  size_t take = utf8_prefix(text, size, TEXT_LIMIT - w->retained);
  if (take < size) w->truncated = 1;
  if (!take) return;
  begin_event(w, event); format(w, ",\"text\":"); quoted(w, text, take);
  if (finish_event(w, 0)) w->retained += take;
}

static int terminal(Writer *w, const char *code, const char *text, int exit_code) {
  if (w->broken) return 1;
  /* Reserve space for a terminal even when a transport quota stopped text. */
  int transport_failed = w->failed;
  if (transport_failed) {
    code = "output_limit"; text = "Driver output limit exceeded"; exit_code = 1; w->truncated = 1;
  }
  w->failed = 0;
  begin_event(w, code ? "error" : "done");
  if (code) {
    format(w, ",\"code\":\"%s\",\"text\":", code);
    size_t length = strlen(text);
    size_t take = w->truncated ? 0 : utf8_prefix(text, length, TEXT_LIMIT - w->retained);
    if (take < length) w->truncated = 1;
    quoted(w, text, take);
  }
  format(w, ",\"exitCode\":%d,\"outputTruncated\":%s", exit_code, w->truncated ? "true" : "false");
  if (!finish_event(w, 1)) return 1;
  return exit_code;
}

typedef struct { unsigned char pending[4]; size_t used; } Decoder;

static void decode_output(Writer *w, Decoder *d, const char *event, const unsigned char *bytes, size_t size, int eof) {
  unsigned char raw[TEXT_CHUNK + 4];
  char text[TEXT_CHUNK];
  size_t emitted = 0;
  memcpy(raw, d->pending, d->used);
  if (size) memcpy(raw + d->used, bytes, size);
  size_t length = d->used + size, at = 0;
  d->used = 0;
  while (at < length) {
    int width = qj_utf8_scalar(raw + at, length - at);
    if (width < 0 && !eof) {
      d->used = length - at; memcpy(d->pending, raw + at, d->used); break;
    }
    const char replacement[] = "\xef\xbf\xbd";
    const char *scalar = width > 0 ? (const char *)raw + at : replacement;
    size_t count = width > 0 ? (size_t)width : 3;
    if (emitted + count > sizeof(text)) { text_event(w, event, text, emitted); emitted = 0; }
    memcpy(text + emitted, scalar, count); emitted += count;
    size_t skip = width > 0 ? (size_t)width : width < 0 ? length - at : 1;
    if (!width && raw[at] >= 0xc2 && raw[at] <= 0xf4) {
      /* One replacement for the maximal valid prefix of a malformed scalar. */
      size_t expected = raw[at] < 0xe0 ? 2 : raw[at] < 0xf0 ? 3 : 4;
      while (skip < expected && at + skip < length) {
        unsigned char continuation = raw[at + skip];
        if (continuation < 0x80 || continuation > 0xbf ||
            (skip == 1 && ((raw[at] == 0xe0 && continuation < 0xa0) ||
             (raw[at] == 0xed && continuation > 0x9f) ||
             (raw[at] == 0xf0 && continuation < 0x90) ||
             (raw[at] == 0xf4 && continuation > 0x8f)))) break;
        ++skip;
      }
    }
    at += skip;
  }
  if (emitted) text_event(w, event, text, emitted);
}

static const char *validate(Request *r) {
  const QjDocument *d = &r->json;
  r->action = qj_get(d, r->root, "action");
  r->language = qj_get(d, r->root, "language");
  r->entry = qj_get(d, r->root, "entry");
  r->argv = qj_get(d, r->root, "argv");
  r->stdin_present = qj_get(d, r->root, "stdinPresent");
  const QjNode *timeout = qj_get(d, r->root, "timeoutMs");
  if (!qj_cstring(r->action) || !qj_cstring(r->language) || !qj_cstring(r->entry) ||
      !r->argv || r->argv->kind != QJ_ARRAY || !r->stdin_present || r->stdin_present->kind != QJ_BOOL ||
      !timeout || timeout->kind != QJ_NUMBER || !timeout->integer_valid ||
      timeout->integer < 1000 || timeout->integer > 120000) return "bad_request";
  r->timeout_ms = (int)timeout->integer;
  if (!qj_equal(r->action, "run") && !qj_equal(r->action, "compile")) return "unsupported_action";
  r->compile = qj_equal(r->action, "compile");
  if (!qj_equal(r->language, "lua")) return "unsupported_language";
  if (!qj_equal(r->package, PACKAGE)) return "manifest_invalid";
  const QjNode *options = qj_get(d, r->root, "options");
  if (options && (options->kind != QJ_OBJECT || options->count)) return "bad_request";
  if (r->argv->count > 64 || (r->compile && (r->argv->count || r->stdin_present->boolean))) return "bad_request";
  size_t argv_bytes = 0;
  for (int i = r->argv->first; i >= 0; i = d->nodes[i].next) {
    const QjNode *arg = &d->nodes[i];
    if (!qj_cstring(arg) || arg->length > 4096 || argv_bytes + arg->length > 16384) return "bad_request";
    r->arguments[r->argument_count++] = arg->text; argv_bytes += arg->length;
  }
  if (!path_components(r->entry->text, 240, 0, PROJECT_COMPONENTS)) return "bad_request";
  const char *extension = strrchr(r->entry->text, '.');
  if (!extension || (strcmp(extension, ".lua") && (r->compile || strcmp(extension, ".luac"))))
    return "bad_request";
  r->project_fd = canonical_directory(qj_get(d, r->root, "projectRoot"), 1, 0);
  r->output_fd = canonical_directory(qj_get(d, r->root, "outputDir"), 1, 1);
  r->assets_fd = canonical_directory(qj_get(d, r->root, "assetsRoot"), 1, 0);
  if (r->project_fd < 0 || r->output_fd < 0 || r->assets_fd < 0) return "bad_request";
  const QjNode *project = qj_get(d, r->root, "projectRoot");
  const QjNode *output = qj_get(d, r->root, "outputDir");
  const QjNode *assets = qj_get(d, r->root, "assetsRoot");
  size_t project_length = project->length;
  if ((output->length >= project_length && !memcmp(output->text, project->text, project_length) &&
       (output->length == project_length || output->text[project_length] == '/')) ||
      (assets->length >= project_length && !memcmp(assets->text, project->text, project_length) &&
       (assets->length == project_length || assets->text[project_length] == '/'))) return "bad_request";
  r->entry_fd = open_beneath(r->project_fd, r->entry->text, O_RDONLY);
  struct stat st;
  if (r->entry_fd < 0 || fstat(r->entry_fd, &st) || !S_ISREG(st.st_mode) || st.st_size < 0) return "bad_request";
  if ((uint64_t)st.st_size > SOURCE_LIMIT) return "payload_too_large";
  return NULL;
}

static const char *read_regular(int fd, unsigned char **out, size_t *size, size_t limit, int64_t deadline) {
  struct stat st;
  if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size < 0) return "bad_request";
  if ((uint64_t)st.st_size > limit) return "payload_too_large";
  size_t expected = (size_t)st.st_size;
  unsigned char *bytes = malloc(expected + 1);
  if (!bytes) return "internal";
  size_t used = 0;
  for (;;) {
    if (cancelled) { free(bytes); return "cancelled"; }
    if (monotonic_ms() >= deadline) { free(bytes); return "timeout"; }
    ssize_t n = read(fd, bytes + used, expected + 1 - used);
    if (n < 0 && errno == EINTR) continue;
    if (n < 0) { free(bytes); return "bad_request"; }
    if (!n) break;
    used += (size_t)n;
    if (used > expected) { free(bytes); return used > limit ? "payload_too_large" : "payload_integrity"; }
  }
  if (used != expected) { free(bytes); return "payload_integrity"; }
  *out = bytes; *size = used;
  return NULL;
}

static int same_file(const struct stat *a, const struct stat *b) {
  return a->st_dev == b->st_dev && a->st_ino == b->st_ino && a->st_mode == b->st_mode &&
         a->st_uid == b->st_uid && a->st_nlink == b->st_nlink && a->st_size == b->st_size &&
         a->st_mtim.tv_sec == b->st_mtim.tv_sec && a->st_mtim.tv_nsec == b->st_mtim.tv_nsec &&
         a->st_ctim.tv_sec == b->st_ctim.tv_sec && a->st_ctim.tv_nsec == b->st_ctim.tv_nsec;
}

static const char *snapshot_hash(int fd, char digest[65], struct stat *identity, int64_t deadline) {
  if (fstat(fd, identity) || !S_ISREG(identity->st_mode) || identity->st_uid != geteuid() ||
      identity->st_nlink != 1 || identity->st_size < 0) return "payload_integrity";
  if ((uint64_t)identity->st_size > SOURCE_LIMIT) return "payload_too_large";
  QfliSha256 hash; qfli_sha256_init(&hash);
  unsigned char bytes[8192];
  size_t total = 0;
  for (;;) {
    if (cancelled) return "cancelled";
    if (monotonic_ms() >= deadline) return "timeout";
    ssize_t n = read(fd, bytes, sizeof(bytes));
    if (n < 0 && errno == EINTR) continue;
    if (n < 0) return "payload_integrity";
    if (!n) break;
    if ((size_t)n > SOURCE_LIMIT - total) return "payload_too_large";
    total += (size_t)n; qfli_sha256_update(&hash, bytes, (size_t)n);
  }
  struct stat after;
  if (fstat(fd, &after) || !same_file(identity, &after) || total != (size_t)identity->st_size)
    return "payload_integrity";
  qfli_sha256_hex(&hash, digest);
  return NULL;
}

static const char *snapshot_tree(Request *r, int directory, const char *prefix, unsigned depth,
                                 int verify, size_t *count, size_t *bytes, int64_t deadline) {
  int scan_fd = openat(directory, ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (scan_fd < 0) return "payload_integrity";
  DIR *scan = fdopendir(scan_fd);
  if (!scan) { close(scan_fd); return "internal"; }
  const char *failure = NULL;
  for (;;) {
    errno = 0;
    struct dirent *entry = readdir(scan);
    if (!entry) { if (errno) failure = "payload_integrity"; break; }
    if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) continue;
    if (cancelled) { failure = "cancelled"; break; }
    if (monotonic_ms() >= deadline) { failure = "timeout"; break; }
    char path[241];
    int length = snprintf(path, sizeof(path), "%s%s%s", prefix, *prefix ? "/" : "", entry->d_name);
    if (length < 0 || (size_t)length >= sizeof(path) || !path_components(path, 240, 0, PROJECT_COMPONENTS) || depth >= PROJECT_COMPONENTS) {
      failure = "bad_request"; break;
    }
    /* Filesystem names, unlike JSON strings, need their own strict UTF-8 check. */
    size_t at = 0;
    while (at < (size_t)length) {
      int width = qj_utf8_scalar((const unsigned char *)path + at, (size_t)length - at);
      if (width <= 0) { failure = "bad_request"; break; }
      at += (size_t)width;
    }
    if (failure) break;
    struct stat identity;
    if (fstatat(directory, entry->d_name, &identity, AT_SYMLINK_NOFOLLOW) || identity.st_uid != geteuid()) {
      failure = "payload_integrity"; break;
    }
    if (S_ISDIR(identity.st_mode)) {
      if (depth + 1 >= PROJECT_COMPONENTS) { failure = "bad_request"; break; }
      int child = openat(directory, entry->d_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      struct stat opened;
      if (child < 0 || fstat(child, &opened) || !same_file(&identity, &opened)) {
        if (child >= 0) close(child);
        failure = "payload_integrity"; break;
      }
      size_t previous_count = *count;
      failure = snapshot_tree(r, child, path, depth + 1, verify, count, bytes, deadline);
      if (!failure && (fstat(child, &opened) || !same_file(&identity, &opened))) failure = "payload_integrity";
      close(child);
      if (!failure && previous_count == *count) failure = "bad_request"; /* no uninventoried empty directory */
      if (failure) break;
      continue;
    }
    if (!S_ISREG(identity.st_mode) || identity.st_nlink != 1 || identity.st_size < 0) {
      failure = "payload_integrity"; break;
    }
    if (*count >= SNAPSHOT_FILES || (uint64_t)identity.st_size > SOURCE_LIMIT - *bytes) {
      failure = "payload_too_large"; break;
    }
    int fd = openat(directory, entry->d_name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    char digest[65]; struct stat opened;
    if (fd < 0) { failure = "payload_integrity"; break; }
    failure = snapshot_hash(fd, digest, &opened, deadline); close(fd);
    if (!failure && !same_file(&identity, &opened)) failure = "payload_integrity";
    if (failure) break;
    if (verify) {
      size_t found = 0;
      while (found < r->snapshot_count && strcmp(r->snapshot[found].path, path)) ++found;
      if (found == r->snapshot_count || !same_file(&r->snapshot[found].identity, &opened) ||
          strcmp(r->snapshot[found].sha256, digest)) { failure = "payload_integrity"; break; }
    } else {
      SnapshotFile *file = &r->snapshot[*count];
      memcpy(file->path, path, (size_t)length + 1); memcpy(file->sha256, digest, sizeof(digest));
      file->identity = opened;
    }
    ++*count; *bytes += (size_t)opened.st_size;
  }
  closedir(scan);
  return failure;
}

static const char *snapshot_check(Request *r, int verify, int64_t deadline) {
  if (!verify) {
    r->snapshot = calloc(SNAPSHOT_FILES, sizeof(*r->snapshot));
    if (!r->snapshot) return "internal";
  }
  struct stat before, after;
  if (fstat(r->project_fd, &before) || (before.st_mode & 0077)) return "bad_request";
  size_t count = 0, bytes = 0;
  const char *failure = snapshot_tree(r, r->project_fd, "", 0, verify, &count, &bytes, deadline);
  if (!failure && (fstat(r->project_fd, &after) || !same_file(&before, &after))) failure = "payload_integrity";
  if (!failure && verify && (count != r->snapshot_count || bytes != r->snapshot_bytes)) failure = "payload_integrity";
  if (!failure && !verify) { r->snapshot_count = count; r->snapshot_bytes = bytes; }
  return failure;
}

static const SnapshotFile *snapshot_file(const Request *r, const char *path) {
  for (size_t i = 0; i < r->snapshot_count; ++i)
    if (!strcmp(r->snapshot[i].path, path)) return &r->snapshot[i];
  return NULL;
}

/* Bind the bytes actually consumed, not just a second pathname traversal, to
   the baseline. In particular validate() can retain an entry inode replaced
   before the first snapshot scan. A stable replacement tree is not sufficient. */
static const char *read_snapshot_regular(Request *r, const char *path, int fd,
                                         unsigned char **out, size_t *size,
                                         size_t limit, int64_t deadline) {
  const SnapshotFile *file = snapshot_file(r, path);
  struct stat before, after;
  if (!file || fstat(fd, &before) || !same_file(&file->identity, &before)) return "payload_integrity";
  const char *error = read_regular(fd, out, size, limit, deadline);
  if (error) return error;
  QfliSha256 hash; char digest[65];
  qfli_sha256_init(&hash); qfli_sha256_update(&hash, *out, *size); qfli_sha256_hex(&hash, digest);
  if (fstat(fd, &after) || !same_file(&file->identity, &after) || strcmp(file->sha256, digest)) {
    free(*out); *out = NULL; *size = 0;
    return "payload_integrity";
  }
  return NULL;
}

static const char *finite_input(Request *r, int64_t deadline) {
  unsigned char *bytes = malloc(INPUT_LIMIT + 1);
  if (!bytes || !nonblocking(STDIN_FILENO)) { free(bytes); return "internal"; }
  size_t used = 0;
  for (;;) {
    if (cancelled) { free(bytes); return "cancelled"; }
    if (monotonic_ms() >= deadline) { free(bytes); return "timeout"; }
    ssize_t n = read(STDIN_FILENO, bytes + used, INPUT_LIMIT + 1 - used);
    if (n > 0) {
      used += (size_t)n;
      if (used > INPUT_LIMIT) { free(bytes); return "payload_too_large"; }
      if (!r->stdin_present->boolean) { free(bytes); return "bad_request"; }
      continue;
    }
    if (!n) break;
    if (errno == EINTR) continue;
    if (errno != EAGAIN && errno != EWOULDBLOCK) { free(bytes); return "bad_request"; }
    struct pollfd fd = {STDIN_FILENO, POLLIN, 0};
    (void)poll(&fd, 1, 20);
  }
  r->input = bytes; r->input_size = used;
  if (!r->compile && !r->stdin_present->boolean) {
    int fd = openat(r->project_fd, "input.txt", O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0) return errno == ENOENT && !snapshot_file(r, "input.txt") ? NULL : "payload_integrity";
    free(r->input); r->input = NULL;
    const char *error = read_snapshot_regular(r, "input.txt", fd, &r->input, &r->input_size, INPUT_LIMIT, deadline);
    close(fd); return error;
  }
  return NULL;
}

enum { WORK_DONE = 0, WORK_LOAD = 1, WORK_RUN = 2, WORK_DUMP = 3, WORK_INTERNAL = 4, WORK_LIMIT = 5 };
typedef struct { uint32_t magic; int32_t kind, exit_code, reserved; } WorkResult;
typedef struct {
  Request *request;
  WorkResult result;
  size_t dumped;
  int dump_limit;
} Work;
static Work *active_work;

typedef struct { luaL_Stream stream; char name[96]; } ProjectTemp;

static int create_temp(lua_State *state, char name[96]) {
  Request *r = active_work->request;
  if (r->temp_fd < 0) {
    const QjNode *output = qj_get(&r->json, r->root, "outputDir");
    r->temp_root = malloc(output->length + sizeof("/.qfli-tmp"));
    if (!r->temp_root) { errno = ENOMEM; return -1; }
    snprintf(r->temp_root, output->length + sizeof("/.qfli-tmp"), "%s/.qfli-tmp", output->text);
    if (mkdirat(r->output_fd, ".qfli-tmp", 0700)) return -1;
    r->temp_fd = openat(r->output_fd, ".qfli-tmp", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct stat identity;
    if (r->temp_fd < 0 || fstat(r->temp_fd, &identity) || identity.st_uid != geteuid() ||
        (identity.st_mode & 07777) != 0700) {
      if (r->temp_fd >= 0) close(r->temp_fd);
      r->temp_fd = -1; errno = EACCES; return -1;
    }
  }
  static unsigned sequence;
  for (unsigned attempt = 0; attempt < 128; ++attempt) {
    snprintf(name, 96, ".qfli_tmp_%lu_%lld_%u", (unsigned long)getpid(),
             (long long)monotonic_ms(), ++sequence);
    /* Allocate the returned absolute name before creating the reserved file. */
    lua_pushfstring(state, "%s/%s", r->temp_root, name);
    int fd = openat(r->temp_fd, name, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd >= 0) return fd;
    int saved = errno; lua_pop(state, 1); errno = saved;
    if (saved != EEXIST) return -1;
  }
  errno = EEXIST; return -1;
}

static int project_tmpname(lua_State *state) {
  char name[96];
  int fd = create_temp(state, name);
  if (fd < 0) return luaL_error(state, "Cannot create a temporary file in the Lua session: %s", strerror(errno));
  if (close(fd)) {
    int saved = errno; (void)unlinkat(active_work->request->temp_fd, name, 0);
    return luaL_error(state, "Cannot close a temporary file in the Lua session: %s", strerror(saved));
  }
  return 1;
}

static int close_project_temp(lua_State *state) {
  ProjectTemp *temp = luaL_checkudata(state, 1, LUA_FILEHANDLE);
  int okay = fclose(temp->stream.f) == 0, saved = errno;
  if (unlinkat(active_work->request->temp_fd, temp->name, 0) && errno != ENOENT && okay) {
    okay = 0; saved = errno;
  }
  errno = saved;
  return luaL_fileresult(state, okay, NULL);
}

static int project_tmpfile(lua_State *state) {
  ProjectTemp *temp = lua_newuserdatauv(state, sizeof(*temp), 0);
  memset(temp, 0, sizeof(*temp));
  luaL_setmetatable(state, LUA_FILEHANDLE);
  int fd = create_temp(state, temp->name);
  if (fd < 0) return luaL_fileresult(state, 0, "Lua session temporary file");
  lua_pop(state, 1); /* absolute name; the userdata retains its relative name */
  FILE *file = fdopen(fd, "w+b");
  if (!file) {
    int saved = errno; close(fd); (void)unlinkat(active_work->request->temp_fd, temp->name, 0); errno = saved;
    return luaL_fileresult(state, 0, "Lua session temporary file");
  }
  temp->stream.f = file; temp->stream.closef = close_project_temp;
  return 1;
}

static void project_libraries(lua_State *state) {
  lua_pushliteral(state, "1"); lua_setfield(state, LUA_REGISTRYINDEX, "LUA_NOENV");
  luaL_openlibs(state);
  lua_getglobal(state, "os");
  lua_pushcfunction(state, project_tmpname); lua_setfield(state, -2, "tmpname"); lua_pop(state, 1);
  lua_getglobal(state, "io");
  lua_pushcfunction(state, project_tmpfile); lua_setfield(state, -2, "tmpfile"); lua_pop(state, 1);
  lua_getglobal(state, "package");
  lua_pushliteral(state, "./?.lua;./?/init.lua;./src/?.lua;./src/?/init.lua");
  lua_setfield(state, -2, "path"); lua_pop(state, 1);
}

static int dump_bytes(lua_State *state, const void *bytes, size_t size, void *context) {
  (void)state;
  Work *work = context;
  if (size > ARTIFACT_LIMIT - work->dumped) { work->dump_limit = 1; return 1; }
  if (!write_bytes(work->request->artifact_fd, bytes, size)) return 1;
  work->dumped += size;
  return 0;
}

static void lua_diagnostic(lua_State *state) {
  size_t size = 0;
  const char *text = lua_tolstring(state, -1, &size);
  if (!text) { text = "Lua failed without a string diagnostic"; size = strlen(text); }
  (void)write_bytes(STDERR_FILENO, text, size);
  (void)write_bytes(STDERR_FILENO, "\n", 1);
}

static int lua_action(lua_State *state) {
  Work *w = active_work;
  Request *r = w->request;
  if (lua_version(state) != LUA_VERSION_NUM) { w->result.kind = WORK_INTERNAL; return 0; }
  if (!r->compile) {
    project_libraries(state);
    lua_createtable(state, r->argument_count + 1, 0);
    lua_pushlstring(state, r->entry->text, r->entry->length); lua_rawseti(state, -2, 0);
    for (int i = 0; i < r->argument_count; ++i) {
      lua_pushlstring(state, r->arguments[i], strlen(r->arguments[i])); lua_rawseti(state, -2, i + 1);
    }
    lua_setglobal(state, "arg");
  }
  char chunk[242];
  chunk[0] = '@'; memcpy(chunk + 1, r->entry->text, r->entry->length + 1);
  const char *suffix = strrchr(r->entry->text, '.');
  int binary = suffix && !strcmp(suffix, ".luac");
  int has_signature = r->source_size >= 4 && !memcmp(r->source, LUA_SIGNATURE, 4);
  if (binary && !has_signature) {
    static const char message[] = "Invalid Lua bytecode signature\n";
    (void)write_bytes(STDERR_FILENO, message, sizeof(message) - 1);
    w->result.kind = WORK_LOAD; return 0;
  }
  binary = binary || (!r->compile && has_signature);
  const unsigned char *source = r->source;
  size_t source_size = r->source_size;
  if (!binary) {
    if (source_size >= 3 && !memcmp(source, "\xef\xbb\xbf", 3)) { source += 3; source_size -= 3; }
    if (source_size && source[0] == '#') {
      /* Match loadfile's finite shebang treatment without reopening a path. */
      for (size_t i = 0; i < source_size && source[i] != '\n'; ++i) ((unsigned char *)source)[i] = ' ';
    }
  }
  int status = luaL_loadbufferx(state, (const char *)source, source_size, chunk, binary ? "b" : "t");
  if (status != LUA_OK) { lua_diagnostic(state); w->result.kind = WORK_LOAD; return 0; }
  if (r->compile) {
    if (lua_dump(state, dump_bytes, w, 0) || fsync(r->artifact_fd))
      w->result.kind = w->dump_limit ? WORK_LIMIT : WORK_DUMP;
    return 0;
  }
  if (!lua_checkstack(state, r->argument_count + 4)) { w->result.kind = WORK_INTERNAL; return 0; }
  for (int i = 0; i < r->argument_count; ++i) lua_pushlstring(state, r->arguments[i], strlen(r->arguments[i]));
  status = lua_pcall(state, r->argument_count, LUA_MULTRET, 0);
  if (status != LUA_OK) { lua_diagnostic(state); w->result.kind = WORK_RUN; }
  return 0;
}

static void worker(Request *r, int result_fd) {
  Work work = {0};
  work.request = r; work.result.magic = RESULT_MAGIC;
  active_work = &work;
  lua_State *state = luaL_newstate();
  if (!state) work.result.kind = WORK_INTERNAL;
  else {
    lua_pushcfunction(state, lua_action);
    if (lua_pcall(state, 0, 0, 0) != LUA_OK) { lua_diagnostic(state); work.result.kind = WORK_INTERNAL; }
    lua_close(state);
  }
  if (fflush(stdout) || fflush(stderr)) work.result.kind = WORK_INTERNAL;
  work.result.exit_code = work.result.kind == WORK_DONE ? 0 : 1;
  (void)write_bytes(result_fd, &work.result, sizeof(work.result));
  close(result_fd);
  _exit(work.result.exit_code);
}

static const char *artifact(Writer *w, int64_t deadline) {
  Request *r = w->request;
  struct stat st;
  if (fstat(r->artifact_fd, &st) || !S_ISREG(st.st_mode) || st.st_nlink != 1 || st.st_uid != geteuid() ||
      st.st_size < 4 || st.st_size > ARTIFACT_LIMIT || lseek(r->artifact_fd, 0, SEEK_SET) < 0) return "compile_failed";
  QfliSha256 hash;
  qfli_sha256_init(&hash);
  unsigned char buffer[8192];
  size_t total = 0;
  for (;;) {
    if (cancelled) return "cancelled";
    if (monotonic_ms() >= deadline) return "timeout";
    ssize_t n = read(r->artifact_fd, buffer, sizeof(buffer));
    if (n < 0 && errno == EINTR) continue;
    if (n < 0) return "compile_failed";
    if (!n) break;
    if (!total && (n < 4 || memcmp(buffer, LUA_SIGNATURE, 4))) return "compile_failed";
    if ((size_t)n > ARTIFACT_LIMIT - total) return "output_limit";
    total += (size_t)n; qfli_sha256_update(&hash, buffer, (size_t)n);
  }
  if (total != (size_t)st.st_size) return "compile_failed";
  if (cancelled) return "cancelled";
  if (monotonic_ms() >= deadline) return "timeout";
  char digest[65]; qfli_sha256_hex(&hash, digest);
  begin_event(w, "artifact");
  format(w, ",\"artifact\":{\"id\":\"lua-bytecode\",\"path\":\"program.luac\","
         "\"type\":\"lua-bytecode\",\"size\":%zu,\"sha256\":\"%s\",\"abi\":\"%s\",\"runMode\":\"vm\"}",
         total, digest, r->abi->text);
  return finish_event(w, 0) ? NULL : "output_limit";
}

static void close_pipe(int pipe_fd[2]) {
  for (int i = 0; i < 2; ++i) if (pipe_fd[i] >= 0) { close(pipe_fd[i]); pipe_fd[i] = -1; }
}

static int execute(Request *r, Writer *w, int64_t deadline) {
  int input[2] = {-1,-1}, output[2] = {-1,-1}, error[2] = {-1,-1}, result[2] = {-1,-1};
  if (pipe2(input, O_CLOEXEC) || pipe2(output, O_CLOEXEC) || pipe2(error, O_CLOEXEC) || pipe2(result, O_CLOEXEC)) {
    close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
    return terminal(w, "internal", "Cannot create runtime pipes", 1);
  }
  if (cancelled || monotonic_ms() >= deadline) {
    close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
    return terminal(w, cancelled ? "cancelled" : "timeout", cancelled ? "Execution cancelled" : "Execution timed out", cancelled ? 130 : 124);
  }
  if (r->compile) {
    r->artifact_fd = openat(r->output_fd, "program.luac", O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (r->artifact_fd < 0) {
      close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
      return terminal(w, errno == ENOSPC ? "insufficient_space" : "compile_failed", "Cannot create bytecode output", 1);
    }
  }
  if (cancelled || monotonic_ms() >= deadline) {
    close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
    return terminal(w, cancelled ? "cancelled" : "timeout", cancelled ? "Execution cancelled" : "Execution timed out", cancelled ? 130 : 124);
  }
  (void)fflush(NULL);
  pid_t child = fork();
  if (child < 0) {
    close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
    return terminal(w, "internal", "Cannot start Lua worker", 1);
  }
  if (!child) {
    signal(SIGTERM, SIG_DFL); signal(SIGINT, SIG_DFL); signal(SIGPIPE, SIG_DFL);
    if (cancelled || monotonic_ms() >= deadline ||
        dup2(input[0], STDIN_FILENO) < 0 || dup2(output[1], STDOUT_FILENO) < 0 ||
        dup2(error[1], STDERR_FILENO) < 0 || fchdir(r->project_fd)) {
      WorkResult failure = {RESULT_MAGIC, WORK_INTERNAL, 1, 0};
      (void)write_bytes(result[1], &failure, sizeof(failure)); _exit(1);
    }
    close_pipe(input); close_pipe(output); close_pipe(error);
    close(result[0]); close(r->assets_fd); close(r->entry_fd);
    (void)setvbuf(stdout, NULL, _IONBF, 0); (void)setvbuf(stderr, NULL, _IONBF, 0);
    worker(r, result[1]);
  }
  close(input[0]); input[0] = -1;
  close(output[1]); output[1] = -1;
  close(error[1]); error[1] = -1;
  close(result[1]); result[1] = -1;
  int healthy = nonblocking(input[1]) && nonblocking(output[0]) && nonblocking(error[0]) && nonblocking(result[0]);
  int child_done = 0, status = 0, result_bad = 0;
  size_t input_at = 0, result_size = 0;
  unsigned char result_bytes[sizeof(WorkResult) + 1];
  Decoder decoders[2] = {0};
  const char *stop = healthy ? NULL : "internal";
  int64_t stop_at = 0;
  int killed = 0;
  while (!child_done || output[0] >= 0 || error[0] >= 0 || result[0] >= 0) {
    int64_t now = monotonic_ms();
    if (!stop && cancelled) stop = "cancelled";
    if (!stop && now >= deadline) stop = "timeout";
    if (!stop && w->failed) stop = "output_limit";
    if (stop && !stop_at) {
      stop_at = now;
      if (!child_done) (void)kill(child, SIGTERM);
      if (input[1] >= 0) { close(input[1]); input[1] = -1; }
    }
    if (stop_at && !child_done && !killed && now - stop_at >= 200) { (void)kill(child, SIGKILL); killed = 1; }
    if (stop_at && now - stop_at >= 2000) break;
    if (input[1] >= 0 && input_at == r->input_size) { close(input[1]); input[1] = -1; }
    struct pollfd fds[4] = {{output[0],POLLIN,0},{error[0],POLLIN,0},{result[0],POLLIN,0},{input[1],POLLOUT,0}};
    int ready = poll(fds, 4, 20);
    if (ready < 0 && errno != EINTR) { stop = "internal"; continue; }
    for (int stream = 0; stream < 2; ++stream) {
      int *fd = stream ? &error[0] : &output[0];
      if (*fd < 0 || !(fds[stream].revents & (POLLIN|POLLHUP|POLLERR|POLLNVAL))) continue;
      unsigned char buffer[TEXT_CHUNK];
      ssize_t n = read(*fd, buffer, sizeof(buffer));
      if (n > 0) decode_output(w, &decoders[stream], stream ? "stderr" : "stdout", buffer, (size_t)n, 0);
      else if (!n || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR)) {
        if (n < 0 && !stop) stop = "internal";
        decode_output(w, &decoders[stream], stream ? "stderr" : "stdout", NULL, 0, 1);
        close(*fd); *fd = -1;
      }
    }
    if (result[0] >= 0 && (fds[2].revents & (POLLIN|POLLHUP|POLLERR|POLLNVAL))) {
      unsigned char buffer[64];
      ssize_t n = read(result[0], buffer, sizeof(buffer));
      if (n > 0) {
        if ((size_t)n > sizeof(result_bytes) - result_size) result_bad = 1;
        else { memcpy(result_bytes + result_size, buffer, (size_t)n); result_size += (size_t)n; }
      } else if (!n || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR)) {
        if (n < 0) result_bad = 1;
        close(result[0]); result[0] = -1;
      }
    }
    if (input[1] >= 0 && (fds[3].revents & (POLLOUT|POLLHUP|POLLERR|POLLNVAL))) {
      ssize_t n = write(input[1], r->input + input_at, r->input_size - input_at);
      if (n > 0) input_at += (size_t)n;
      else if (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) {
        if (errno != EPIPE && !stop) stop = "internal";
        close(input[1]); input[1] = -1;
      }
    }
    if (!child_done) {
      pid_t waited = waitpid(child, &status, WNOHANG);
      if (waited == child) child_done = 1;
      else if (waited < 0 && errno != EINTR) { stop = "internal"; child_done = 1; }
    }
  }
  if (!child_done) {
    (void)kill(child, SIGKILL);
    /* Never extend the elapsed cleanup budget with a blocking reap. An
       unreaped worker remains owned by Next's supervisor, not confirmed stopped. */
    if (waitpid(child, &status, WNOHANG) == child) child_done = 1;
  }
  int forced_stream_close = output[0] >= 0 || error[0] >= 0;
  /* EOF-finalize already-read prefixes even when a descendant retains a pipe.
     text_event still enforces Unicode, retention and transport quotas. */
  decode_output(w, &decoders[0], "stdout", NULL, 0, 1);
  decode_output(w, &decoders[1], "stderr", NULL, 0, 1);
  if (forced_stream_close) w->truncated = 1; /* unread bytes cannot be certified complete */
  close_pipe(input); close_pipe(output); close_pipe(error); close_pipe(result);
  if (stop) {
    int code = !strcmp(stop,"timeout") ? 124 : !strcmp(stop,"cancelled") ? 130 : 1;
    return terminal(w, stop, code == 124 ? "Execution timed out" : code == 130 ? "Execution cancelled" : "Runtime transport failed", code);
  }
  if (cancelled || monotonic_ms() >= deadline)
    return terminal(w, cancelled ? "cancelled" : "timeout", cancelled ? "Execution cancelled" : "Execution timed out", cancelled ? 130 : 124);
  if (!child_done || !WIFEXITED(status)) return terminal(w, "run_failed", "Lua worker terminated by a signal", 1);
  const char *snapshot_error = snapshot_check(r, 1, deadline);
  if (snapshot_error) return terminal(w, snapshot_error, "Project snapshot integrity check failed",
                                      !strcmp(snapshot_error,"timeout") ? 124 : !strcmp(snapshot_error,"cancelled") ? 130 : 1);
  int exit_code = WEXITSTATUS(status);
  if (!result_size && !r->compile) return terminal(w, NULL, NULL, exit_code); /* Real os.exit, not a deadline. */
  WorkResult work;
  if (result_bad || result_size != sizeof(work)) return terminal(w, "internal", "Incomplete Lua worker result", 1);
  memcpy(&work, result_bytes, sizeof(work));
  if (work.magic != RESULT_MAGIC || work.reserved || work.kind < WORK_DONE || work.kind > WORK_LIMIT ||
      work.exit_code != exit_code || exit_code != (work.kind == WORK_DONE ? 0 : 1))
    return terminal(w, "internal", "Invalid Lua worker result", 1);
  if (work.kind != WORK_DONE) {
    const char *code = work.kind == WORK_LIMIT ? "output_limit" : work.kind == WORK_INTERNAL ? "internal" :
                       r->compile ? "compile_failed" : "run_failed";
    return terminal(w, code, r->compile ? "Lua compile failed" : "Lua run failed", 1);
  }
  if (r->compile) {
    const char *error = artifact(w, deadline);
    if (error) return terminal(w, error, "Bytecode output was not delivered",
                              !strcmp(error,"timeout") ? 124 : !strcmp(error,"cancelled") ? 130 : 1);
  }
  if (cancelled || monotonic_ms() >= deadline)
    return terminal(w, cancelled ? "cancelled" : "timeout", cancelled ? "Execution cancelled" : "Execution timed out", cancelled ? 130 : 124);
  return terminal(w, NULL, NULL, 0);
}

static const char *error_text(const char *code) {
  if (!strcmp(code,"unsupported_action")) return "Only Lua run and compile are supported";
  if (!strcmp(code,"unsupported_language")) return "Only the Lua language is supported";
  if (!strcmp(code,"manifest_invalid")) return "Lease package does not match this driver";
  if (!strcmp(code,"abi_unsupported")) return "Lease ABI does not match this driver";
  if (!strcmp(code,"payload_integrity")) return "Input changed while it was being read";
  if (!strcmp(code,"payload_too_large")) return "Input exceeds the driver limit";
  if (!strcmp(code,"cancelled")) return "Execution cancelled";
  if (!strcmp(code,"timeout")) return "Execution timed out";
  if (!strcmp(code,"internal")) return "Cannot prepare Lua execution";
  return "Invalid Lua action request";
}

int main(int argc, char **argv) {
  Request request = {0};
  request.project_fd = request.output_fd = request.assets_fd = request.entry_fd = request.artifact_fd = request.temp_fd = -1;
  signal(SIGPIPE, SIG_IGN);
  struct sigaction handler;
  memset(&handler, 0, sizeof(handler));
  handler.sa_handler = cancel_signal; sigemptyset(&handler.sa_mask);
  (void)sigaction(SIGTERM, &handler, NULL); (void)sigaction(SIGINT, &handler, NULL);
  int64_t started = monotonic_ms();
  int correlated = argc == 3 && !strcmp(argv[1], "--qfli-request") && envelope(&request, argv[2]);
  if (!correlated) {
    static const char diagnostic[] = "qfli-toolchain: invalid request\n";
    (void)write_bytes(STDERR_FILENO, diagnostic, sizeof(diagnostic) - 1);
    qj_free(&request.json); return 2;
  }
  Writer writer = {0}; writer.request = &request;
  int result = 1;
  if (!nonblocking(STDOUT_FILENO) || !accepted(&writer)) goto cleanup;
  const char *error = validate(&request);
  int64_t deadline = started + request.timeout_ms;
  if (started >= INT64_MAX / 4 && !error) error = "internal";
  if (!error) error = snapshot_check(&request, 0, deadline);
  if (!error) error = read_snapshot_regular(&request, request.entry->text, request.entry_fd,
                                           &request.source, &request.source_size, SOURCE_LIMIT, deadline);
  if (!error) error = finite_input(&request, deadline);
  if (!error) error = snapshot_check(&request, 1, deadline);
  if (error) result = terminal(&writer, error, error_text(error), !strcmp(error,"cancelled") ? 130 : !strcmp(error,"timeout") ? 124 : 2);
  else result = execute(&request, &writer, deadline);
cleanup:
  if (request.entry_fd >= 0) close(request.entry_fd);
  if (request.project_fd >= 0) close(request.project_fd);
  if (request.output_fd >= 0) close(request.output_fd);
  if (request.assets_fd >= 0) close(request.assets_fd);
  if (request.artifact_fd >= 0) close(request.artifact_fd);
  if (request.temp_fd >= 0) close(request.temp_fd);
  free(request.temp_root); free(request.snapshot);
  free(request.source); free(request.input); qj_free(&request.json);
  return result;
}
