# "一生一芯" 工程项目（ysyx-workbench）

> **2026-12-12 现有系统修复** · [本次补改、原因及复测](npc/verif/records/process/system_followup_20261212/README.md) · [原回归发现的反例](npc/verif/records/process/system_regression_20261212/README.md) · [首批修改与实验](npc/verif/records/process/system_repairs_20261212/README.md)。本批修复已确认并提交，见[提交回执](npc/verif/records/process/README.md#system-repair-commit-20261212)。Linux M2-P1 保持设计讨论停点。

> **2026-12-12 全项目审阅** · [结果及证据](npc/verif/records/process/system_review_20261212/README.md) · [多核超标量乱序 RISC-V 开发路线](npc/verif/records/process/system_review_20261212/roadmap/README.md)。路线为建议，Linux M2-P1 仍在设计讨论。

> **当前主线（2026-10-21）**：CRP既有批准范围已确认并[关闭提交65edf6c](npc/verif/records/process/code_correctness_review/repair-status/final-20261021/README.md#closure-20261021)；109修复验收通过、6延期/Partial、2能力移交、2无需实施闭合，原未测限制保留。用户要求回到Linux启动主线；M1已交接，[M2计划v0.2](npc/verif/docs/LINUX_M2_PLAN.md)已获用户确认，P1已Start / Active（设计讨论）。唯一下一入口见[TASK_QUEUE / Linux Next](.agent/TASK_QUEUE.md#linux-next)；下方各日期的CCR/CRP状态保留历史截面。

这是"一生一芯"课程的工程工作区，包含软件模拟器、自研处理器 RTL 以及配套的软件栈/OS 实验。课程原始初始化见[实验讲义][lecture note]。`init.sh` 可能克隆、自动提交、修改 shell 配置，`npc-chisel` 分支还可能删除原目录。已有工程请先核对当前版本和本地依赖。

## 整体架构

工作区由若干协同工作的子项目组成：

| 目录 | 角色 | 说明 |
| --- | --- | --- |
| `nemu/` | 软件参考模型 | RISC-V 指令级模拟器（NEMU），以独立配置提供 NPC 仿真的 difftest 参考模型 |
| `npc/` | **自研处理器** | 自研 RISC-V64 处理器（RTL 单文件 `vsrc/ysyx_22040750.v`：五级流水 + 参数化 I/D Cache），集成进 Chisel 生成的 `ysyxSoCFull` SoC，经 AXI4（64bit）接入总线；SDRAM 走 `AXI4SDRAM` + 32B 突发、带延迟校准模块；含独立验证环境与文档 `npc/verif/`（详见 [npc/README.md](./npc/README.md) §6 文档索引） |
| `abstract-machine/` | 运行库 | AM（Abstract Machine）教学运行库：为 OS 与 App 提供硬件抽象。NPC 端 VME/MPE 仍选用 dummy 实现 |
| `am-kernels/` | 核内测试集 | 运行在 AM 之上的内核测试程序 |
| `nanos-lite/` | 操作系统 | 基于 AM 的教学操作系统（进程/虚存/文件系统/设备驱动） |
| `navy-apps/` | 应用 | 运行在 nanos-lite 上的应用集合（pal、仙剑、Lua、NES 模拟器等） |
| `rt/` | RTOS | RT-Thread，可移植到 AM 之上运行的操作系统实验 |
| `fceux-am/` | 应用 | 移植到 AM 的 FC 模拟器 |
| `nvboard/` | 虚拟开发板 | 通过 SDL 模拟板级输入输出 |

> **工程边界**：根仓库跟踪 `npc`、`nemu`、`abstract-machine`、`nanos-lite`、`navy-apps` 与 `rt` 的部分内容。`am-kernels`、`fceux-am`、`nvboard`、`yosys-sta`、`npc/ysyxSoC` 和部分应用、库及参考模型依赖有独立 Git 版本与本地差异。完整恢复还需核对配置、链接脚本、软链和生成物。见[分区清单](npc/verif/records/process/system_review_20261212/inventory/README.md)。

### 数据流概览

```
   C/汇编 测试程序 (am-kernels / test_prog)
        │ 编译链接（flash 基址 0x30000000）
        ▼
   NPC 核（RV64 五级流水）─→ I/D Cache（4KB/32B/2 路，可参数化）
        │                          │ AXI4（64bit；cacheable 32B 突发 / MMIO 单拍）
        │                          ▼
        │                  ysyxSoC 总线 ─→ Flash / PSRAM / SRAM / UART/GPIO/PS2/VGA
        │                          └─→ SDRAM 控制器（AXI4SDRAM；axi4_delayer/axi64to32 校准与宽拆）
        ▲
        │ difftest 同步（GPR/PC 逐指令对拍）
   nemu 软件参考模型
```

- 板级接口：RTL 经 SoC 接 UART 等外设。既有 NVBoard 记录属于虚拟板级验证，实板状态另核；
- 仿真侧：`npc` 经 Verilator 编译成 `ysyxSoCFull` 仿真模型，显式开 `DIFF=1` 后按有效事件比较 PC/GPR。MMIO 可跳过，CSR、内存副作用另验；
- 软件侧：`abstract-machine` 及以上运行于处理器之上，支撑整机程序与操作系统实验。

### 验证/测试分层（工具用途与用法目录：`npc/verif/README.md` §3）

| 层 | 对象 | 主要技术与入口 |
| --- | --- | --- |
| L1 裸核微验证 | CPU 核 + 自写 AXI 内存模型 | `npc/verif` 的 `make`/`run`/`fst`（15 例定向微测试）、`ptest`/`pfst`（主存模式）、`assert`/`assert-cache`（12 个源文件，62 处 `$error`） |
| L2 形式化 | 核/缓存/总线模块（裁剪 RTL + 53 个 `PROBE_*`） | `make formal` 四件（div/axiburst/icache/pipeline；`pipeline` 默认 12，历史深探 20） |
| L3 全系统 + difftest | `ysyxSoCFull` + NEMU 参考模型 | `npc` 的 `make DIFF=1 sim IMG=<镜像绝对路径>` + AM/cpu-tests/riscv-tests 套件（riscv-tests 历史 NPC 自校验 66 PASS/1 SKIP） |
| L4 性能/面积 | SoC+总线延迟模型 / 综合网表 | 性能计数器与看门狗（`make perf` 历史 r=3.5，18,318,000/1,352,016）、cachesim、`npc/verif/sta/` STA 与部件频率探针 |

> 以上是资产和历史记录。裸核 `finish`、套件总退出码、旧 BMC 和默认二进制都有证据限制。使用前请读[验证范围](npc/verif/records/process/system_review_20261212/verification/README.md)和[模型配对核查](npc/verif/records/process/system_review_20261212/simulator/README.md)。

## 现状与目标

本工作区作为同时包含 **RISC-V 软件解释器（NEMU）、自研处理器 RTL（NPC）、简易操作系统
（nanos-lite / RT-Thread）与 SoC 集成（ysyxSoCFull）** 的完整平台：

- **NEMU** 的 native RV64 单 hart 已有 Linux 首启记录，NPC REF 使用另一套构建配置。当前本地模型需重新配对。
- **NPC** 为单核单发射顺序五级流水，支持 RV64IM 主路径和部分 M 态功能。A、完整特权与 Sv39 尚未实现，ChipLink 仅有结构记录。阶段 A–K 见 `npc/verif/docs/PROJECT_OVERVIEW.md` §3。
- ✅ **B3「性能优化和简易缓存」**：全部可执行项均完成或已记录豁免——
  阶段 1–7 结案；阶段 8（P-A~P-H）全部完成（E4 缓存几何落地按用户裁决暂停）；
  train 规模：xip 2.458B / sdram-heap 2.135B / **全 SDRAM 1.917B cycles**（长跑最优），
  见 `npc/verif/docs/B3_PLAN.md`、`npc/verif/docs/STAGE_B3_CACHE_PERF.md`；
- ✅ **B4「流水线优化与验证深化」**：Q1–Q7 全部结档（量化/计数器/branchsim/fence.i 反例/流水线形式化
  depth 20/2 个真实 RTL 缺陷修复/OPT-05 暂缓、OPT-11 否决），见
  `npc/verif/docs/B4_PLAN.md`、`npc/verif/records/process/B4_Q7_CLOSE.md`；
- ✅ **riscv-tests 接入与 R-5 修复**：官方 rv64ui+rv64um 67 例（NPC 自校验），修复 divuw/remuw 与
  `jalr rd=rs1` 两个真实缺陷后 **66 PASS / 0 FAIL / 1 SKIP**（ma_data 对齐异常未实现）；
  **NEMU REF 语义缺陷（mulh/div）已单独立项修复（N-1）**，NEMU 原生同为 66/0/1/0 且 mul/div 用例可 DIFF=1；
  见 `npc/verif/docs/RISCV_TESTS_PLAN.md`、`npc/verif/records/process/{B4_R5_RISCV_FIXES,NEMU_REF_FIXES}.md`；
- ✅ **验证体系**：15 例定向微测试、12 个断言文件、形式化四件（`pipeline.sby` 默认 depth 12，20 为历史结果）、
  difftest 对拍、性能计数器/看门狗/cachesim/STA 等；**调试技术目录见
  `npc/verif/README.md` §3**（每项含用途/用法/产物）；
- 🎯 **后续目标**（多核方案为评审建议）
  1. 保留 NEMU native 首启基线，补齐 **NPC 端 Linux 启动**及特权态验证；
  2. **持续对 NPC 架构进行性能分析与优化**（方法底座见
     `npc/verif/records/knowledge/MEM_PIPELINE_OPT.md`；候选见 `npc/verif/docs/ARCH_OPT_BACKLOG.md`；
     DSE 备选方案见 `npc/verif/records/process/B3_STAGE8_PE_DSE.md`，如需重启 E4 落地）。
  3. 面向[多核超标量乱序 RISC-V](npc/verif/records/process/system_review_20261212/roadmap/README.md)，推进[模拟器验证、性能分析和 RTL 验证](npc/verif/records/process/system_review_20261212/validation/README.md)的共同接口。

> **文档入口链**：根 `README.md`（本文件）→ `npc/README.md`（处理器/验证总览）→
> `npc/verif/README.md`（验证环境、**调试技术目录 15 项**与文档索引）→
> `npc/verif/docs/PROJECT_OVERVIEW.md`（项目总览）。专题：`ARCH_OPT_BACKLOG.md`（架构优化台账）、
> `RISCV_TESTS_PLAN.md`（riscv-tests 接入与 R-5）、`B4_PLAN.md`/`B3_PLAN.md`（阶段计划）。
> **历史归档**：`npc/verif/records/README.md`（`process/` 按项目推进顺序、`knowledge/` 经验复盘，
> 含"权威/快照/被取代"关系表；2026-09-21 结构化重构）。

## 使用

- 子项目编译/仿真各自在自己的目录内以 `make` 驱动（参见各子项目 README）；
- 顶层 `Makefile` 仅用于 ysyx 自动 git 提交（tracer 机制），请勿修改其中"勿动"部分。

## 分支说明（本地）

独立CCR：[P10最终报告](npc/verif/records/process/code_correctness_review/FINAL_REPORT.md) **Completed（按用户两缺源验收豁免闭合）**；12,663/12,665身份按声明深度已审，2项缺源仍未审，未解释差集0。119项为审阅时问题总数（H13/M79/L27、5CQ）；当前修复状态见页首 CRP 导航；[最终问题](npc/verif/records/process/code_correctness_review/FINAL_FINDINGS.md)、[覆盖](npc/verif/records/process/code_correctness_review/COVERAGE.md)、[证据](npc/verif/records/process/code_correctness_review/EVIDENCE_INDEX.md)、[修复/回归建议](npc/verif/records/process/code_correctness_review/REPAIR_AND_REGRESSION.md)。修复范围已按页首所列状态关闭。[P10收尾/提交回执](npc/verif/records/process/code_correctness_review/P10.md#p10-final-approval-20261017)；CCR审阅时未改生产源码，后续修复见现行台账。

boot_linux（当前分支）: M1 Linux native首启与REF已完成/Handoff，P9 `14179a3`、收尾`6bf7ba2`；[启动配方](npc/verif/linux/boot/README.md)。[M2 NPC A扩展计划](npc/verif/docs/LINUX_M2_PLAN.md) v0.2 已于 2026-10-21 确认，P1 设计讨论进行中；采用人工RTL/验证、AI设计与审查模式。
new_world: PA4.5选做部分分支，npc验证环境与用例搭建
soc: 与第六期讲义兼容的分支，大概开发至SPI接口（未完成）
pa3-test: 软件部分运行仙剑和rt的第五期流片环境
其余分支: 我也记不清都是什么了

[lecture note]: https://ysyx.oscc.cc/docs/

2026-10-22独立审阅：[NPC正确性审阅首单元](npc/verif/records/process/npc_correctness_review/README.md)已完成并待确认/commit，整体Partial、未修复；Linux原主线及停点保持。

2026-10-22：[Linux实施前审阅](npc/verif/records/process/linux_prerequisite_review/README.md)已完成U1依赖盘点与当前静态核实；整体Partial，M2-P1及用户设计停点保持。
