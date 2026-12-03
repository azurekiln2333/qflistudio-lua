#ifndef QFLI_SHA256_H
#define QFLI_SHA256_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
  uint32_t state[8];
  uint64_t bytes;
  unsigned char block[64];
  size_t used;
} QfliSha256;
void qfli_sha256_init(QfliSha256 *hash);
void qfli_sha256_update(QfliSha256 *hash, const void *data, size_t size);
void qfli_sha256_hex(QfliSha256 *hash, char hex[65]);

#endif
