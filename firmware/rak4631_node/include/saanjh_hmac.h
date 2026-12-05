#pragma once

// Compact SHA-256 (FIPS 180-4) and HMAC-SHA256 (RFC 2104) for protocol v2 frame MACs.
//
// NOTICE: written for SAANJH from the FIPS 180-4 specification. Its structure follows
// Brad Conte's crypto-algorithms sha256.c, which is released into the public domain
// (https://github.com/B-Con/crypto-algorithms). No code from other projects is copied
// verbatim; this file is under the repository's licence. Verified against the FIPS
// "abc" vector and RFC 4231 HMAC-SHA256 test cases in test/test_native/test_hmac.cpp.

#include <stddef.h>
#include <stdint.h>

namespace saanjh {

constexpr size_t SHA256_BLOCK = 64;
constexpr size_t SHA256_DIGEST = 32;

struct Sha256 {
  uint32_t state[8];
  uint64_t bit_len;
  uint8_t block[SHA256_BLOCK];
  size_t block_len;
};

void sha256_init(Sha256& ctx);
void sha256_update(Sha256& ctx, const uint8_t* data, size_t len);
void sha256_final(Sha256& ctx, uint8_t out[SHA256_DIGEST]);

// HMAC-SHA256. Keys longer than 64 bytes are hashed first, as RFC 2104 requires.
void hmac_sha256(const uint8_t* key, size_t key_len, const uint8_t* data,
                 size_t data_len, uint8_t out[SHA256_DIGEST]);

// Constant-time comparison of two byte strings of length n.
bool ct_equal(const uint8_t* a, const uint8_t* b, size_t n);

}
