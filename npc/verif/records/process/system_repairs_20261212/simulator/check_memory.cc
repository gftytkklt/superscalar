// Test the actual DPI helpers with generated model headers. No simulated clock.
#include <memory.h>
#include <cstdio>
#include <cstring>

static bool short_read;
extern "C" size_t __real_fread(void *, size_t, size_t, FILE *);
extern "C" size_t __wrap_fread(void *dst, size_t size, size_t count, FILE *fp) {
  return __real_fread(dst, size, count - (short_read && count), fp);
}

int main(int argc, char **argv) {
  if (argc != 2) return 1;
  int32_t data;
  if (!strcmp(argv[1], "flash-oob")) {
    flash_read(FLSAH_SIZE - 3, &data);
    return 1;
  }
  if (!strcmp(argv[1], "mrom-oob")) {
    mrom_read(MROM_BASE + MROM_SIZE, &data);
    return 1;
  }
  memset(flash, 0xaa, FLSAH_SIZE);
  short_read = true;
  if (init_memory(argv[1], FLASH)) return 1;
  short_read = false;
  if (!init_memory(argv[1], FLASH)) return 1;
  flash_read(0, &data);
  if ((uint32_t)data != 0xfedcba98) return 1;
  for (int i = 4; i < FLSAH_SIZE; ++i)
    if (flash[i] != 0) return 1;
  flash_read(FLSAH_SIZE - 4, &data);
  if (data != 0) return 1;
  mrom_read(MROM_BASE + MROM_SIZE - 1, &data);
  if (data != 0) return 1;
  puts("DPI memory PASS (short read rejected, LE, zero tail, last words)");
}
