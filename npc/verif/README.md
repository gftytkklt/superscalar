# npc/verif —— 自研处理器验证环境与文档区

[处理器架构](../README.md) · [仿真操作](../../agent/skills/simulation/README.md) · [阶段与审阅记录](records/process/project-history/README.md)

> 本目录包含：**验证/性能/形式化/综合资产**（代码，§1）与**文档区**（`docs/` 活跃 + `records/` 归档，§5）。
> 入口链：根 `README.md` → `npc/README.md` → 本文件 → [`docs/PROJECT_OVERVIEW.md`](./docs/PROJECT_OVERVIEW.md)。

> **想用某个工具/流程时先查 §3「调试技术目录」**：每项给出用途、精确用法、产物与详见文档；
> 常用输出行见 §4，使用约定（gitignore/生成物/超时）见 §6。

## 1. 目录结构与文件功能

| 条目 | 功能 |
|---|---|
| `Makefile` | 裸核微验证构建入口。主要目标：`make [all]`（跑全部 `tests/*.S`）、`make run T=xxx`、`make fst T=xxx`（FST 波形）、`make ptest/pfst T=xxx`（**主存模式** `NPC_PMEM_BOOT`，复位 `0x7ffffffc`→首取 `0x80000000`，验证可缓存区 I/D cache）、`make pboot`（PSRAM memtest 探针，`PB_N=<字节数>`）、`make assert`/`assert-cache`、`make axiburst`（AXI burst 专用 tb）、`make formal`（SymbiYosys）、`make bins`、`make clean`。依赖包含链接脚本、清单与主要构建参数。使用独立 BUILD 保存结果 |
| `tb_main.cpp` | Verilator testbench：AXI4 从端内存模型 + 时钟/复位 harness；检查结束、超时、`gotError` 及逐例写入签名。SoC 的 `a0` 终态判定不适用于这个模型；`VTB_MAXT` 周期看门狗（默认 400000，出波形时 30000） |
| `tb_axiburst.cpp` | AXI burst 行为专用 testbench（配合 `formal/axiburst.sby` 与 `make axiburst`） |
| `tests/` | **汇编微测试 15 例**（`make all`）：`bug2_csr`（CSR 冒险）、`bug3_div`（有符号除零）、`bug4_fencei`、`cache_data`、`cache_region`、`fencei_cache`、`fencei_pipeline`（SMC+fence.i 反例）、`lduse_fwd`（load→use 前递）、`partial_store`（同一行部分写保留，冲突驱逐及重填复验）、`pmem_stress`（8 KiB 写读）、`psram_burst`（两段 32 B）、`residual_mret`、`mret_status`（MPP/MIE 状态栈）、`inst_misaligned`（目标对齐/mtval/共享trap）、`shift_fwd`（移位结果下一条消费） |
| `assert/` | 仿真期断言 **12 文件、15 个模块、18 处 bind、62 处 `$error`**（源码计数，`make assert` 关旁路检查的 3 处）。历史 4 件：`cache_bypass_check`（可 `CACHE_CHECK_OFF`）/`csr_hazard_check`/`div_zero_check`/`axi_protocol_check`；**RTL 标准模型化8 件（含 mtval 提交检查）**：`dcache_write_check`（回填末拍、写地址与 B 应答）、`pc_fetch_check`（取指槽契约）、`mdu_pair_check`（mul/div 对拍）、`hazard_forward_check`（match 五要素/前递优先级）、`ex_mem_check`（响应门复合语义）、`slave_crossbar_check`（owner 纪律）、`csr_intr_check`（CSR 互斥/中断及mtval提交）、`axi_crossbar_check`（仲裁纪律） |
| `formal/` | 形式化 **4 件**：`div.sby`（depth 100, boolector）、`axiburst.sby`（35, z3）、`icache.sby`（20, boolector）、`pipeline.sby`（12, boolector；历史深探 `depth 20`）；`trim_rtl.py` 裁剪 RTL 并注入 53 个 `PROBE_*` 探针；`props_dcache.sv` 为无 sby 的历史残留 |
| `perf/` | 性能探针 10 个（`perf_counters.sv` + `dcache_stats/icache_stats/apbdly_check/axidly_check/axiwatch/sdramprobe/sdramcore_probe/pmem_probe/dcache_axi_probe.sv`，经 `npc/Makefile` 的 `VSRC` 注入全系统 SoC 仿真）与分析脚本 7 个及共用 trace_reader.py（`amat_report.py`/`ctr_trace_plot.py`/`trace_locality.py`/`trace_compress.py`/`branchsim.py`/`b4_quant_eval.py`/`store_path_analysis.py`）。**不接入本 Makefile**（裸核仿真不出 `PERF`） |
| `cachesim/` | 参数化 cache 模拟器（C++，读 `CACHESIM_TRACE` 导出的 trace 扫配置）；用法见其 `README.md` |
| `sdram/` | SDRAM AXI 控制器定向回归 TB：`./run.sh` → `[TB] ALL PASS`（控制器 A–I、双 rank 哨兵与 64→32 桥检查）；详见其 `README.md` |
| `sta/` | 综合/STA 与部件频率探针：`gen_synth_rtl.py`（去 DPI/blackbox SRAM）、`patch_apbdelayer.py`、`probe/probe_run.sh`；结果 `result*/` |
| `boot/` | 裸机探针启动代码：`boot.S`（FSBL 搬运）、`psram_memtest.S`（PSRAM 存储测试，配 `make pboot`） |
| `linux/dtb/` | Linux DTB 按目标编译入口：M1-P2 `TARGET=nemu` 从 NEMU `.config` 生成 native 128 MiB PMEM DTS/DTB；P8已补UART/MTIMER并实测交互shell，见其 `README.md` |
| `linux/initramfs/` | M1-P3 initramfs 首版：复用 M0 静态 BusyBox 与 kernel `gen_init_cpio` 生成 NEMU `newc`/gzip 归档；见其 `README.md` |
| `linux/boot/` | M1-P8 native OpenSBI/Linux独立构建、串口FIFO两轮shell验收、日志/配置/哈希；见其README |
| `riscv_tests_{build,run}.sh`、`riscv_tests_run.py`、`riscv_tests_patch_env.py`、`riscv_tests_skip.txt` | riscv-tests 双目标套件资产（见 §3-⑤）；`riscv_tests_link_npc.ld` 由 build 脚本**当场生成**（不入库） |
| `build/` | 构建产物（Verilator 模型/镜像/波形/日志），不入库 |

## 2. 快速命令

[从 `npc/verif` 运行的命令](../../agent/skills/simulation/README.md#quick) · [从工作区根目录运行的命令与 Git 副作用](../../agent/skills/simulation/README.md#soc)

## 3. 调试技术目录（用途 / 用法 / 产物 / 详见）

1. **裸核微验证（flash 模式）** —— 不编译 SoC/NEMU，最快定位核内功能缺陷。
   用法：`make run T=<name>`（单例）/ `make`（15 例）/ `VTB_MAXT=<cyc>` 改超时。
   产物：`RESULT: PASS/FAIL` + SRAM dump + AXI 事务日志；模型 `build/obj_dir/Vnpc`。
   详见：`docs/VERIF_TESTS.md` §1。

2. **主存模式（pmem boot）** —— 复位 `0x7ffffffc`→首取 `0x80000000`，验证可缓存区（PSRAM）I/D cache 路径。
   用法：`make ptest T=<name>` / `make pfst T=<name>`（波形）。
   产物：同 ① + `build/<T>.fst`。详见：`docs/VERIF_TESTS.md` §1。

3. **仿真期断言回归** —— 12 个源文件（62 处 `$error`）在仿真中主动报错：历史 4 件（cache 旁路 / CSR 冒险 / 除零 / AXI 协议）+ RTL 标准模型化 8 件（写响应/取指槽/MDU 对拍/前递/EX_MEM/owner/CSR 中断/仲裁纪律，见 `records/knowledge/CPU_STD_MODELS.md`）。
   用法：`make assert`（关 cache 旁路检查，聚焦 bug2/3）/ `make assert-cache`（全开）。
   产物：逐例 PASS/FAIL + `build/assert_*.log`（`%Error`）。详见：`docs/VERIF_TESTS.md` §3、`assert/*.sv`。

4. **形式化（SymbiYosys BMC）** —— 除零、AXI burst、icache 透明性、五级流水受限对照的有界检查。每次运行 BMC 和 cover，取指 ready 和首笔比较已修正。
   用法：`make formal`（四件；`pipeline` depth 12 ≈2s）；深探：
   `sed 's/^depth 12/depth 20/' formal/pipeline.sby > /tmp/p20.sby && cd formal && timeout 3600 sby -f /tmp/p20.sby`
   （depth 20 约 6–8 分钟；depth 24 限时 1h 未判定）。
   产物：`build/formal.<唯一目录>/`（status/logfile/model/trace）。详见：`docs/VERIF_TESTS.md` §4、`records/knowledge/FORMAL_VERIFICATION_NPC.md`。

5. **riscv-tests 双目标套件** —— 官方 rv64ui+rv64um 67 例 ISA 回归（NPC 自校验；NEMU 对照）。
   用法：`TARGET=npc DIFF=0 ./riscv_tests_run.sh` 每次在新目录重建载荷。另选 TARGET=nemu 或 NPC DIFF=1
   （env：`MAXCYC=1000000`、`WALL=120`、`SKIP_FILE`、`OUT`）；单例从根目录用 `npc/build/ysyxSoCFull <bin> <REF.so>`（先核对编译配置）。
   产物：五类结果表（PASS/FAIL/SKIP/TIMEOUT/UNDET） `build/rvtests_logs/<目标>-<唯一目录>/RISCV_TESTS_RESULT_<目标>.md`；判据 `ebreak`+a0 → `HIT GOOD/BAD TRAP`；
   [三组复测](records/process/system_repairs_20261212/runner/README.md)各 **66 PASS / 0 FAIL / 1 SKIP（ma_data，数据错位异常未实现）**。旧表 [cycles 误记为命中数](records/process/system_review_20261212/verification/README.md#rvcycles)，不得用于性能比较。详见：`docs/RISCV_TESTS_PLAN.md`。

6. **波形调试（VCD/FST）** —— 定位时序/握手/重定向问题的首选证据（本项目多起缺陷靠窄窗口波形闭合）。
   用法：SoC：在 `npc/` 执行 `make sim IMG=<bin> WITH_TRACE=1 WAVE=1 WAVE_ON=1 WAVE_FILE=<path> WAVE_START=<t0> WAVE_END=<t1> WAVE_DIV=<N> SIM_END=<t>`；
   裸核：`make fst T=<name>`；`vcd2fst in.vcd out.fst` 转 FST 供 GTKWave/Surfer 或 wave-mcp 会话查询。
   产物：`npc/build/soc.vcd`（未 `WAVE_ON=1` 时自动删除）、`verif/build/<T>.fst`、wave-mcp 会话目录（含 `session.json`+`.fst`）。
   详见：`docs/DEBUG_WORKFLOW.md` §2.5/§6。

7. **性能计数器与统计输出** —— 讲义性能计数器闭环 + 停顿/分支/缓存/总线延迟归因。
   用法：全系统 SoC 仿真路径（探针经 `npc/Makefile` 注入）：根目录执行 `make -C npc perf`（microbench test，历史 r=3.5 结果
   **18,318,000 / 1,352,016**；sdram-heap **15,329,912**）或 `cd am-kernels/... && make ARCH=riscv64-npc ... run`；
   `PERF=1` 开 APB/AXI 延迟模型，默认 r=3.5、`PERF_R45=1` 切 **r=4.5**（B1 历史频率对应的对照口径）/
   `PERF_R426=1` 切 r=4.25（历史口径）、`WITH_TRACE=0` 提速。
   产物：`PERF[snap]/[ebreak]/[final]`、`PERF-CHECK`、`ICACHE_STAT`、`DCACHE_*`、`APBDLY_CHECK`、`AXIDLY_CHECK`
   （行义见 §4）。注意：裸核 `make run` 不出 `PERF`。详见：§4、`docs/STAGE_B3_CACHE_PERF.md`。

8. **总线看门狗与延迟等式自检** —— 挂死时定位最早卡点（APB/AXI AR/R/B/W、SDRAM 各级）。
   用法：随全系统仿真默认开启（探针自带 `HANG_LIMIT`，命中打印现场并 `$finish`）；调死锁时开
   `DEBUG_APBDLY=1` / `DEBUG_AXIDLY=1` 出逐事务诊断。
   产物：`APBDLY HANG` / `AXIDLY HANG` / `AXIWATCH HANG` / `SDRAMPROBE W|R-STUCK` / `SDRAMCORE STUCK` /
   `PMEM STUCK` 行。详见：§4、`records/knowledge/SDRAM_AXI_BURST_DEBUG.md`。

9. **trace 导出 + cachesim** —— 导出访存/性能序列，离线扫 cache 配置找最优。
   用法：运行期 `CACHESIM_TRACE=<path>`（`F/R/W` 行，按握手计数）、`RETIRE_TRACE=<path>`（有效 WB 事件，连续相同 PC 不合并）或 `PERF_CTR_TRACE=<path>`（CSV）；
   `cd cachesim && g++ -O2 -std=c++17 -o cachesim main.cpp cachesim.cpp && ./cachesim <trace> --cal`。固定配置时同时指定 `--i` 和 `--d`，限二次幂行长，详见[误差与工具限制](records/process/system_review_20261212/performance/README.md)。
   产物：命中率 / extra-stall TMT / 推荐配置。详见：`cachesim/README.md`。

10. **性能分析脚本（`perf/*.py`）** —— AMAT/TMT 对账、计数器曲线、程序局部性、trace 压缩、分支方向、
    量化重建、store 路径拆分。
    用法：`python3 perf/amat_report.py <perf.log>`、`python3 perf/trace_locality.py <trace> [--cacheable-only]`、
    `python3 perf/ctr_trace_plot.py <csv>`、`python3 perf/trace_compress.py <trace>`、
    `python3 perf/branchsim.py --trace <fetch> --retire-trace <retire> --objdump <disasm>`。`store_path_analysis.py` 同参，`b4_quant_eval.py` 的 `--retire-trace` 可选。当前 `F` 是取指，不能冒充退休序列。
    产物：表/图/CSV。详见：`records/process/B4_QUANT*.md`、`records/knowledge/`。

11. **SDRAM AXI 定向回归** —— AXI BFM 直驱控制器 + 颗粒模型，防止 P-D 双根因回归。
    用法：`cd sdram && ./run.sh`。产物：`[TB] ALL PASS`（控制器 A–I 和独立宽拆桥）。详见：`sdram/README.md`、`docs/VERIF_TESTS.md` §5。

12. **综合/STA 与部件频率探针** —— 面积/时序评估（P-A 历史估算 118,805.71μm²、f_max 426MHz），性能改动前必采样。
    用法：`python3 sta/gen_synth_rtl.py ../vsrc/ysyx_22040750.v <新输出.v>` 生成可综合 RTL → `make -C <yosys-sta 目录> syn sta DESIGN=… PDK=nangate45
    CLK_FREQ_MHZ=… CLK_PORT_NAME=… O=<out> RTL_FILES=…`；部件探针 `sta/probe/probe_run.sh <top> <MHz> <outname> <rtl...>`。
    产物：`sta/result*/` 报告。详见：`records/knowledge/SYNTHESIS_STA_NPC.md`。

13. **difftest（NEMU 参考模型）** —— 在 `npc/` 用 `make DIFF=1 sim IMG=<bin>`，或 AM 侧传 `DIFF=1`。REF 由 `nemu/configs/riscv64-ref_defconfig` 配置，区别于 native 解释器。当前 RV64 源码已有 A 与特权态子集，宿主比较限执行前 PC 和执行后 32 个 GPR。
    数据访存的 skip 分类与缓存属性不同。SRAM、MROM 为单拍但没有 skip 标记。skip 会按 DUT 寄存器和 `pc+4` 重同步，设备事务、内存内容、异常和 CSR 需要独立检查。见[地址窗口](records/process/system_review_20261212/fabric/README.md)与[REF 核查](records/process/system_review_20261212/simulator/README.md)。

14. **看门狗与结束机制** —— 判定 PASS/超时/挂死，长跑防失控。层次：
    ① RTL `ebreak` retire → DPI `sim_end`；② harness 按 `a0` 打印 `HIT GOOD/BAD TRAP`；
    ③ SoC `SIM_END=<半周期>` 强制退出（riscv runner 用 `MAXCYC×2`）；④ 裸核 `VTB_MAXT`（默认 400000；
    带波形 30000）超时 FAIL；⑤ 探针 HANG 看门狗（§4）；⑥ runner 墙钟 `timeout WALL`。
    长跑：`setsid` 脱离 + `SIM_END` + 查镜像大小 + 结束后清理进程（详见 `records/knowledge/LONG_SIM_PROC_MGMT.md`）。

15. **开关速查与定向用例索引** —— 常用编译/运行开关与历史调试用例。
    开关：`DIFF / WAVE(+WAVE_ON/WAVE_FILE/WAVE_START/END/DIV) / WITH_TRACE / WITH_SDL / PERF / PERF_R45 /
    PERF_R426 / DEBUG_APBDLY / DEBUG_AXIDLY`、AM 侧 `BOOT_MODE / HEAP_SIZE / LDS / BOOT_S`；`npc/build/.build_cfg` 含 `DEBUG_AXIDLY`，Makefile 与宿主头文件为显式依赖。裸核 `.deps_*` 有独立边界，见 [NCR-F0008/F0016](records/process/npc_correctness_review/FINDINGS.md)。
    定向用例：正式 15 例见 §1（其中 `fencei_pipeline`=SMC 反例、`lduse_fwd`=load-use 前递、`shift_fwd`=移位自依赖）；
    历史 `tmp/*.S`（`divuw_dbg.S`、`jalr_raw.S`、`jalr_seq.S`）与 records 内嵌反例（如 R-5b 远目标行边界用例）。
    详见：`docs/RUN_GUIDE.md`、`docs/DEBUG_WORKFLOW.md` §2。

## 4. 常用输出行速查

| 输出行 | 来源探针 | 关键字段含义 |
|---|---|---|
| `PERF[snap @N]` | `perf_counters` | 每 5,000,000 周期的进度快照（长跑用） |
| `PERF[ebreak]` / `PERF[final]` | `perf_counters` | `cycles/retire/ifu_deliver/lsu/exu`；classes（mem/csr/branch/compute/other/bubble）；`ifu_miss/mul`；stalls（lduse/mdu）；branches（taken/ntaken/jal/jalr）；rd/st_region |
| `PERF-CHECK OK/FAIL` | `perf_counters` | 按 pipeline、cat_sum、fetch 校验在途、分类和取指守恒。riscv-tests 将失败或缺项标为性能无效并返回非零 |
| `ICACHE_STAT` / `ICACHE_MISS_PENALTY` | `icache_stats` | hit/miss/hit_lat/tmt_sum；分区域缺失 avg/n/peak |
| `DCACHE_STAT` / `DCACHE_*_MISS_PENALTY` / `DCACHE_WR_MISS_SPLIT` / `DCACHE_MMIO_LAT` | `dcache_stats` | hit/miss/wb；读/写缺失分区域代价；写缺失 fill/wb 拆分；MMIO 时延 |
| `APBDLY_CHECK … EQUATION OK/eqv` | `apbdly_check` | `n_txn/eq_viol/avg_k/avg_exp/avg_t1′/max_k`；延迟等式 按整数截断核对实际延迟，前提为开启延迟且有对应事务 |
| `AXIDLY_CHECK … EQUATION OK` | `axidly_check` | `n_rbeats/eq_viol_r/burst_mismatch/n_b/eq_viol_b` |
| `PMEM COUNT` / `AXIWATCH HANG` / `SDRAMPROBE …` / `SDRAMCORE STUCK` / `PMEM STUCK` | 各 watchdog | 卡点现场（HANG 即 `$finish`） |

## 5. 文档区

| 位置 | 内容 |
|---|---|
| [Agent 操作目录](../../agent/README.md) · [工作流](docs/WORKFLOW_POLICY.md) | 接管、执行、协作与留档 |
| [新核整体计划](docs/ooo/README.md) · [独立验证入口](../ooo/README.md) · [P1 实测](records/process/ooo-p1/README.md) · [P2 实测](records/process/ooo-p2/README.md) · [P3 单核 A](records/process/ooo-p3/README.md) · [特权与陷入](records/process/ooo-p3/priv/README.md) · [Sv39 地址翻译](records/process/ooo-p3/sv39/README.md) · [单核平台与 OpenSBI](records/process/ooo-p3/platform/README.md) · [单 hart Linux 验证](records/process/ooo-p3/linux/README.md) | 单宽乱序 RV64 原型、除法器与 ROB 对照、复用缓存及逐条对拍、标准原子指令、C 程序、M/S/U 异常与中断、Sv39 页表和权限、固件与 Linux 串口交互验证。见[新旧测试分工](../ooo/README.md#validation)和 [P4 单宽 IPC 对照与双宽评审](records/process/ooo-p4/README.md) |
| [原阶段记录](records/process/project-history/README.md) · [缺陷复盘](records/knowledge/npc-defects/README.md) · [验证策略](docs/verification-strategy/README.md) | 三级 README 的专题正文 |
| [全项目审阅](records/process/system_review_20261212/README.md) · [开发路线](records/process/system_review_20261212/roadmap/README.md) | 2026-12-12 静态复核、当前勘误、功能与验证阶段建议 |
| [`docs/`](./docs/) | **活跃文档**：`PROJECT_OVERVIEW.md`（总览/现状与目标/文档索引——先看这个）、`DEBUG_WORKFLOW.md`（开关/启动链/硬件经验/阶段记录）、`RUN_GUIDE.md`（各测试程序编译运行速查）、`VERIF_TESTS.md`（验证体系：微测试/断言/形式化/SDRAM TB）、`WORKFLOW_POLICY.md`（推进工作流政策 + **文档资产整理 SOP**）、`LINUX_PLAN.md`（**顶层计划：双端启动 Linux + 体系结构优化，M0~M8**）、`LINUX_M1_PLAN.md`（M1已结档，保留原位）、[`LINUX_M2_PLAN.md`](docs/LINUX_M2_PLAN.md)（M2六Phase计划，2026-10-21 v0.2已确认、P1设计Active；人工RTL/验证、AI设计审查）、`RISCV_TESTS_PLAN.md`（套件引入计划与 R-1~R-5 状态）、`ARCH_OPT_BACKLOG.md` + `arch_opt/`（优化台账与子文档）；**历史阶段计划（已全部结档）**：`B3_PLAN.md`/`STAGE_B3_CACHE_PERF.md`/`B4_PLAN.md`/`B4_Q7_PLAN.md`/`OPT08_PLAN.md`（❌ 否决留档） |
| [`linux/dtb/`](./linux/dtb/) | **M1-P2 NEMU native DTS 源码/目标配置**：P8已增加UART/MTIMER和console，使用见其README |
| [`linux/initramfs/`](./linux/initramfs/) | **M1-P3 NEMU initramfs 首版**：`/init`、BusyBox、控制台设备节点与构建说明 |
| [`linux/boot/`](./linux/boot/) | **M1-P8 NEMU Linux首启**：独立构建/两轮shell验证、配置快照及哈希 |
| [`records/process/`](./records/process/) | **归档·日志型**：各阶段实施/调试过程记录、任务提示词、riscv-tests 结果表（索引见其 README） |
| [`records/knowledge/`](./records/knowledge/) | **归档·经验性**：案例复盘/方法论/性能分析 + 跨文档经验地图（索引见其 README） |

整机（SoC 全系统仿真 / difftest / NVBoard）与 AM 应用的运行方式见仓库级文档：根 `README.md` → `npc/README.md` → `docs/RUN_GUIDE.md`。

<a id="topics"></a>
### 验证与调试专题索引

原 [NPC §6](../README.md#6-验证与调试文档索引npcverif) 的专题表。表内 `verif/` 开头的路径以 `npc/` 为基准。

| 文档 | 内容 | 进度 |
|---|---|---|
| [全项目审阅](records/process/system_review_20261212/README.md)与[候选路线](records/process/system_review_20261212/roadmap/README.md) | 2026-12-12 基线、证据边界、后续多核超标量乱序核及验证计划 | 静态核对，未启动开发 |
| [项目总览](docs/PROJECT_OVERVIEW.md) | **项目整体介绍（入口）**：组件地图、阶段 A–K 进度总表、文档索引、快速开始、关键事实 | ✅ 现行 |
| [`verif/docs/RUN_GUIDE.md`](docs/RUN_GUIDE.md) | **运行速查**：cpu-tests/am-tests/microbench/rt(PSRAM+SDRAM)/test_prog/npc sim/verif 的编译运行命令 + 参数 + 常见坑 | ✅ 现行 |
| [`verif/docs/DEBUG_WORKFLOW.md`](docs/DEBUG_WORKFLOW.md) | 权威验证链路、数据逐级定位法、波形/编译开关管理（DIFF/WAVE/WITH_TRACE/WITH_SDL）、LDS/BOOT_S 链接启动、程序启动流程、硬件经验 | 现行，持续更新 |
| [`verif/docs/VERIF_TESTS.md`](docs/VERIF_TESTS.md) | 测试体系（verif 微测试/断言/形式化；运行命令见 RUN_GUIDE） | 现行 |
| [`verif/docs/B3_PLAN.md`](docs/B3_PLAN.md) | **B3 阶段**：分阶段计划与完成状态（阶段 1–7 ✅；**阶段 8 P-A~P-H 全部完成**，E4 落地按用户裁决暂停） | ✅ 结案 |
| [`verif/docs/STAGE_B3_CACHE_PERF.md`](docs/STAGE_B3_CACHE_PERF.md) | B3 讲义必做题全清单 → 现状映射（34 项）+ P-A~P-H 任务计划表 + §2 参数化分析 | ✅ 全部有产出/豁免 |
| [`verif/docs/B4_PLAN.md`](docs/B4_PLAN.md) | **B4 阶段（已结档）**：讲义 36 项现状映射 + Q1–Q7 阶段表；结档证据见 `records/process/B4_Q7_CLOSE.md` | ✅ 结档 |
| [`verif/docs/ARCH_OPT_BACKLOG.md`](docs/ARCH_OPT_BACKLOG.md) + `arch_opt/` | **架构优化总台账**：OPT-01~19 收益/状态/决策日志 + 各专题子文档（时序/几何/微架构/前端/布局/ISA） | ✅ 现行 |
| [`verif/docs/RISCV_TESTS_PLAN.md`](docs/RISCV_TESTS_PLAN.md) | **riscv-tests 引入计划与 R-1~R-5 状态**（NPC 历史 `66 PASS/0 FAIL/1 SKIP`）；结果表 `records/process/RISCV_TESTS_RESULT_{npc,nemu}.md` | ✅ 完成 |
| [`verif/docs/WORKFLOW_POLICY.md`](docs/WORKFLOW_POLICY.md) | 开发推进工作流政策（计划先行/阶段停点/留档/上下文管理与交接） | ✅ 现行 |
| [`verif/cachesim/README.md`](cachesim/README.md) | cachesim 用法/配置/成本模型/对账口径（P-E E1 历史样本对账） | ✅ 现行 |
| [`verif/records/README.md`](records/README.md) | **归档入口**：process/knowledge 分区说明 + 工具链状态 + 2026-09-21 结构化重构记录 | ✅ 现行 |
| [`verif/records/process/README.md`](records/process/README.md) | 过程日志索引：**按项目推进顺序**（访存→外设→B3 阶段1–8（P-A~P-H 计划→结果→附件）→ONScripter→环境）+ 权威/快照/被取代表 | ✅ 现行 |
| [`verif/records/knowledge/README.md`](records/knowledge/README.md) | 经验索引：B3 性能链（含被取代标注）/工具入门/工程方法/跨平台旧案 + 按阶段经验地图 | ✅ 现行 |
| [`verif/records/process/STAGE_H_ONWARDS_TASKS.md`](records/process/STAGE_H_ONWARDS_TASKS.md) | 讲义阶段 H–K 的任务定义与实现路径 + 完成记录 | H–J5 ✅；K 🔶（ChipLink 结构保证） |
| [`verif/records/knowledge/MEM_PIPELINE_OPT.md`](records/knowledge/MEM_PIPELINE_OPT.md) | 访存流水线性能分析与优化方向（方法论/浪费点清单；**架构现状已按 P-D 更新为 AXI SDRAM**） | 审计完成；P-D/P-F 已落地部分方向 |
| [`verif/README.md`](README.md) | verif 目录结构与文件功能总索引 + **调试技术目录（用途/用法/产物/详见）** + 输出行速查 + 使用约定 | ✅ 现行 |

## 6. 使用约定

- **文档入库范围**：`npc/.gitignore` 只放行各级 `README.md` 与代码/脚本白名单；`docs/`、`records/` 下其余
  md 与生成物（如 `riscv_tests_link_npc.ld`）为工作区本地文档，以各级 README 索引为查阅入口。
  注意白名单不含 `*.sh/*.txt/*.ld`：新增脚本/链接脚本需加 `!` 白名单或 `git add -f`，否则会被静默忽略。
- **依赖未入库文件**：裸核微测试链接依赖 `npc/scripts/linker-soc.ld`（与 `linker-sram.ld`）——不在版本控制内，
  clean clone 需先具备对应脚本；riscv-tests 链接脚本由 `riscv_tests_build.sh` 当场生成，不受影响。
- **超时口径**：裸核 `VTB_MAXT`（默认 400000；波形 30000）；SoC `SIM_END`（半周期计数）；riscv runner
  `MAXCYC×2` + `WALL=120s` 双看门狗。超时一律当"未判定"，不算 PASS。
