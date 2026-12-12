// Force the low half to wrap between 32-bit reads on both SoC profiles.
#include "mtime.h"
__attribute__((naked)) void _start() {
  __asm__ volatile("li sp, 0x0f002000");
  __asm__ volatile("call run");
  __asm__ volatile("ebreak");
  __asm__ volatile("1: j 1b");
}

long run(void) {
  *(volatile unsigned long long *)CLINT_MTIME = 0xfffffff9ULL;
#ifdef TORN_READ
  unsigned int lo = *(volatile unsigned int *)CLINT_MTIME;
  unsigned int hi = *(volatile unsigned int *)(CLINT_MTIME + 4);
  unsigned long long result = ((unsigned long long)hi << 32) | lo;
#else
  unsigned long long result = rd_mtime();
#endif
  *(volatile unsigned long long *)0x0f000a00UL = result;
  return result < 0x100000000ULL || result >= 0x100010000ULL;
}
