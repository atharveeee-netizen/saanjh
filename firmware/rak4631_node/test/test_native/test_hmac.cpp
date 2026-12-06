#include <stdio.h>
#include <string.h>

#include <unity.h>

#include "saanjh_hmac.h"

using namespace saanjh;

static void hex_of(const uint8_t* d, size_t n, char* out) {
  for (size_t i = 0; i < n; ++i) snprintf(out + 2 * i, 3, "%02x", d[i]);
}

void test_sha256_abc() {
  // FIPS 180-4 example "abc".
  Sha256 ctx;
  uint8_t out[SHA256_DIGEST];
  char hex[2 * SHA256_DIGEST + 1];
  sha256_init(ctx);
  sha256_update(ctx, reinterpret_cast<const uint8_t*>("abc"), 3);
  sha256_final(ctx, out);
  hex_of(out, sizeof(out), hex);
  TEST_ASSERT_EQUAL_STRING(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", hex);
}

void test_sha256_two_blocks() {
  // FIPS 180-4 example, 56-byte message (padding spills into a second block).
  const char* msg = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
  Sha256 ctx;
  uint8_t out[SHA256_DIGEST];
  char hex[2 * SHA256_DIGEST + 1];
  sha256_init(ctx);
  sha256_update(ctx, reinterpret_cast<const uint8_t*>(msg), strlen(msg));
  sha256_final(ctx, out);
  hex_of(out, sizeof(out), hex);
  TEST_ASSERT_EQUAL_STRING(
      "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1", hex);
}

void test_hmac_rfc4231_case1() {
  uint8_t key[20];
  memset(key, 0x0b, sizeof(key));
  uint8_t out[SHA256_DIGEST];
  char hex[2 * SHA256_DIGEST + 1];
  hmac_sha256(key, sizeof(key), reinterpret_cast<const uint8_t*>("Hi There"), 8, out);
  hex_of(out, sizeof(out), hex);
  TEST_ASSERT_EQUAL_STRING(
      "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", hex);
}

void test_hmac_rfc4231_case2() {
  const char* key = "Jefe";
  const char* data = "what do ya want for nothing?";
  uint8_t out[SHA256_DIGEST];
  char hex[2 * SHA256_DIGEST + 1];
  hmac_sha256(reinterpret_cast<const uint8_t*>(key), 4,
              reinterpret_cast<const uint8_t*>(data), strlen(data), out);
  hex_of(out, sizeof(out), hex);
  TEST_ASSERT_EQUAL_STRING(
      "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843", hex);
}

void test_hmac_rfc4231_case6_long_key() {
  // 131-byte key (longer than the block) is hashed first.
  uint8_t key[131];
  memset(key, 0xaa, sizeof(key));
  const char* data = "Test Using Larger Than Block-Size Key - Hash Key First";
  uint8_t out[SHA256_DIGEST];
  char hex[2 * SHA256_DIGEST + 1];
  hmac_sha256(key, sizeof(key), reinterpret_cast<const uint8_t*>(data), strlen(data),
              out);
  hex_of(out, sizeof(out), hex);
  TEST_ASSERT_EQUAL_STRING(
      "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54", hex);
}

void test_ct_equal() {
  const uint8_t a[] = {1, 2, 3, 4};
  const uint8_t b[] = {1, 2, 3, 5};
  TEST_ASSERT_TRUE(ct_equal(a, a, 4));
  TEST_ASSERT_FALSE(ct_equal(a, b, 4));
}
