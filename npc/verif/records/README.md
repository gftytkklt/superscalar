# npc/verif/records —— 归档区（历史调试过程与经验记录）

> **2026-12-30 新核 OOO-P4** · [双发射、双退休与系统回归](process/ooo-p4/wide/README.md) · [IPC 和 PPA 复现](process/ooo-p4/wide/README.md#reproduce) · [单宽取指桥](process/ooo-p4/fetch/README.md) · [实现评审](process/ooo-p4/README.md) · [原版基线](process/ooo-p4/evidence/README.md)。

> **2026-12-24 新核 OOO-P3** · [单核 A 的程序执行、异常与访存检查](process/ooo-p3/README.md) · [单核 A 证据](process/ooo-p3/evidence/README.md) · [M/S/U 程序、陷入和中断](process/ooo-p3/priv/README.md) · [特权验证证据](process/ooo-p3/priv/evidence/README.md) · [Sv39 地址翻译](process/ooo-p3/sv39/README.md) · [翻译证据](process/ooo-p3/sv39/evidence/README.md) · [平台与 OpenSBI](process/ooo-p3/platform/README.md) · [平台证据](process/ooo-p3/platform/evidence/README.md) · [Linux 验证与时基](process/ooo-p3/linux/README.md) · [Linux 证据](process/ooo-p3/linux/evidence/README.md)。

> **2026-12-24 新核 OOO-P2** · [缓存接入与原核、新核、NEMU 对拍](process/ooo-p2/README.md) · [复现与证据摘录](process/ooo-p2/evidence/README.md)。

> **2026-12-24 新核 OOO-P1** · [乱序执行、精确退休与 PPA](process/ooo-p1/README.md) · [复现与证据摘录](process/ooo-p1/evidence/README.md)。

> **2026-12-12 现有系统修复** · [本次补改、原因及复测](process/system_followup_20261212/README.md) · [原回归发现的反例](process/system_regression_20261212/README.md) · [首批修改与实验](process/system_repairs_20261212/README.md)。本批修复已确认并提交，见[提交回执](process/README.md#system-repair-commit-20261212)。Linux M2-P1 保持设计讨论停点。

> **2026-12-30 工程治理** · [Agent 工作流迁移、证据与接续演练](process/agent-20261230/README.md)。历史“当前”和“唯一入口”仅对应各自日期及分支，接续见[冷启动入口](../../../.agent/CURRENT_STATE.md#active-execution-context)。

> **归档说明（2026-09-04 重组；2026-09-21 结构化重构）**：本目录为纯归档区，按文档性质分两类存放：
>
> | 子目录 | 性质 | 内容 |
> |---|---|---|
> | [`process/`](./process/) | **日志型** | 阶段实施记录、调试过程时间线、任务提示词（续作 PROMPT）、计划——**按项目推进顺序组织**（访存体系→外设→B3 阶段1–8→**B4 阶段 Q1–Q7 + riscv-tests R-1~R-5**→ONScripter→环境），重复/取代关系见其 §7 |
> | [`knowledge/`](./knowledge/) | **经验性** | 案例复盘、方法论沉淀、性能分析——按「B3 性能链 / 工具入门 / 工程方法 / 跨平台旧案」分组，含按阶段排序的经验地图 |
>
> **当前活跃文档**（入口/工作流/运行速查/测试体系/riscv-tests/优化台账）在上级目录 `npc/verif/`，
> 总入口见 `../docs/PROJECT_OVERVIEW.md`（含"现状与目标"：NEMU+NPC 双端启动 Linux、NPC 持续性能优化），
> 调试技术目录见 `../README.md` §3。
> 新阶段的产出按 `../docs/WORKFLOW_POLICY.md` §4 落档：过程记录入 `process/`，提炼的经验入 `knowledge/`，
> 并同步更新对应 README 索引。

## 索引

- **日志型归档索引**：[`process/README.md`](./process/README.md) —— 访存体系（STAGE1–3）/
  RT-Thread·SDRAM·外设（STAGE_F–K、J0–J5）/ **B3 性能优化阶段1–8（含 P-A~P-H 计划→结果→附件）** /
  **B4 阶段 Q1–Q7 与 riscv-tests R-1~R-5（含结果表）** / ONScripter / 环境（含附件清单与权威/快照/被取代表）
- **经验性归档索引**：[`knowledge/README.md`](./knowledge/README.md) —— B3 性能链（含被取代标注）、
  形式化/综合 STA 入门、长仿真进程管理、跨平台旧案 + 按阶段排序的经验地图

> **重构记录（2026-09-21）**：本轮按"项目推进顺序"重排两张索引、补全缺失条目（附件、
> `YSYXSOC_REGEN_SETUP`、`B3_CTR_TRACE`）、标注重复/取代关系；计划与范围见
> [`RECORDS_RESTRUCTURE_PLAN.md`](./RECORDS_RESTRUCTURE_PLAN.md)（含讲义复核结论）。

当前Linux主线：M1已交接；[M2过程记录](process/LINUX_M2_AMO.md)收录2026-10-11计划自审及2026-10-21 CRP闭合后的Project Resume；沿用六Phase，计划v0.2已确认、P1设计讨论Active，唯一下一入口见[Linux Next](../../../.agent/TASK_QUEUE.md#linux-next)，人工RTL与AI审查职责见[整体计划](../docs/LINUX_M2_PLAN.md)。

## 工具链历史记录（B3/E1，按各自日期）

独立CCR：[P10最终报告](process/code_correctness_review/FINAL_REPORT.md) **Completed（按用户两缺源验收豁免闭合）**；12,663/12,665身份按声明深度已审，2项缺源仍未审，未解释差集0。审阅当时有 119 项待处置（H13/M79/L27、5CQ）；[最终问题](process/code_correctness_review/FINAL_FINDINGS.md)、[覆盖](process/code_correctness_review/COVERAGE.md)、[证据](process/code_correctness_review/EVIDENCE_INDEX.md)、[修复/回归建议](process/code_correctness_review/REPAIR_AND_REGRESSION.md)。[CRP 关闭记录](process/code_correctness_review/repair-status/final-20261021/README.md#closure-20261021)列出 109 项验收通过、6 项延期或部分完成、2 项移交和 2 项无需实施闭合。[P10收尾/提交回执](process/code_correctness_review/P10.md#p10-final-approval-20261017)；此为 P10 当时状态，现行主线见页首。


| 项 | 状态 | 说明 |
|---|---|---|
| **yosys-sta** | ✅ 已安装（2026-09-08） | oss-cad-suite (Yosys 0.68) + iEDA/icsprout55；GCD 样例与 npc 均跑通 |
| **ysyxSoC Chisel 重生成链** | ✅ 已打通（2026-09-09，P-D 前置） | mill 0.11.12/firtool 1.51.0/JDK17；学号定制点=`soc/CPU.scala` BlackBox 类名；apb_delayer 固化；**重生成后 PERF 与基线逐位一致**。详见 `process/YSYXSOC_REGEN_SETUP.md` |
| **oss-cad-suite / btormc** | ✅ 已装（`~/oss-cad-suite`） | sby/boolector 可用（阶段6 解锁；`records/knowledge/FORMAL_VERIFICATION_NPC.md`） |
| **OpenSTA** | — 不需要 | yosys-sta 用 iEDA/iSTA |
| **npc 可综合化适配（E1a）** | ✅ 已完成 | `verif/sta/gen_synth_rtl.py`：去 DPI + blackbox `sram_behav` |
| **E1b：STA 出频率算 `r`** | ✅ 已完成 | icsprout55 f_max≈349.7MHz→`r≈3.5`；nangate45 复测 120,383.62μm²/411MHz（`process/B3_STAGE8_AREA_N45.md`）；A1 后 118,805.71μm²/426MHz |
| **E1c/E1d：APB 延迟校准 + 等式校验** | ✅ 已完成（2026-09-08） | `apb_delayer.v`（B 方案，`PERF_DELAY` 门控）；`(t1−t0)·r == t1'−t0` EQUATION OK；IPC 0.196→0.0738（`process/B3_STAGE5_PERF.md`） |
| **B3 阶段1–8 全部任务** | ✅ 完成（E4 用户裁决暂停） | 讲义 34 项清单与状态见 `../docs/STAGE_B3_CACHE_PERF.md` §1；推进历史见 `process/README.md` |
| **B4 阶段（Q1–Q7）** | ✅ 结档（2026-09-22） | 量化/计数器/branchsim/fence.i 反例/流水线形式化 depth 20/2 个真实 RTL 缺陷；`../docs/B4_PLAN.md`、`process/README.md` §3.4、`process/B4_Q7_CLOSE.md` |
| **riscv-tests 接入（R-1~R-5）** | ✅ 完成（2026-09-22） | NPC **66 PASS/0 FAIL/1 SKIP**；`process/RISCV_TESTS_R3.md`、`process/B4_R5_RISCV_FIXES.md`、结果表 `process/RISCV_TESTS_RESULT_{npc,nemu}.md` |
| **NEMU REF 语义修复（N-1）** | ✅ 完成（2026-09-22） | `mulh/mulhsu/mulhu` + `div*/rem*` 修复 → NEMU **66/0/1/0**，mul/div 可 DIFF=1；`process/NEMU_REF_FIXES.md`（含 REF `.so` 构建要点） |

> 下一步回到全局目标：**① NEMU+NPC 双端启动 Linux；② 持续性能优化**
> （依据 `PROJECT_OVERVIEW.md` 未来目标 + `knowledge/MEM_PIPELINE_OPT.md` 的方法底座 +
> `process/B3_STAGE8_PE_DSE.md` 的 Pareto 备选方案，如需重启 E4）。

2026-10-22：[NPC全量正确性审阅NCR-U1](process/npc_correctness_review/README.md)完成首轮身份/验证判据实审并落档，整体Partial；结果待确认/commit，未修复，Linux原恢复入口保持。

2026-10-22：[Linux实施前审阅](process/linux_prerequisite_review/README.md)：U1整体依赖与当前静态核实Completed，整体Partial；确认/commit Pending，M2-P1仍待用户草图及裁决。

## 2026-12-12 全项目静态审阅

[结论与六份专项证据](process/system_review_20261212/README.md) · [清点及复核](process/system_review_20261212/inventory/README.md) · [多核超标量乱序开发路线](process/system_review_20261212/roadmap/README.md)。历史动态数据与本轮静态判断分列。Linux、NCR 和 LPR 原阶段不变。
