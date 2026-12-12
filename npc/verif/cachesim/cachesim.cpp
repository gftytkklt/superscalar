#include "cachesim.h"
#include <stdexcept>

namespace ysyx {

RegionCost::RegionCost() {
  // 初值：来自早期 npc sim（microbench test），可通过 RegionCost 覆盖。
  // 已测：PSRAM 读refill 490 / 写refill 657(含脏回写) ；flash 读refill 1309；
  //      SRAM MMIO 直达 ≈8；其它 MMIO ≈4；SDRAM 无样本(暂取≈PSRAM)。
  for (int i=0;i<R_NUM;i++){ base[i]=0; base_w[i]=0; wb[i]=0; mmio[i]=0; }
  base[R_PSRAM] = 490;  base[R_FLASH] = 1309; base[R_SDRAM] = 490;
  base[R_SRAM]  = 0;    base[R_MMIO]  = 0;
  wb[R_PSRAM]   = 167;  wb[R_FLASH]  = 1000; wb[R_SDRAM] = 167;
  wb[R_SRAM]    = 0;    wb[R_MMIO]   = 0;
  mmio[R_SRAM]  = 8;    mmio[R_MMIO]  = 4;    mmio[R_PSRAM]=mmio[R_FLASH]=mmio[R_SDRAM]=0;
  hit = 2;
}

static bool power_of_two(uint64_t n) { return n && !(n & (n - 1)); }

bool make_cache_from_srams(int nsram, bool is_icache, uint64_t want_block,
                           uint32_t want_ways, CacheParams* out, std::string* err) {
  if (err) err->clear();
  if (!out || nsram <= 0) { if (err)*err="invalid SRAM count or output"; return false; }
  if (want_block < 16 || !power_of_two(want_block) || want_block > (1ull << 26)) {
    if (err) *err="block must be a power of two >=16, with 64 sets in a 32-bit address space";
    return false;
  }
  if (want_ways == 0) { if (err)*err="ways must >0"; return false; }
  const uint64_t need = 16ull * nsram;
  if (want_ways * want_block != need) {
    if (err) { char b[128]; snprintf(b,sizeof b,"ways*block(=%llu) != 16*nsram(=%llu)",
      (unsigned long long)(want_ways*want_block),(unsigned long long)need); *err=b; }
    return false;
  }
  out->block_bytes = want_block;
  out->sets = 64;
  out->ways = want_ways;
  out->is_icache = is_icache;
  return true;
}

Cache::Cache(const CacheParams& p) : p_(p) {
  if (!power_of_two(p_.block_bytes) || !power_of_two(p_.sets) ||
      !p_.ways || p_.block_bytes > (1ull << 32) / p_.sets)
    throw std::invalid_argument("invalid cache geometry for 32-bit addresses");
  cache_.assign(p_.sets, std::vector<Line>(p_.ways));
  set_mask_ = p_.sets - 1;
  offset_bits_ = 0;
  for (uint64_t b=p_.block_bytes; b>1; b>>=1) ++offset_bits_;
  tag_shift_ = offset_bits_;
  for (uint32_t s=p_.sets; s>1; s>>=1) ++tag_shift_;
  hits_=misses_=refill_cycles_=wb_cycles_=mmio_cycles_=direct_cycles_=0;
  mandatory_=capacity_=conflict_=0; rr_ptr_=0;
  for (int i=0;i<R_NUM;i++){ miss_r_[i]=miss_w_[i]=0; }
}

Region Cache::region_of(uint32_t a) const {
  if (a>=0x80000000u && a<0x80400000u) return R_PSRAM;
  if (a>=0x30000000u && a<0x40000000u) return R_FLASH;
  if (a>=0xa0000000u && a<0xa8000000u) return R_SDRAM;
  if (a>=0x0f000000u && a<0x0f002000u) return R_SRAM;
  return R_MMIO;
}

uint64_t Cache::refill_cost(uint32_t addr, OpType op) const {
  Region r = region_of(addr);
  double scale = (double)p_.block_bytes / 32.0;   // refill 长度按块大小比例
  uint64_t b = (op==OP_WRITE && p_.cost.base_w[r]) ? p_.cost.base_w[r] : p_.cost.base[r];
  return (uint64_t)((double)b * scale);
}
uint64_t Cache::writeback_cost(uint32_t addr) const {
  Region r = region_of(addr);
  double scale = (double)p_.block_bytes / 32.0;
  return (uint64_t)((double)p_.cost.wb[r] * scale);
}
uint64_t Cache::mmio_cost(uint32_t addr) const {
  return p_.cost.mmio[region_of(addr)];
}

uint64_t Cache::access(OpType op, uint32_t addr) {
  Region r = region_of(addr);
  // 非缓存区（SRAM / 其它MMIO）：不缓存，直接访问。
  if (r==R_SRAM || r==R_MMIO) { mmio_cycles_ += mmio_cost(addr); return mmio_cost(addr); }

  uint64_t tag = uint64_t(addr) >> tag_shift_;
  uint32_t set = (uint64_t(addr) >> offset_bits_) & set_mask_;

  std::vector<Line>& s = cache_[set];
  // 命中
  int hit_way=-1;
  for (int w=0;w<(int)p_.ways;w++) if (s[w].valid && s[w].tag==tag) { hit_way=w; break; }
  if (hit_way>=0) {
    if (!p_.is_icache && op==OP_WRITE) s[hit_way].dirty=true;
    hits_++; direct_cycles_ += p_.cost.hit; return p_.cost.hit;
  }
  // 缺失
  misses_++;
  if (op==OP_WRITE) miss_w_[r]++; else miss_r_[r]++;
  uint64_t wb = 0;
  int empty_way=-1;
  for (int w=0;w<(int)p_.ways;w++) if (!s[w].valid) { empty_way=w; break; }
  if (empty_way>=0) {
    mandatory_++; s[empty_way].tag=tag; s[empty_way].valid=true; s[empty_way].dirty=false;
  } else {
    // 替换：与 RTL 对齐（2 路：way0 有效且 way1 无效→填 way1（上面已覆盖），否则换 way0）；
    // ways>2 为 DSE 假设配置，用轮转近似 LRU。
    int evict_way = (p_.ways==2) ? 0 : (int)(rr_ptr_++ % p_.ways);
    // 3C 近似：替换即计 capacity（冲突/容量不再细分）
    capacity_++;
    if (s[evict_way].dirty && !p_.is_icache) {
      uint32_t victim = (s[evict_way].tag << tag_shift_) | (uint64_t(set) << offset_bits_);
      wb = writeback_cost(victim);
      wb_cycles_ += wb;
    }
    s[evict_way].tag=tag; s[evict_way].valid=true; s[evict_way].dirty=false;
  }
  // 写分配：缺失后置 dirty（写回语义）
  if (!p_.is_icache && op==OP_WRITE) {
    for (int w=0;w<(int)p_.ways;w++) if (s[w].valid && s[w].tag==tag) { s[w].dirty=true; break; }
  }
  uint64_t rc = refill_cost(addr, op);
  refill_cycles_ += rc;
  return rc + wb;
}

uint64_t replay(Cache& c, const std::vector<Access>& tr) {
  uint64_t total=0;
  for (auto& a : tr) total += c.access(a.op, a.addr);
  return total;
}

void Cache::print(FILE* f, const char* tag) const {
  fprintf(f, "[%s] blk=%lluB sets=%u ways=%u  access=%llu hit=%llu miss=%llu rate=%.3f%% "
             "refill=%llu wb=%llu mmio=%llu direct=%llu total_costs=%llu\n",
    tag, (unsigned long long)p_.block_bytes, p_.sets, p_.ways,
    (unsigned long long)(hits_+misses_),(unsigned long long)hits_,(unsigned long long)misses_,
    hit_rate()*100.0,
    (unsigned long long)refill_cycles_,(unsigned long long)wb_cycles_,
    (unsigned long long)mmio_cycles_,(unsigned long long)direct_cycles_,
    (unsigned long long)(refill_cycles_+wb_cycles_+mmio_cycles_+direct_cycles_));
  fprintf(f, "[%s] miss_r: sram=%llu psram=%llu flash=%llu sdram=%llu mmio=%llu | "
             "miss_w: psram=%llu flash=%llu sdram=%llu\n",
    tag,
    (unsigned long long)miss_r_[R_SRAM],(unsigned long long)miss_r_[R_PSRAM],
    (unsigned long long)miss_r_[R_FLASH],(unsigned long long)miss_r_[R_SDRAM],
    (unsigned long long)miss_r_[R_MMIO],
    (unsigned long long)miss_w_[R_PSRAM],(unsigned long long)miss_w_[R_FLASH],
    (unsigned long long)miss_w_[R_SDRAM]);
}

} // namespace ysyx
