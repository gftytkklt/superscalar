# "一生一芯" 工程项目（ysyx-workbench）

这是"一生一芯"课程的工程工作区，包含软件模拟器、自研处理器 RTL 以及配套的软件栈/OS 实验。课程原始初始化见[实验讲义][lecture note]。`init.sh` 可能克隆、自动提交、修改 shell 配置，`npc-chisel` 分支还可能删除原目录。已有工程请先核对当前版本和本地依赖。

| 查阅目的 | 入口 |
|---|---|
| 处理器、验证与调试 | [NPC 架构](npc/README.md) → [验证环境](npc/verif/README.md) → [项目总览](npc/verif/docs/PROJECT_OVERVIEW.md) |
| 乱序 CPU 原型 | [目标架构](npc/verif/docs/ooo/README.md) · [双宽 RTL 与复现](npc/ooo/README.md) · [正确性与 PPA 对照](npc/verif/records/process/ooo-p1/README.md) · [裸核对拍](npc/verif/records/process/ooo-p2/README.md) · [单核 A](npc/verif/records/process/ooo-p3/README.md) · [特权与陷入](npc/verif/records/process/ooo-p3/priv/README.md) · [Sv39 地址翻译](npc/verif/records/process/ooo-p3/sv39/README.md) · [单核平台与 OpenSBI](npc/verif/records/process/ooo-p3/platform/README.md) · [单 hart Linux 验证](npc/verif/records/process/ooo-p3/linux/README.md) |
| 阶段成果及证据 | [系统修复与审阅](npc/verif/records/process/project-history/README.md#system) · [CCR / CRP](npc/verif/records/process/project-history/README.md#ccr) · [NPC / Linux 前置审阅](npc/verif/records/process/project-history/README.md#reviews) |
| 运行与排错 | [原核仿真](npc/verif/docs/simulation/README.md) · [程序速查](npc/verif/docs/RUN_GUIDE.md) · [调试](npc/verif/docs/DEBUG_WORKFLOW.md) · [验证判据](npc/verif/docs/VERIF_TESTS.md) |
| 工程协作 | [维护者入口](AGENTS.md) · [验证记录索引](npc/verif/records/README.md) |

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
- [B3、B4、riscv-tests 与验证体系的阶段记录](npc/verif/records/process/project-history/README.md#verification)
- [新核](npc/ooo/README.md) 已在单 hart、双宽乱序整数原型上接入原缓存，执行 RV64A 汇编和 C 程序并逐条对照 NEMU。独立仿真平台已通过[单 hart Linux 串口交互](npc/verif/records/process/ooo-p3/linux/README.md)，见[验证分工](npc/ooo/README.md#validation)。[双发射和双退休实测](npc/verif/records/process/ooo-p4/wide/README.md)中，带缓存独立整数流达到 1.833 IPC。旧 SoC 仍使用五级核。
- 🎯 **后续目标**（多核配置仍待评审）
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

在 Linux 工作区根目录运行。核对 Verilator、RISC-V 交叉工具链和 C++ 编译器，原核裸测还需要本地 `npc/scripts/linker-soc.ld`。两个示例使用独立输出目录。

```bash
make -C npc/ooo BUILD=build/local-lint lint
make -C npc/verif BUILD=build/local-micro run T=cache_data
```

第一条只检查新核选源的语法与 lint 规则。第二条运行原核微测试，核对正常退出、`[SIGNATURE] cache_data MATCH` 和 `RESULT: PASS`。详细输入与覆盖见[原核命令](npc/verif/docs/simulation/README.md#core)、[新核接口与复现](npc/ooo/README.md#复现)。整机 `sim`、`verilog` 和 NEMU native 的部分构建/运行入口会调用自动提交，先读[调用链和影响](npc/verif/docs/simulation/README.md)。

- 子项目编译/仿真各自在自己的目录内以 `make` 驱动（参见各子项目 README）；
- 顶层 `Makefile` 仅用于 ysyx 自动 git 提交（tracer 机制），请勿修改其中"勿动"部分。

## 分支说明（本地）

- `ooo` 保留原核作为对照，在 [npc/ooo](npc/ooo/README.md) 独立构建新核。该分支的单 hart Linux 记录只覆盖独立仿真平台。
- `boot_linux` 保存原核路线。见 [M1 native Linux 与 REF 启动配方](npc/verif/linux/boot/README.md)和 [M2 A 扩展计划与分工](npc/verif/docs/LINUX_M2_PLAN.md)。
- new_world: PA4.5选做部分分支，npc验证环境与用例搭建
- soc: 与第六期讲义兼容的分支，大概开发至SPI接口（未完成）
- pa3-test: 软件部分运行仙剑和rt的第五期流片环境
- 其余分支的用途未核实。用 `git branch --show-current` 查看检出分支。

[lecture note]: https://ysyx.oscc.cc/docs/
