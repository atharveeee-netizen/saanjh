// Host (PC) build of the one-board bench node, for `scripts/bench_demo.py --loopback`.
//
// Links the SAME firmware sources the bench1 image uses (bench_node.cpp,
// node_controller.cpp, saanjh_protocol.cpp, saanjh_hmac.cpp) with the bench1 -D flags
// from platformio.ini, and replaces only the Arduino shell: stdin/stdout instead of
// USB serial, a scaled monotonic clock instead of millis(), and a simulated TMP117.
// It is NOT built by PlatformIO (it lives outside src/). POSIX only (poll(2)).
//
//   bench_host [--speed N] [--temp C|none]
//     --speed N   run the node clock N times faster than wall time (default 1)
//     --temp C    simulated TMP117 reading in deg C (default 24.5); "none" = absent
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <chrono>

#include "bench_node.h"
#include "config.h"
#include "saanjh_protocol.h"

using namespace saanjh;
using namespace saanjh::bench;

static void emit_line(void*, const char* line) {
  fputs(line, stdout);
  fputc('\n', stdout);
  fflush(stdout);
}

int main(int argc, char** argv) {
  double speed = 1.0;
  bool temp_valid = true;
  float temp_c = 24.5f;
  for (int i = 1; i < argc; ++i) {
    if (!strcmp(argv[i], "--speed") && i + 1 < argc) {
      speed = atof(argv[++i]);
      if (!(speed > 0.0)) speed = 1.0;
    } else if (!strcmp(argv[i], "--temp") && i + 1 < argc) {
      ++i;
      if (!strcmp(argv[i], "none")) {
        temp_valid = false;
      } else {
        temp_c = static_cast<float>(atof(argv[i]));
      }
    }
  }

  const auto t0 = std::chrono::steady_clock::now();
  auto now_ms = [&]() -> uint32_t {
    const double ms = std::chrono::duration<double, std::milli>(
                          std::chrono::steady_clock::now() - t0)
                          .count();
    return static_cast<uint32_t>(static_cast<uint64_t>(ms * speed));
  };

  static BenchNode node(SAANJH_NODE_ID, SAANJH_RESERVE_PCT, SAANJH_BATTERY_CAPACITY_WH,
                        SAANJH_TELEMETRY_MS, emit_line, nullptr);
  const bool key_ok = set_key_hex(SAANJH_LORA_KEY_HEX);
  node.set_temperature(temp_valid, temp_c);
  node.log("SAANJH node %u fw %s BENCH-ONE-BOARD HOST LOOPBACK (x%.0f clock)",
           SAANJH_NODE_ID, SAANJH_FW_VERSION, speed);
  node.log("KEY %s", key_ok ? "public development key: NOT for deployment"
                            : "invalid: no frame can be sent or accepted");
  node.log("TMP117 %s", temp_valid ? "SIMULATED on host" : "MISSING (temp_c placeholder)");
  node.log("HEARTBEAT timeout %lu ms, telemetry every %lu ms, drain %.2f%%/min",
           static_cast<unsigned long>(SAANJH_GATEWAY_TIMEOUT_MS),
           static_cast<unsigned long>(SAANJH_TELEMETRY_MS),
           node.soc().drain_pct_per_min());
  node.begin(now_ms(), false);

  char buf[256];
  for (;;) {
    struct pollfd pfd = {STDIN_FILENO, POLLIN, 0};
    const int r = poll(&pfd, 1, 2);
    if (r > 0 && (pfd.revents & (POLLIN | POLLHUP))) {
      const ssize_t n = read(STDIN_FILENO, buf, sizeof(buf));
      if (n <= 0) break;  // EOF: the demo script closed the link
      for (ssize_t i = 0; i < n; ++i) node.feed_char(buf[i], now_ms());
    }
    node.tick(now_ms());
  }
  return 0;
}
