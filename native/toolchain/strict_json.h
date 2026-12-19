#ifndef QFLI_STRICT_JSON_H
#define QFLI_STRICT_JSON_H

#include <stddef.h>
#include <stdint.h>

#define QJ_DOCUMENT_BYTES 65536u

typedef enum { QJ_NULL, QJ_BOOL, QJ_NUMBER, QJ_STRING, QJ_ARRAY, QJ_OBJECT } QjKind;
typedef struct {
  QjKind kind;
  /* Strings contain decoded UTF-8; numbers retain the exact lexical token. */
  const char *text;
  size_t length;
  int first, next, count;
  int boolean, integer_valid;
  int64_t integer;
  uint64_t key_hash;
  int key_owner, hash_next;
} QjNode;
typedef struct {
  QjNode *nodes;
  int used, root;
  size_t node_capacity;
  char *strings, *source;
  size_t strings_used, strings_capacity;
} QjDocument;

int qj_parse(QjDocument *doc, const unsigned char *bytes, size_t size);
void qj_free(QjDocument *doc);
const QjNode *qj_get(const QjDocument *doc, const QjNode *object, const char *key);
int qj_closed(const QjDocument *doc, const QjNode *object, const char *const *keys, size_t count);
int qj_equal(const QjNode *node, const char *text);
int qj_cstring(const QjNode *node);
/* 0 means invalid, -1 means an incomplete scalar, otherwise its byte count. */
int qj_utf8_scalar(const unsigned char *bytes, size_t size);

#endif
