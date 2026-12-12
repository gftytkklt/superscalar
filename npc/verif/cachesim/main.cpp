// ============================================================================
// cachesim main —— 读 trace、按 8KB/整颗SRAM 约束扫配置、算命中率与 TMT、推荐最优。
//
// 用法:
//   cachesim <trace>                        # 扫全部合法配置，打印排序 + 推荐
//   cachesim <trace> --i sram=4:blk=32:ways=2 --d sram=4:blk=32:ways=2   # 指定配置
// trace 格式（每行一种）:
//   F <hex_addr>   指令取指(PC)   -> icache
//   R <hex_addr>   数据读        -> dcache
//   W <hex_addr>   数据写        -> dcache
// 约束: 单点与扫描均以 --total 限定总 SRAM 数（默认 8），行长只取二次幂。
// 成本模型见 cachesim.cpp，--cal 采用历史校准值。
// ============================================================================
#include "cachesim.h"
#include <algorithm>
#include <charconv>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string_view>

using namespace ysyx;

template<typename T>
static T number(std::string_view s, int base=10) {
  T n;
  const char* end = s.data() + s.size();
  auto parsed = std::from_chars(s.data(), end, n, base);
  if (parsed.ec != std::errc{} || parsed.ptr != end)
    throw std::invalid_argument("bad number: " + std::string(s));
  return n;
}

static void load_trace(const char* path, std::vector<Access>& ti, std::vector<Access>& td) {
  std::ifstream f(path);
  if (!f) throw std::runtime_error("cannot open " + std::string(path));
  std::string line;
  size_t index = 0;
  while (std::getline(f, line)) {
    ++index;
    std::istringstream fields(line);
    std::string op, value, extra;
    try {
      if (!(fields >> op >> value) || (fields >> extra) ||
          (op != "F" && op != "R" && op != "W"))
        throw std::invalid_argument("expected F/R/W and a hexadecimal address");
      std::string_view hex(value);
      if (hex.substr(0,2) == "0x" || hex.substr(0,2) == "0X") hex.remove_prefix(2);
      uint32_t addr = number<uint32_t>(hex, 16);
      if (op == "F") ti.emplace_back(OP_IFETCH, addr);
      else td.emplace_back(op == "R" ? OP_READ : OP_WRITE, addr);
    } catch (const std::invalid_argument& e) {
      throw std::runtime_error(std::string(path) + ":" + std::to_string(index) + ": " + e.what());
    }
  }
  if (f.bad() || !index) throw std::runtime_error("unreadable or empty trace");
}

static int parse_cfg(std::string_view cfg, bool ic, CacheParams* out) {
  uint32_t sram=0, blk=32, ways=2;
  bool has_sram=false, has_blk=false, has_ways=false;
  for (;;) {
    auto split=cfg.find(':');
    auto field=cfg.substr(0,split);
    if (!has_sram && field.substr(0,5)=="sram=") {
      sram=number<uint32_t>(field.substr(5)); has_sram=true;
    } else if (!has_blk && field.substr(0,4)=="blk=") {
      blk=number<uint32_t>(field.substr(4)); has_blk=true;
    } else if (!has_ways && field.substr(0,5)=="ways=") {
      ways=number<uint32_t>(field.substr(5)); has_ways=true;
    } else throw std::invalid_argument("bad or duplicate config field: " + std::string(field));
    if (split==cfg.npos) break;
    cfg.remove_prefix(split+1);
  }
  std::string err;
  if (!sram || sram > (1u<<22)) throw std::invalid_argument("invalid SRAM count");
  if (!make_cache_from_srams(sram, ic, blk, ways, out, &err)) throw std::invalid_argument(err);
  return sram;
}

struct Result { int ni,nd; CacheParams pi,pd; uint64_t tot; double rate_i,rate_d; };
static bool bytot(const Result&a,const Result&b){ return a.tot<b.tot; }

static int run(int argc,char**argv){
  if (argc<2) throw std::invalid_argument("usage: cachesim <trace> [--cal] [--total N] [--tsv | --i cfg --d cfg]");
  const char *ci_s=nullptr, *cd_s=nullptr;
  bool cal=false, tsv=false, total_set=false;
  int total=8;
  for (int k=2; k<argc; ++k) {
    std::string_view opt=argv[k];
    if (opt=="--i" && !ci_s && k+1<argc) ci_s=argv[++k];
    else if (opt=="--d" && !cd_s && k+1<argc) cd_s=argv[++k];
    else if (opt=="--cal" && !cal) cal=true;
    else if (opt=="--tsv" && !tsv) tsv=true;
    else if (opt=="--total" && !total_set && k+1<argc) {
      total=number<int>(argv[++k]); total_set=true;
      if (total<2 || total>(1<<22)) throw std::invalid_argument("invalid total for 32-bit address space");
    } else throw std::invalid_argument("unknown, duplicate or incomplete option: " + std::string(opt));
  }
  if (bool(ci_s) != bool(cd_s) || (ci_s && tsv))
    throw std::invalid_argument("--i and --d must be paired, --tsv is for sweeps");
  std::vector<Access> t_i, t_d;
  load_trace(argv[1], t_i, t_d);

  // 校准成本集（RTL 实测，r=3.5）：icache flash 4285 / sdram 1346；dcache psram 读 1676、
  // flash 读 4529、sdram 读 1370；写回已含在写缺失均值；MMIO sram 18 / 其它 7。
  auto apply_cal = [](CacheParams& p, bool ic) {
    RegionCost c;
    if (ic) { c.base[R_FLASH]=4285; c.base[R_PSRAM]=1676; c.base[R_SDRAM]=1346; c.hit=1; }
    else    { c.base[R_PSRAM]=1676; c.base[R_FLASH]=4529; c.base[R_SDRAM]=1370;
              c.base_w[R_PSRAM]=2244; c.base_w[R_SDRAM]=1422;   // 写缺失均含脏回写
              c.wb[R_PSRAM]=0; c.wb[R_SDRAM]=0; c.wb[R_FLASH]=0; c.hit=2; }
    c.mmio[R_SRAM]=18; c.mmio[R_MMIO]=7;
    p.cost=c;
  };
  if (ci_s && cd_s) {
    CacheParams pi, pd; pi.cost=RegionCost(); pd.cost=RegionCost();
    int ni=parse_cfg(ci_s,true,&pi), nd=parse_cfg(cd_s,false,&pd);
    if (ni + nd != total) throw std::invalid_argument("I + D SRAM count must match --total (default 8)");
    if (cal) { apply_cal(pi,true); apply_cal(pd,false); }
    Cache ci(pi), cd(pd);
    replay(ci,t_i); replay(cd,t_d);
    ci.print(stdout,"I"); cd.print(stdout,"D");
    printf("single-config: I_hit=%.3f%% D_hit=%.3f%%  TMT(refill+wb+mmio)=%llu\n",
      ci.hit_rate()*100.0, cd.hit_rate()*100.0,
      (unsigned long long)(ci.stall_cycles()+cd.stall_cycles()));
    return 0;
  }

  // 枚举合法配置
  std::vector<Result> results;
  for (int ni=1; ni<=total-1; ++ni) {
    int nd = total-ni;
    // icache block/ways 组合: ways*block==16*ni, block 为 >=16 的二次幂且 ni*16%block==0
    for (uint64_t blk=16; blk<=16ull*ni; blk*=2) if ((16ull*ni)%blk==0) {
      uint32_t ways = (uint32_t)(16ull*ni/blk);
      CacheParams pi; std::string e; pi.cost=RegionCost();
      if (cal) apply_cal(pi,true);
      if (!make_cache_from_srams(ni,true,blk,ways,&pi,&e)) continue;
      for (uint64_t bd=16; bd<=16ull*nd; bd*=2) if ((16ull*nd)%bd==0) {
        uint32_t wd=(uint32_t)(16ull*nd/bd);
        CacheParams pd; pd.cost=RegionCost();
        if (cal) apply_cal(pd,false);
        if (!make_cache_from_srams(nd,false,bd,wd,&pd,&e)) continue;
        Cache ci(pi), cd(pd);
        replay(ci,t_i); replay(cd,t_d);
        Result r; r.ni=ni; r.nd=nd; r.pi=pi; r.pd=pd;
        r.tot = ci.stall_cycles() + cd.stall_cycles();   // 仅额外停顿(refill+wb+mmio)
        r.rate_i=ci.hit_rate(); r.rate_d=cd.hit_rate();
        results.push_back(r);
      }
    }
  }
  if (results.empty()){ fprintf(stderr,"no valid config\n"); return 1; }
  std::stable_sort(results.begin(),results.end(),bytot);

  if (tsv) {
    // 机器可读：total ni nd iblk iways dblk dways I_hit D_hit TMT
    for (auto&r:results)
      printf("TSV\t%d\t%d\t%d\t%llu\t%u\t%llu\t%u\t%.4f\t%.4f\t%llu\n",
        total,r.ni,r.nd,(unsigned long long)r.pi.block_bytes,r.pi.ways,
        (unsigned long long)r.pd.block_bytes,r.pd.ways,
        r.rate_i*100.0,r.rate_d*100.0,(unsigned long long)r.tot);
    return 0;
  }
  // Cross-capacity comparisons always use the same I4/D4 32B/2-way baseline.
  uint64_t base_tot=0;
  if (total==8) {
    for (const auto& r:results)
      if (r.ni==4 && r.pi.block_bytes==32 && r.pd.block_bytes==32) base_tot=r.tot;
  } else {
    CacheParams pi, pd(32,64,2,false);
    if (cal) { apply_cal(pi,true); apply_cal(pd,false); }
    Cache ci(pi), cd(pd);
    replay(ci,t_i); replay(cd,t_d);
    base_tot=ci.stall_cycles()+cd.stall_cycles();
  }
  const double p_mem = cal ? 0.75 : 0.5947;
  printf("=== cachesim sweep (trace=%zu: I=%zu D=%zu, total=%d SRAM) baseline I=4SRAM/32B/2W D=4SRAM/32B/2W  TMT=%llu p_mem=%.4f ===\n",
         t_i.size()+t_d.size(),t_i.size(),t_d.size(),total,(unsigned long long)base_tot,p_mem);
  printf("%-16s %-18s %-18s %8s %8s %8s %10s\n","cfg I/D","icache(blk/w)","dcache(blk/w)","I_hit","D_hit","TMT","vs_base");
  for (auto&r:results) {
    double s = base_tot? (double)base_tot/(double)r.tot : 1.0;
    double amd = 1.0/( (1-p_mem) + p_mem/s );
    printf("I%dSR/D%dSR %-18s %-18s %7.2f%% %7.2f%% %8llu  %7.3fx(Amdahl~%.2fx)\n",
      r.ni,r.nd, (std::to_string(r.pi.block_bytes)+"B/"+(std::to_string(r.pi.ways))+"w").c_str(),
      (std::to_string(r.pd.block_bytes)+"B/"+(std::to_string(r.pd.ways))+"w").c_str(),
      r.rate_i*100.0, r.rate_d*100.0, (unsigned long long)r.tot, s, amd);
  }
  printf("\n=== 推荐（TMT 最小）===\n");
  Result& best=results[0];
  double s = base_tot?(double)base_tot/(double)best.tot:1.0;
  double amd = 1.0/((1-p_mem)+p_mem/s);
  printf("icache %d SRAM, %lluB, %u way; dcache %d SRAM, %lluB, %u way\n",
    best.ni,(unsigned long long)best.pi.block_bytes,best.pi.ways,
    best.nd,(unsigned long long)best.pd.block_bytes,best.pd.ways);
  printf("icache hit=%.2f%%  dcache hit=%.2f%%  TMT=%llu (baseline %llu)  stall_ratio=%.3fx  Amdahl≈%.2fx\n",
    best.rate_i*100.0,best.rate_d*100.0,(unsigned long long)best.tot,(unsigned long long)base_tot,s,amd);
  return 0;
}

int main(int argc, char** argv) {
  try {
    return run(argc, argv);
  } catch (const std::exception& e) {
    fprintf(stderr, "cachesim: %s\n", e.what());
    return 1;
  }
}
