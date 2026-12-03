#include "strict_json.h"
#include "sha256.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void require(int okay, const char *message) {
  if (!okay) { fprintf(stderr, "%s\n", message); exit(1); }
}

static void parse_case(const char *bytes, int expected) {
  QjDocument document;
  require(qj_parse(&document, (const unsigned char *)bytes, strlen(bytes)) == expected, bytes);
  qj_free(&document);
}

static void hash_case(const char *text, const char *expected) {
  QfliSha256 hash;
  qfli_sha256_init(&hash);
  /* Fragmented updates exercise block edges as well as the padding path. */
  for (size_t i = 0; i < strlen(text); ++i) qfli_sha256_update(&hash, text + i, 1);
  char actual[65]; qfli_sha256_hex(&hash, actual);
  require(!strcmp(actual, expected), "SHA-256 vector mismatch");
}

void qfli_driver_unit_tests(void);

int main(void) {
  require(getenv("GITHUB_ACTIONS") && !strcmp(getenv("GITHUB_ACTIONS"), "true"),
          "Run these regressions only on a GitHub-hosted Linux runner");
  parse_case("{\"stdinPresent\":false,\"argv\":[\"\",\"a\\u4e2d\"],\"n\":120000}", 1);
  parse_case("{\"a\":{\"a\":1},\"b\":[true,null,1]}", 1);
  parse_case("{\"a\":1,\"a\":2}", 0);
  parse_case("{\"a\":1,\"\\u0061\":2}", 0);
  parse_case("{\"nested\":{\"a\":1,\"a\":2}}", 0);
  parse_case("[1,]", 0);
  parse_case("{\"a\":1,}", 0);
  parse_case("{\"a\":01}", 0);
  parse_case("{\"a\":1.}", 0);
  parse_case("{\"a\":1e+}", 0);
  parse_case("{\"a\":NaN}", 0);
  parse_case("{\"a\":true}tail", 0);
  parse_case("\xef\xbb\xbf{}", 0);
  parse_case("{\"a\":\"\xff\"}", 0);
  parse_case("{\"a\":\"\xed\xa0\x80\"}", 0);
  parse_case("{\"a\":\"\\ud800\"}", 0);
  parse_case("{\"a\":\"\\udc00\"}", 0);
  parse_case("{\"a\":\"\\ud800x\"}", 0);
  parse_case("{\"a\":\"\\ud83d\\ude00\"}", 1);
  /* The byte budget, not a lower depth/node cap, is the admission bound. */
  char *deep = malloc(65538), *many = malloc(65538);
  require(deep && many, "Parser fixture allocation failed");
  memset(deep, '[', 32767); deep[32767] = '0';
  memset(deep + 32768, ']', 32767); deep[65535] = ' '; deep[65536] = 0;
  parse_case(deep, 1);
  deep[65536] = ' '; deep[65537] = 0; parse_case(deep, 0);
  many[0] = '[';
  for (size_t i = 0; i < 32767; ++i) {
    many[1 + i * 2] = '0'; many[2 + i * 2] = i == 32766 ? ']' : ',';
  }
  many[65535] = ' '; many[65536] = 0; parse_case(many, 1);
  free(deep); free(many);
  parse_case("{\"x\\u0000y\":0,\"x\\u0000y\":1}", 0);

  QjDocument document;
  const char *example = "{\"a\":1,\"b\":false,\"c\":[\"x\",\"y\"],\"d\":{\"z\":2},"
                        "\"float\":1.0,\"nul\":\"a\\u0000b\",\"large\":9223372036854775808,"
                        "\"min\":-9223372036854775808}";
  require(qj_parse(&document, (const unsigned char *)example, strlen(example)), "Example parse failed");
  const QjNode *root = &document.nodes[document.root];
  const QjNode *a = qj_get(&document, root, "a");
  const QjNode *b = qj_get(&document, root, "b");
  const QjNode *c = qj_get(&document, root, "c");
  const QjNode *d = qj_get(&document, root, "d");
  require(a && a->kind == QJ_NUMBER && a->integer_valid && a->integer == 1, "Integer type lost");
  require(b && b->kind == QJ_BOOL && !b->boolean, "Native false lost");
  require(c && c->kind == QJ_ARRAY && c->count == 2 && c->first >= 0, "Array shape lost");
  const QjNode *first = &document.nodes[c->first];
  require(first->next >= 0 && qj_equal(first, "x") &&
          qj_equal(&document.nodes[first->next], "y"), "Array order lost");
  const QjNode *nested = qj_get(&document, d, "z");
  require(nested && nested->integer == 2, "Nested lookup lost");
  const QjNode *fraction = qj_get(&document, root, "float");
  const QjNode *large = qj_get(&document, root, "large");
  const QjNode *minimum = qj_get(&document, root, "min");
  require(fraction && !fraction->integer_valid && fraction->length == 3 &&
          !memcmp(fraction->text, "1.0", 3), "Float token coerced or lost");
  require(!qj_cstring(qj_get(&document, root, "nul")), "NUL accepted as C string");
  require(large && !large->integer_valid, "Integer overflow accepted");
  require(minimum && minimum->integer == INT64_MIN, "INT64_MIN not preserved");
  const char *const allowed[] = {"a","b","c","d","float","nul","large","min"};
  require(qj_closed(&document, root, allowed, 8), "Closed vocabulary rejected");
  require(!qj_closed(&document, root, allowed, 7), "Unknown key accepted");
  qj_free(&document);

  require(qj_utf8_scalar((const unsigned char *)"\xf0\x9f\x98\x80", 4) == 4, "UTF-8 scalar lost");
  require(qj_utf8_scalar((const unsigned char *)"\xf0\x9f", 2) == -1, "Partial UTF-8 not retained");
  require(qj_utf8_scalar((const unsigned char *)"\xe0\x80", 2) == 0, "Overlong UTF-8 accepted");
  hash_case("", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  hash_case("abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  hash_case("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
            "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  qfli_driver_unit_tests();
  return 0;
}
