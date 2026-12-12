#include <memory.h>
#include <cstdio>
#include <cstdlib>

// Match the REF's initially zeroed flash tail and unprogrammed MROM.
static uint8_t flash_storage[FLSAH_SIZE];
static uint8_t mrom_storage[MROM_SIZE];
uint8_t *flash = flash_storage;
uint8_t *mrom = mrom_storage;

static int32_t read_word(const uint8_t *bytes, uint32_t index, uint32_t capacity) {
  if (index > capacity - 4) {
    fprintf(stderr, "DPI memory read outside backing store: offset=0x%x size=0x%x\n",
            index, capacity);
    exit(2);
  }
  return ((uint32_t)bytes[index]) |
         ((uint32_t)bytes[index + 1] << 8) |
         ((uint32_t)bytes[index + 2] << 16) |
         ((uint32_t)bytes[index + 3] << 24);
}

void flash_read(int32_t addr, int32_t *data) {
  // SPI gives a byte offset, not a CPU physical address.
  *data = read_word(flash, (uint32_t)addr, FLSAH_SIZE);
}

void mrom_read(int32_t addr, int32_t *data) {
  const uint32_t index = ((uint32_t)addr - MROM_BASE) & ~3u;
  *data = read_word(mrom, index, MROM_SIZE);
}

bool load_proc(char *path, void *dest, uint64_t capacity) {
  if (!path || !*path) {
    fprintf(stderr, "no program provided\n");
    return false;
  }
  FILE *fp = fopen(path, "rb");
  if (!fp) {
    perror(path);
    return false;
  }
  long size = fseek(fp, 0, SEEK_END) == 0 ? ftell(fp) : -1;
  bool ok = size > 0 && (uint64_t)size <= capacity &&
            fseek(fp, 0, SEEK_SET) == 0 &&
            fread(dest, 1, (size_t)size, fp) == (size_t)size &&
            fgetc(fp) == EOF && !ferror(fp);
  if (fclose(fp) != 0 || !ok) {
    fprintf(stderr, "invalid or incomplete image: %s (size=%ld, capacity=%zu)\n",
            path, size, (size_t)capacity);
    return false;
  }
  memset((uint8_t *)dest + size, 0, capacity - size);
  printf("The image is %s, size = %ld\n", path, size);
  return true;
}

bool init_memory(char *path, int type) {
  if (type == FLASH) return load_proc(path, flash, FLSAH_SIZE);
  if (type == MROM) return load_proc(path, mrom, MROM_SIZE);
  fprintf(stderr, "unknown memory type\n");
  return false;
}
