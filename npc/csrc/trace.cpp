// ============================================================================
// trace.cpp —— cachesim trace / 性能计数器快照 导出的 DPI-C 落点（由 perf_counters.sv 调用）。
// 仅当环境变量设置了目标文件路径时才落盘，否则 no-op（不影响其它仿真）：
//   CACHESIM_TRACE  : 逐行 F <pc> / R <addr> / W <addr>（cachesim 回放用）
//   RETIRE_TRACE    : 逐个有效 WB 事件，含陷入，连续同 PC 保留（F <pc>）
//   PERF_CTR_TRACE  : 每 10 万周期一行性能计数器 CSV（讲义"性能计数器的trace"，绘图用）
// ============================================================================
#include <cstdio>
#include <cstdlib>

#include <cstring>
#include <sys/stat.h>

static FILE *tb, *ct, *ret;
static const char *names[] = {"CACHESIM_TRACE", "PERF_CTR_TRACE", "RETIRE_TRACE"};
static FILE **streams[] = {&tb, &ct, &ret};

static void trace_error(const char *key) {
  fprintf(stderr, "[SIM] trace I/O error %s: %s\n", key, getenv(key));
  exit(2);
}

static bool same_file(const char *a, const char *b) {
  struct stat x, y;
  return a && b && (!strcmp(a,b) || (stat(a,&x)==0 && stat(b,&y)==0 &&
                                     x.st_dev==y.st_dev && x.st_ino==y.st_ino));
}

// Validate output paths before the first sample, including runs shorter than one CSV window.
void init_perf_traces(const char *image, const char *ref) {
  for (int i=0; i<3; ++i) {
    const char *p = getenv(names[i]);
    if (!p || !*p) continue;
    if (same_file(p,image) || same_file(p,ref)) trace_error(names[i]);
    for (int j=0; j<i; ++j)
      if (same_file(p,getenv(names[j]))) trace_error(names[i]);
    FILE *fp = fopen(p, "w");
    if (!fp) trace_error(names[i]);
    setvbuf(fp, nullptr, _IOLBF, 0);
    *streams[i] = fp;
  }
  if (ct && fprintf(ct, "cycle,retire,deliver,decode,exu,ifu_miss,lsu,bubble,mem,csr,branch,compute,other,lsu_lat,st_lat\n") < 0)
    trace_error(names[1]);
}

void close_perf_traces() {
  for (int i=0; i<3; ++i) {
    if (*streams[i] && fclose(*streams[i]) != 0) trace_error(names[i]);
    *streams[i] = nullptr;
  }
}

static void access_trace(char kind, unsigned addr) {
  if (tb && fprintf(tb, "%c %08x\n", kind, addr) < 0) trace_error(names[0]);
}

extern "C" void csim_ifetch(int pc)  { access_trace('F', pc); }
extern "C" void csim_dread(int addr) { access_trace('R', addr); }
extern "C" void csim_dwrite(int addr){ access_trace('W', addr); }

void retire_trace(unsigned pc) {
  if (ret && fprintf(ret, "F %08x\n", pc) < 0) trace_error(names[2]);
}

extern "C" void ctr_snap(unsigned long long cyc, unsigned long long retire,
                         unsigned long long deliver, unsigned long long decode,
                         unsigned long long exu, unsigned long long ifu_miss,
                         unsigned long long lsu, unsigned long long bubble,
                         unsigned long long mem, unsigned long long csr,
                         unsigned long long branch, unsigned long long compute,
                         unsigned long long other, unsigned long long lsu_lat,
                         unsigned long long st_lat) {
  if (ct && fprintf(ct, "%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu\n",
            cyc, retire, deliver, decode, exu, ifu_miss, lsu, bubble,
            mem, csr, branch, compute, other, lsu_lat, st_lat) < 0)
    trace_error(names[1]);
}
