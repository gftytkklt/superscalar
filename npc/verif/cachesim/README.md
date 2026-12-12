# cachesim —— 参数化 cache 模拟器（B3 阶段3）

> 用途：用 trace 判定 icache/dcache 命中率，在 **8KB = 8×(128bit×64) SRAM、整颗 SRAM 为单位** 的
> 约束下做设计空间探索，按访存区间 + 缺失/脏回写/MMIO 行为参数化计算 TMT，推荐最优配置。
> [性能审阅](../records/process/system_review_20261212/performance/README.md)发现旧版本默认 37 组里有 16 组行长与寻址不符。[修复验收](../records/process/system_repairs_20261212/software/README.md)后默认枚举 **21 组**。模型排名仍需 RTL、时序和端到端性能验证。

## 组成
| 文件 | 作用 |
|---|---|
| `cachesim.h` | `Cache` 类、`CacheParams`、`RegionCost`、`make_cache_from_srams()`（约束判定） |
| `cachesim.cpp` | `Cache` 实现（元数据：tag/valid/dirty；命中/缺失/替换/3C 近似；成本累计）；`RegionCost` 初值 |
| `main.cpp` | 读 trace、按约束枚举配置、回放、算 TMT/hit、排序 + 推荐 |
| `dse_area.py` | 检查 TSV 几何、容量、数值与基线，估算面积和 Pareto 前沿 |
| `test_cachesim.py` | 隔离编译，检查回写、扫描、基线、面积和拒绝用例 |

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
./cachesim /tmp/mb.trace                        # 扫描 8 颗 SRAM 下的候选
./cachesim /tmp/mb.trace --cal                  # 用 2026-09-21 校准成本集扫描
./cachesim /tmp/mb.trace --i sram=4:blk=32:ways=2 --d sram=4:blk=32:ways=2   # 单配置
./cachesim /tmp/mb.trace --i sram=4:blk=32:ways=2 --d sram=4:blk=32:ways=2 --cal
./cachesim /tmp/mb.trace --cal --tsv > /tmp/mb8.tsv
./cachesim /tmp/mb.trace --cal --tsv --total 12 > /tmp/mb12.tsv
python3 dse_area.py /tmp/mb8.tsv /tmp/mb12.tsv
```

- `--i <cfg> --d <cfg>` 必须成对使用。需填 `sram`，省略 `blk` 或 `ways` 时分别默认 32、2。单点打印 access/hit/miss/refill/wb/mmio 和按区读写缺失。单点不接收 `--tsv`。
- `--total T` 指定单点或扫描的总 SRAM 颗数，默认为 8，要求 `ni+nd=T`。文本基线固定为 I4/D4、两侧均 32 B、2 路，跨容量时对同一条 trace 单独回放基线。

- `--tsv`：机器可读输出（`TSV total ni nd iblk iways dblk dways I_hit D_hit TMT`），
  配合 `dse_area.py` 生成面积模型 + Pareto 前沿。一次分析只传入同一负载、同一成本模型的结果，必须包含 8 颗基线，拒绝重复配置。TSV 无负载和成本集标识。校准集采用 E3 的 Amdahl 假设 p=0.75，未校准的历史模型取 p=0.5947，对应面积脚本需加 `--p-mem 0.5947`。
- `--cal`：校准成本集（RTL 实测 r=3.5）：icache flash 4285/sdram 1346；dcache psram 读 1676
  /写 2244、flash 读 4529、sdram 读 1370/写 1422；MMIO sram 18/其它 7；hit 1/2。
  [旧单点对账](../records/process/B3_STAGE8_PE_CACHESIM_DIFF.md)中，D 侧缺失数与缺失 TMT 一致，I 侧缺失 815 对 816，D 侧 MMIO 时间比 RTL 采样高 11.6%。
- 替换策略与当前两路 RTL 的填空路、满组换 way0 规则一致。超过两路采用全局轮转指针，属于探索假设。
- `F` 是取指握手，含被冲刷的取指。`R/W` 按 D 侧请求握手采样。旧探针按电平采样的 trace 应重新核对。无独立退休流、写掩码、失效或跨核一致性事件。
- trace = 每条访问一行；`F` 喂 icache，`R`/`W` 喂 dcache（自动分离）。
- 输出：每配置的 `I_hit`/`D_hit`/`extra-stall TMT`/`vs_base`/`Amdahl(≈)`。

## 配置/成本模型（参数化修改接口）
- **几何**：`make_cache_from_srams(nsram, is_icache, block, ways, &p, &err)` 校验
  `ways*block==16*nsram && sets==64 && block 为不小于 16 的二次幂`（整颗 SRAM 约束）。`main.cpp` 据此枚举 `(Ni,Nd), Ni+Nd=T`。
- **成本**：`cachesim.cpp` 的 `RegionCost()` 初值（按区域 `base/base_w/wb/mmio`，未校准）；
  用 `--cal` 切到 2026-09-21 校准集。`base`=读 refill、`base_w`=写 refill（RTL 写缺失均值已含
  脏回写，故 wb=0）、`wb`=脏块写回（仅当未含在 base_w 时使用）；块大小按 `block/32` 比例缩放。
  - 区域判定：PSRAM `[0x80000000,0x80400000)`、flash `[0x30000000,0x40000000)`、SDRAM `[0xa0000000,0xa8000000)`、
    SRAM `[0x0f000000,0x0f002000)`（非缓存→MMIO）、其它（如 UART `0x10000000`）=MMIO。
- **报告口径**：`extra-stall TMT = refill + 脏回写 + MMIO`（不含命中延迟）。它是模型服务时间之和，允许与执行重叠。未校准模型按被驱逐脏行的地址计算写回费。`replay` 返回逐笔服务时间总和，含命中延迟。

## 校验

在本目录执行 `python3 test_cachesim.py`。脚本在临时目录中编译并检查 7 种总容量。空 trace、非法操作、超出 32 位的地址、多余字段、无效配置、未知选项（含旧帮助误列的 `--set`）均应非零退出。正确性与成本口径验证通过后再分析真实 trace。
