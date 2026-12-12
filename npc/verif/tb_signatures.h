// Bare-core result contracts. A write of zero must be observed, not inferred
// from calloc. Offsets are bytes from the SRAM result base, little endian.
#pragma once
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <string>

struct ExpectedWrite {
  unsigned offset;
  uint64_t value;
  unsigned bytes = 8;
};

struct Signature {
  static constexpr uint32_t base = 0x0f000000;
  bool written[32] = {};

  void note(uint32_t addr) {
    if (addr >= base && addr - base < sizeof(written)) written[addr - base] = true;
  }

  bool check(const std::string &name, const uint8_t *sram, const uint64_t *gpr) const {
    auto expect = [&](std::initializer_list<ExpectedWrite> writes) {
      bool ok = true;
      for (const auto &w : writes) {
        uint64_t actual = 0;
        bool seen = true;
        for (unsigned i = 0; i < w.bytes; ++i) {
          actual |= uint64_t(sram[w.offset + i]) << (i * 8);
          seen &= written[w.offset + i];
        }
        if (!seen || actual != w.value) {
          fprintf(stderr, "[SIGNATURE] %s +%u width=%u expected=%016llx got=%016llx written=%d\n",
                  name.c_str(), w.offset, w.bytes, (unsigned long long)w.value,
                  (unsigned long long)actual, seen);
          ok = false;
        }
      }
      return ok;
    };
    constexpr uint64_t a = 0x1122334455667788ULL, b = 0xaabbccddULL;
    constexpr uint64_t pass = 0x600d000000000001ULL;
    if (name == "bug2_csr")       return expect({{0, 0x12345678}, {8, 0x12345678}});
    if (name == "bug3_div")       return expect({{0, ~0ULL}, {8, ~4ULL}, {16, ~0ULL}, {24, 0}});
    if (name == "bug4_fencei")    return expect({{0, 0x42, 1}, {4, 0x4c, 1}});
    if (name == "cache_data")     return expect({{0, a}, {8, b}, {16, a+b}, {24, a+b}});
    if (name == "cache_region")   return expect({{0, a+b}, {8, a}, {16, b}});
    if (name == "fencei_cache")   return expect({{0, 0x12345678}});
    if (name == "fencei_pipeline") return expect({{0, 0x11, 4}, {8, 0x22, 4}, {16, 0x5a5a, 4}});
    if (name == "lduse_fwd")      return expect({{0, pass}});
    if (name == "partial_store")  return expect({{0, a}, {8, 0x11223344deadbeefULL}, {16, a}, {24, a}});
    if (name == "pmem_stress")    return expect({{0, 0}, {8, 1024}});
    if (name == "psram_burst" || name == "memtest") return expect({{0, 0}});
    if (name == "shift_fwd")      return expect({{0, 0, 4}, {8, 0x8000, 4}});
    if (name == "inst_misaligned" || name == "mret_status" || name == "residual_mret") {
      bool ok = expect({{8, pass}});
      for (unsigned i = 16; i < 24; ++i) {
        if (written[i]) {
          fprintf(stderr, "[SIGNATURE] %s wrote failure slot +16\n", name.c_str());
          return false;
        }
      }
      if (name != "residual_mret" && (!gpr || gpr[10] != 0)) {
        fprintf(stderr, "[SIGNATURE] %s missing or nonzero a0\n", name.c_str());
        return false;
      }
      return ok;
    }
    fprintf(stderr, "[SIGNATURE] no result contract for %s\n", name.c_str());
    return false;
  }
};
