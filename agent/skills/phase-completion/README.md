---
name: phase-completion
description: 阶段达到原验收边界或重开后补充完成时留档。缺证、局部单元或仅有用户声明时不判完成。
---

# 完成阶段

- **触发** 达到阶段验收边界，或重开后的补充修改完成。
- **输入** 阶段 ID、原计划、差异、验证证据、既有快照及确认与提交状态。
- **交付** 阶段完成报告、记录、状态和下一入口。

## Phase Completion — 正式持久化边界

用户声明 `Mx-Py` 完成或已授权的 Phase 到达完成边界时，先执行 Guard 并检查既有完成记录，按编号定位原计划与验收证据，依据[验收条件](../plan-change/README.md#任务状态)核实同版证据与审核结论。失败转 REWORK，缺依赖转 BLOCKED，验收不全不写完成快照。通过时按下表收尾。

| 文件 | 本次完成需持久化的内容 |
|---|---|
| `CURRENT_STATE` | 只指向下一门槛的任务 ID，注明获准阶段、基线、未提交修改与停点 |
| `TASK_QUEUE` | 登记 Phase 完成、确认和提交情况，核对任务验收与落档后关闭。保留任务 ID、延期归属与证据链接，后续仅列计划和条件 |
| `CHANGELOG_AGENT` | 追加并保留原始 Phase Completion Snapshot：Milestone/Phase、Date、Goal、Completed Changes、Modified Files、Debug / Technical Findings、Tests / Validation、Problems Solved、Remaining Risks、Next Step；同时记确认来源、HEAD/Commit State、Next Entry/Gate 与恢复资料。只写事实结果，区分本次测试与历史证据，不堆调试过程 |
| `DECISIONS` | 仅有新获批准的长期架构决策、接口契约、技术策略或重要取舍时更新；沿用统一格式/稳定 ID，不记录普通实现细节、临时方案，不重复已有决策 |
| `DOCUMENT_INDEX` | 仅在历史路径或职责变化时补跳转，新文档直接登记到工程分区索引 |

技术证据仍按既有 `records/` 流程保存，按实际影响更新项目计划/索引；模板见 `.agent/CHANGELOG_AGENT.md`。输出简短 **Phase Completion Report**，包含 Completed Phase、State Updated、Validation Result、Remaining Risks、Next Phase。核对完成/确认/提交/下一阶段状态一致后停下；除非用户明确要求，不 commit、不开始下一 Phase。

[完成模板](../../../.agent/CHANGELOG_AGENT.md#phase-completion-template) · [重开后的补充完成](../phase-reopen/README.md) · [状态分工](../../state/README.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
