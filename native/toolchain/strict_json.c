#include "strict_json.h"

#include <limits.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
  QjDocument *doc;
  const unsigned char *bytes;
  size_t size, at;
  int *key_buckets;
  size_t bucket_count;
} Parser;

typedef struct { int id, tail, key, state; } Frame;

int qj_utf8_scalar(const unsigned char *s, size_t n) {
  if (!n) return -1;
  if (s[0] < 0x80) return 1;
  int width;
  if (s[0] >= 0xc2 && s[0] <= 0xdf) width = 2;
  else if (s[0] >= 0xe0 && s[0] <= 0xef) width = 3;
  else if (s[0] >= 0xf0 && s[0] <= 0xf4) width = 4;
  else return 0;
  for (int i = 1; i < width; ++i) {
    if ((size_t)i >= n) return -1;
    if (s[i] < 0x80 || s[i] > 0xbf) return 0;
    if (i == 1 && ((s[0] == 0xe0 && s[i] < 0xa0) ||
                   (s[0] == 0xed && s[i] > 0x9f) ||
                   (s[0] == 0xf0 && s[i] < 0x90) ||
                   (s[0] == 0xf4 && s[i] > 0x8f))) return 0;
  }
  return width;
}

static void whitespace(Parser *p) {
  while (p->at < p->size && (p->bytes[p->at] == ' ' || p->bytes[p->at] == '\t' ||
         p->bytes[p->at] == '\r' || p->bytes[p->at] == '\n')) ++p->at;
}

static int node(Parser *p, QjKind kind) {
  if ((size_t)p->doc->used == p->doc->node_capacity) return -1;
  int id = p->doc->used++;
  p->doc->nodes[id].kind = kind;
  p->doc->nodes[id].first = p->doc->nodes[id].next = -1;
  return id;
}

static int hex4(Parser *p, unsigned *out) {
  if (p->size - p->at < 4) return 0;
  unsigned value = 0;
  for (int i = 0; i < 4; ++i) {
    unsigned char c = p->bytes[p->at++];
    unsigned d;
    if (c >= '0' && c <= '9') d = c - '0';
    else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
    else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
    else return 0;
    value = value * 16 + d;
  }
  *out = value;
  return 1;
}

static int append(Parser *p, const void *s, size_t size) {
  QjDocument *d = p->doc;
  if (size > d->strings_capacity - d->strings_used) return 0;
  memcpy(d->strings + d->strings_used, s, size);
  d->strings_used += size;
  return 1;
}

static int string(Parser *p) {
  int id = node(p, QJ_STRING);
  if (id < 0 || p->at >= p->size || p->bytes[p->at++] != '"') return -1;
  size_t begin = p->doc->strings_used;
  while (p->at < p->size) {
    unsigned char c = p->bytes[p->at++];
    if (c == '"') {
      QjNode *n = &p->doc->nodes[id];
      n->text = p->doc->strings + begin;
      n->length = p->doc->strings_used - begin;
      return append(p, "", 1) ? id : -1;
    }
    if (c < 0x20) return -1;
    if (c == '\\') {
      if (p->at == p->size) return -1;
      c = p->bytes[p->at++];
      if (c == 'u') {
        unsigned value;
        if (!hex4(p, &value)) return -1;
        if (value >= 0xd800 && value <= 0xdbff) {
          if (p->size - p->at < 6 || p->bytes[p->at++] != '\\' ||
              p->bytes[p->at++] != 'u') return -1;
          unsigned low;
          if (!hex4(p, &low) || low < 0xdc00 || low > 0xdfff) return -1;
          value = 0x10000 + ((value - 0xd800) << 10) + low - 0xdc00;
        } else if (value >= 0xdc00 && value <= 0xdfff) return -1;
        unsigned char encoded[4];
        size_t length;
        if (value < 0x80) { encoded[0] = (unsigned char)value; length = 1; }
        else if (value < 0x800) {
          encoded[0] = (unsigned char)(0xc0 | (value >> 6));
          encoded[1] = (unsigned char)(0x80 | (value & 63)); length = 2;
        } else if (value < 0x10000) {
          encoded[0] = (unsigned char)(0xe0 | (value >> 12));
          encoded[1] = (unsigned char)(0x80 | ((value >> 6) & 63));
          encoded[2] = (unsigned char)(0x80 | (value & 63)); length = 3;
        } else {
          encoded[0] = (unsigned char)(0xf0 | (value >> 18));
          encoded[1] = (unsigned char)(0x80 | ((value >> 12) & 63));
          encoded[2] = (unsigned char)(0x80 | ((value >> 6) & 63));
          encoded[3] = (unsigned char)(0x80 | (value & 63)); length = 4;
        }
        if (!append(p, encoded, length)) return -1;
        continue;
      }
      switch (c) {
        case '"': case '\\': case '/': break;
        case 'b': c = '\b'; break;
        case 'f': c = '\f'; break;
        case 'n': c = '\n'; break;
        case 'r': c = '\r'; break;
        case 't': c = '\t'; break;
        default: return -1;
      }
    } else if (c >= 0x80) {
      --p->at;
      int width = qj_utf8_scalar(p->bytes + p->at, p->size - p->at);
      if (width <= 0 || !append(p, p->bytes + p->at, (size_t)width)) return -1;
      p->at += (size_t)width;
      continue;
    }
    if (!append(p, &c, 1)) return -1;
  }
  return -1;
}

/* One bounded hash index covers all objects, including deeply nested options.
   Owner identity prevents equal keys in different objects being duplicates. */
static int unique_key(Parser *p, int owner, int key) {
  QjNode *candidate = &p->doc->nodes[key];
  uint64_t hash = UINT64_C(14695981039346656037);
  for (size_t i = 0; i < candidate->length; ++i) {
    hash ^= (unsigned char)candidate->text[i]; hash *= UINT64_C(1099511628211);
  }
  size_t bucket = (size_t)(hash ^ ((uint64_t)(unsigned)owner * UINT64_C(11400714819323198485))) & (p->bucket_count - 1);
  for (int i = p->key_buckets[bucket]; i >= 0; i = p->doc->nodes[i].hash_next) {
    const QjNode *previous = &p->doc->nodes[i];
    if (previous->key_owner == owner && previous->key_hash == hash &&
        previous->length == candidate->length && !memcmp(previous->text, candidate->text, candidate->length)) return 0;
  }
  candidate->key_hash = hash; candidate->key_owner = owner;
  candidate->hash_next = p->key_buckets[bucket]; p->key_buckets[bucket] = key;
  return 1;
}

static int number(Parser *p) {
  int id = node(p, QJ_NUMBER);
  if (id < 0) return -1;
  size_t begin = p->at;
  int negative = p->bytes[p->at] == '-';
  if (negative && ++p->at == p->size) return -1;
  if (p->bytes[p->at] == '0') ++p->at;
  else {
    if (p->bytes[p->at] < '1' || p->bytes[p->at] > '9') return -1;
    do { ++p->at; } while (p->at < p->size && p->bytes[p->at] >= '0' && p->bytes[p->at] <= '9');
  }
  size_t integer_end = p->at;
  int is_integer = 1;
  if (p->at < p->size && p->bytes[p->at] == '.') {
    is_integer = 0; ++p->at;
    size_t digits = p->at;
    while (p->at < p->size && p->bytes[p->at] >= '0' && p->bytes[p->at] <= '9') ++p->at;
    if (p->at == digits) return -1;
  }
  if (p->at < p->size && (p->bytes[p->at] == 'e' || p->bytes[p->at] == 'E')) {
    is_integer = 0; ++p->at;
    if (p->at < p->size && (p->bytes[p->at] == '+' || p->bytes[p->at] == '-')) ++p->at;
    size_t digits = p->at;
    while (p->at < p->size && p->bytes[p->at] >= '0' && p->bytes[p->at] <= '9') ++p->at;
    if (p->at == digits) return -1;
  }
  uint64_t magnitude = 0, ceiling = (uint64_t)INT64_MAX + (unsigned)negative;
  if (is_integer) {
    for (size_t i = begin + (unsigned)negative; i < integer_end; ++i) {
      unsigned digit = p->bytes[i] - '0';
      if (magnitude > (ceiling - digit) / 10) { is_integer = 0; break; }
      magnitude = magnitude * 10 + digit;
    }
  }
  QjNode *n = &p->doc->nodes[id];
  n->text = (const char *)p->bytes + begin;
  n->length = p->at - begin;
  n->integer_valid = is_integer;
  if (is_integer) n->integer = negative ? -(int64_t)(magnitude - (magnitude != 0)) - (magnitude != 0) : (int64_t)magnitude;
  return id;
}

static int value(Parser *p, int *opens) {
  whitespace(p);
  *opens = 0;
  if (p->at == p->size) return -1;
  unsigned char c = p->bytes[p->at];
  if (c == '{' || c == '[') {
    ++p->at; *opens = 1;
    return node(p, c == '{' ? QJ_OBJECT : QJ_ARRAY);
  }
  if (c == '"') return string(p);
  if (c == '-' || (c >= '0' && c <= '9')) return number(p);
  const char *literal;
  QjKind kind;
  if (c == 't') { literal = "true"; kind = QJ_BOOL; }
  else if (c == 'f') { literal = "false"; kind = QJ_BOOL; }
  else if (c == 'n') { literal = "null"; kind = QJ_NULL; }
  else return -1;
  size_t length = strlen(literal);
  if (length > p->size - p->at || memcmp(p->bytes + p->at, literal, length)) return -1;
  p->at += length;
  int id = node(p, kind);
  if (id >= 0) p->doc->nodes[id].boolean = c == 't';
  return id;
}

int qj_parse(QjDocument *doc, const unsigned char *bytes, size_t size) {
  memset(doc, 0, sizeof(*doc));
  doc->root = -1;
  if (!size || size > QJ_DOCUMENT_BYTES) return 0;
  /* Every node/frame consumes input bytes. Allocating size+1 entries gives a
     syntax-independent bound, with no extra depth/node admission restriction. */
  doc->node_capacity = doc->strings_capacity = size + 1;
  doc->nodes = calloc(doc->node_capacity, sizeof(*doc->nodes));
  doc->strings = malloc(doc->strings_capacity);
  doc->source = malloc(size + 1);
  Frame *frames = malloc((size + 1) * sizeof(*frames));
  size_t buckets = 1;
  while (buckets < 2 * (size + 1)) buckets *= 2;
  int *index = malloc(buckets * sizeof(*index));
  if (!doc->nodes || !doc->strings || !doc->source || !frames || !index) {
    free(frames); free(index); return 0;
  }
  for (size_t i = 0; i < buckets; ++i) index[i] = -1;
  memcpy(doc->source, bytes, size); doc->source[size] = 0;
  Parser p = {doc, (const unsigned char *)doc->source, size, 0, index, buckets};
  int opens = 0, okay = 1;
  doc->root = value(&p, &opens);
  size_t depth = 0;
  if (doc->root < 0) okay = 0;
  else if (opens) frames[depth++] = (Frame){doc->root, -1, -1, 0};
  while (okay && depth) {
    whitespace(&p);
    if (p.at == size) { okay = 0; break; }
    Frame *frame = &frames[depth - 1];
    QjNode *container = &doc->nodes[frame->id];
    int object = container->kind == QJ_OBJECT;
    unsigned char end = object ? '}' : ']';
    if (frame->state == 4) {
      unsigned char c = p.bytes[p.at++];
      if (c == end) { --depth; continue; }
      if (c != ',') { okay = 0; break; }
      frame->state = 1; continue;
    }
    if ((frame->state == 0 || frame->state == 1) && object) {
      if (frame->state == 0 && p.bytes[p.at] == end) { ++p.at; --depth; continue; }
      int key = string(&p);
      if (key < 0 || !unique_key(&p, frame->id, key)) { okay = 0; break; }
      frame->key = key; frame->state = 2; continue;
    }
    if (frame->state == 2) {
      if (p.bytes[p.at++] != ':') { okay = 0; break; }
      frame->state = 3; continue;
    }
    if (!object && frame->state == 0 && p.bytes[p.at] == end) { ++p.at; --depth; continue; }
    int item = value(&p, &opens);
    if (item < 0) { okay = 0; break; }
    int first = object ? frame->key : item;
    if (frame->tail < 0) container->first = first;
    else doc->nodes[frame->tail].next = first;
    if (object) doc->nodes[frame->key].next = item;
    frame->tail = item; frame->state = 4; ++container->count;
    if (opens) frames[depth++] = (Frame){item, -1, -1, 0};
  }
  whitespace(&p);
  free(frames); free(index);
  return okay && p.at == size;
}

void qj_free(QjDocument *doc) {
  free(doc->nodes); free(doc->strings); free(doc->source);
  doc->nodes = NULL; doc->strings = doc->source = NULL;
}

int qj_equal(const QjNode *node, const char *text) {
  return node && node->kind == QJ_STRING && strlen(text) == node->length && !memcmp(node->text, text, node->length);
}

int qj_cstring(const QjNode *node) {
  return node && node->kind == QJ_STRING && !memchr(node->text, 0, node->length);
}

const QjNode *qj_get(const QjDocument *doc, const QjNode *object, const char *key) {
  if (!object || object->kind != QJ_OBJECT) return NULL;
  for (int i = object->first; i >= 0;) {
    const QjNode *k = &doc->nodes[i];
    if (qj_equal(k, key)) return &doc->nodes[k->next];
    i = doc->nodes[k->next].next;
  }
  return NULL;
}

int qj_closed(const QjDocument *doc, const QjNode *object, const char *const *keys, size_t count) {
  if (!object || object->kind != QJ_OBJECT) return 0;
  for (int i = object->first; i >= 0;) {
    const QjNode *k = &doc->nodes[i];
    size_t j = 0;
    while (j < count && !qj_equal(k, keys[j])) ++j;
    if (j == count) return 0;
    i = doc->nodes[k->next].next;
  }
  return 1;
}
