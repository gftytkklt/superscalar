# cachesim —— 参数化 cache 模拟器（B3 阶段3）

> 用途：用 trace 判定 icache/dcache 命中率，在 **8KB = 8×(128bit×64) SRAM、整颗 SRAM 为单位** 的
> 约束下做设计空间探索，按访存区间 + 缺失/脏回写/MMIO 行为参数化计算 TMT，推荐最优配置。
> 历史分析见 `../records/knowledge/B3_CACHESIM_ANALYSIS.md`。[2026-12-12 性能复核](../records/process/system_review_20261212/performance/README.md)列出当前模型限制。**仅将 I、D 行长都为二次幂的结果作为候选**。默认 8 颗下 37 组中有 16 组不满足这个条件。模型排名不能替代 RTL、时序和端到端性能验收。

## 组成
| 文件 | 作用 |
|---|---|
| `cachesim.h` | `Cache` 类、`CacheParams`、`RegionCost`、`make_cache_from_srams()`（约束判定） |
| `cachesim.cpp` | `Cache` 实现（元数据：tag/valid/dirty；命中/缺失/替换/3C 近似；成本累计）；`RegionCost` 初值 |
| `main.cpp` | 读 trace、按约束枚举配置、回放、算 TMT/hit、排序 + 推荐 |

## 编译
```bash
cd npc/verif/cachesim
g++ -O2 -std=c++17 -o cachesim main.cpp cachesim.cpp
# 产物 ./cachesim（主机 C++ 程序）
```

## 输入 trace（由 npc 仿真导出）
导出：`perf_counters.sv` 里 `csim_*` DPI + `csrc/trace.cpp`，仅当设置环境变量才落盘：
```bash
# 从工作区根目录执行，选择与旧校准集相符的延迟和布局，确认输出属于本次成功运行
cd am-kernels/benchmarks/microbench
CACHESIM_TRACE=/tmp/mb.trace make ARCH=riscv64-npc BOOT_MODE=xip HEAP_SIZE=0x400000 WITH_TRACE=n PERF=1 PERF_R426=0 PERF_R45=0 run mainargs=test
# /tmp/mb.trace 每行: F <取指PC> / R <读地址> / W <写地址>（十六进制、无 0x 前缀）
```

## 运行
```bash
# 在 npc/verif/cachesim 目录执行
./cachesim /tmp/mb.trace                        # 扫描模型枚举点，含需排除的行长
./cachesim /tmp/mb.trace --cal                  # 用 2026-09-21 校准成本集扫描
./cachesim /tmp/mb.trace --i sram=4:blk=32:ways=2 --d sram=4:blk=32:ways=2   # 单配置
./cachesim /tmp/mb.trace --i sram=4:blk=32:ways=2 --d sram=4:blk=32:ways=2 --cal
./cachesim /tmp/mb.trace --cal --tsv | awk '$1=="TSV" && $5 ~ /^(16|32|64|128)$/ && $7 ~ /^(16|32|64|128)$/'  # 仅适用于此处默认 8 颗
```
- `--i <cfg> --d <cfg>` 必须成对使用，只给一个会进入扫描模式。单点打印统计（access/hit/miss/refill/wb/mmio + 按区读/写缺失）。
- `--total T`：SRAM 总颗数（1KB/颗，默认 8）→ 扫描 `ni+nd=T` 的候选几何。总量非 8 时，文本输出的 baseline 回退到本轮最快点，但标题仍标 I4/D4。跨容量请用 TSV 和独立 8 颗固定基线。
- `--tsv`：机器可读输出（`TSV total ni nd iblk iways dblk dways I_hit D_hit TMT`），
  配合 `dse_area.py` 生成面积模型 + Pareto 前沿（E3，见 `../records/process/B3_STAGE8_PE_DSE.md`）。
- `--cal`：校准成本集（RTL 实测 r=3.5）：icache flash 4285/sdram 1346；dcache psram 读 1676
  /写 2244、flash 读 4529、sdram 读 1370/写 1422；MMIO sram 18/其它 7；hit 1/2。
  [旧单点对账](../records/process/B3_STAGE8_PE_CACHESIM_DIFF.md)中，D 侧缺失数与缺失 TMT 一致，I 侧缺失 815 对 816，D 侧 MMIO 时间比 RTL 采样高 11.6%。
- 替换策略与当前两路 RTL 的填空路、满组换 way0 规则一致。超过两路采用全局轮转指针，属于探索假设。
- `F` 是取指握手，含被冲刷的取指。`R/W` 按 LSU 请求电平采样，遇反压需排查重复。无独立退休流、写掩码、失效或跨核一致性事件。
- trace = 每条访问一行；`F` 喂 icache，`R`/`W` 喂 dcache（自动分离）。
- 输出：每配置的 `I_hit`/`D_hit`/`extra-stall TMT`/`vs_base`/`Amdahl(≈)`。

## 配置/成本模型（参数化修改接口）
- **几何**：`make_cache_from_srams(nsram, is_icache, block, ways, &p, &err)` 校验
  `ways*block==16*nsram && sets==64 && block 为 16 倍数`（整颗 SRAM 约束）。`main.cpp` 据此枚举 `(Ni,Nd), Ni+Nd=8`。
- **成本**：`cachesim.cpp` 的 `RegionCost()` 初值（按区域 `base/base_w/wb/mmio`，未校准）；
  用 `--cal` 切到 2026-09-21 校准集。`base`=读 refill、`base_w`=写 refill（RTL 写缺失均值已含
  脏回写，故 wb=0）、`wb`=脏块写回（仅当未含在 base_w 时使用）；块大小按 `block/32` 比例缩放。
  - 区域判定：PSRAM `[0x80000000,0x80400000)`、flash `[0x30000000,0x40000000)`、SDRAM `[0xa0000000,0xa8000000)`、
    SRAM `[0x0f000000,0x0f002000)`（非缓存→MMIO）、其它（如 UART `0x10000000`）=MMIO。
- **报告口径**：`extra-stall TMT = refill + 脏回写 + MMIO`（不含命中延迟）。它是模型服务时间之和，允许与执行重叠。未校准模型按新地址而非被驱逐地址计算写回费，跨区域替换需单独核实。

## 校验
- `make_cache_from_srams` 校验整颗关系、正路数和行长为 16 的倍数。48 B 等行长仍被接受，但地址按 32 B 移位，成本按 48 B 缩放。程序帮助中的 `--set` 没有解析分支，未知选项会静默忽略。
- 建议先跑小 synthetic trace 验证命中率合理，再上真实 trace（注意另存大 trace 会很慢）。
