# 项目阶段与审阅记录

汇集[工作区](../../../../../README.md)、[处理器](../../../../README.md)和[验证环境](../../../README.md)的原有阶段说明。同一条公告只列一次。日期、待确认和提交状态保留当时口径，恢复工作时读 [CURRENT_STATE](../../../../../.agent/CURRENT_STATE.md)。

<a id="system"></a>
## 2026-12-12 · 系统修复与审阅

> **2026-12-12 现有系统修复** · [本次补改、原因及复测](../system_followup_20261212/README.md) · [原回归发现的反例](../system_regression_20261212/README.md) · [首批修改与实验](../system_repairs_20261212/README.md)。本批修复已确认并提交，见[提交回执](../README.md#system-repair-commit-20261212)。Linux M2-P1 保持设计讨论停点。

> **2026-12-12 全项目审阅** · [结果及证据](../system_review_20261212/README.md) · [多核超标量乱序 RISC-V 开发路线](../system_review_20261212/roadmap/README.md)。路线为建议，Linux M2-P1 仍在设计讨论。

> **2026-12-12 静态核对**：[全项目审阅](../system_review_20261212/README.md) · [核心与异常反例](../system_review_20261212/core/README.md) · [缓存、互连与地址边界](../system_review_20261212/fabric/README.md) · [多核超标量乱序候选路线](../system_review_20261212/roadmap/README.md)。本轮未重跑仿真、形式化或 STA，路线不改变 M2-P1 停点。

<a id="ccr"></a>
## CCR 审阅与 CRP 修复

> **当前主线（2026-10-21）**：CRP既有批准范围已确认并[关闭提交65edf6c](../code_correctness_review/repair-status/final-20261021/README.md#closure-20261021)；109修复验收通过、6延期/Partial、2能力移交、2无需实施闭合，原未测限制保留。用户要求回到Linux启动主线；M1已交接，[M2计划v0.2](../../../docs/LINUX_M2_PLAN.md)已获用户确认，P1已Start / Active（设计讨论）。唯一下一入口见[TASK_QUEUE / Linux Next](../../../../../.agent/TASK_QUEUE.md#linux-next)；下方各日期的CCR/CRP状态保留历史截面。

- Linux主线：M1 NEMU/REF已交接；[M2 A扩展六Phase计划](../../../docs/LINUX_M2_PLAN.md) v0.2已确认，P1设计讨论已开始（2026-10-21），人工RTL/验证、AI设计审查，NPC A实现尚未开始。

独立CCR：[P10最终报告](../code_correctness_review/FINAL_REPORT.md) **Completed（按用户两缺源验收豁免闭合）**；12,663/12,665身份按声明深度已审，2项缺源仍未审，未解释差集0。119项为审阅时问题总数（H13/M79/L27、5CQ）；当前修复状态见本节 CRP 导航；[最终问题](../code_correctness_review/FINAL_FINDINGS.md)、[覆盖](../code_correctness_review/COVERAGE.md)、[证据](../code_correctness_review/EVIDENCE_INDEX.md)、[修复/回归建议](../code_correctness_review/REPAIR_AND_REGRESSION.md)。修复范围已按本节所列状态关闭。[P10收尾/提交回执](../code_correctness_review/P10.md#p10-final-approval-20261017)；CCR审阅时未改生产源码，后续修复见现行台账。

该回执记录的是当时的只读审阅，后续修复范围以[关闭台账](../code_correctness_review/repair-status/README.md)为准。M2-P1 设计讨论已开始。

<a id="reviews"></a>
## 2026-10-22 · 两项独立审阅

| 原入口 | NPC 正确性审阅 | Linux 实施前审阅 |
|---|---|---|
| 工作区 | 2026-10-22独立审阅：[NPC正确性审阅首单元](../npc_correctness_review/README.md)已完成并待确认/commit，整体Partial、未修复；Linux原主线及停点保持。 | 2026-10-22：[Linux实施前审阅](../linux_prerequisite_review/README.md)已完成U1依赖盘点与当前静态核实；整体Partial，M2-P1及用户设计停点保持。 |
| 处理器 | 2026-10-22独立NPC审阅：[NCR计划](../../../docs/NPC_CORRECTNESS_REVIEW_PLAN.md)与[U1结果](../npc_correctness_review/README.md)已落档；首轮范围/身份/判据实审完成、整体Partial，未实施修复，不改变M2-P1。 | 2026-10-22：[Linux前置审阅LPR-U1](../linux_prerequisite_review/README.md)已落档依赖、证据、裁决与阶段清单；整体Partial，无实现或新动态验收，M2-P1保持Active。 |
| 验证环境 | 2026-10-22独立NPC审阅：[NCR整体计划](../../../docs/NPC_CORRECTNESS_REVIEW_PLAN.md)、[U1结果/三层矩阵/发现与修复候选](../npc_correctness_review/README.md)。首单元Completed、确认/commit Pending，整体Partial；本轮只读审阅，无新动态验收或修复。 | 2026-10-22：[Linux前置审阅计划](../../../docs/LINUX_PREREQUISITE_REVIEW_PLAN.md)及[U1报告/矩阵](../linux_prerequisite_review/README.md)已落档；整体Partial，不完成M2-P1或改变人工实现/验证边界。 |

<a id="verification"></a>
## 阶段成果与验证口径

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
