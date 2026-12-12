// Run from a separate test process with the adapter and local Spike libraries.
#include "difftest.cc"

int main() {
  difftest_init(0);
  auto mmu = p->get_mmu();
  // The simulator still uses the config after difftest_init() has returned.
  if (mmu->is_misaligned_enabled()) return 1;
  const reg_t base = 0x80001000;
  mmu->store<uint32_t>(base, 0x12345678);
  if (mmu->load<uint32_t>(base) != 0x12345678) return 2;
  try {
    (void)mmu->load<uint32_t>(base + 1);
    return 3;
  } catch (const trap_load_address_misaligned&) {}
  try {
    mmu->store<uint32_t>(base + 1, 0xabcd);
    return 4;
  } catch (const trap_store_address_misaligned&) {}
  if (mmu->load<uint32_t>(base) != 0x12345678) return 5;
  puts("Spike config PASS (post-init read, aligned round trip, misaligned load/store traps)");
}
