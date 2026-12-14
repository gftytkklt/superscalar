# 完成阶段

- **触发** 达到阶段验收边界，或重开后的补充修改完成。
- **输入** 阶段 ID、原计划、差异、验证证据、既有快照及确认与提交状态。
- **交付** 阶段完成报告、记录、状态和下一入口。

## Phase Completion — 正式持久化边界

用户声明 `Mx-Py` 完成或已授权的 Phase 到达完成边界时，先执行 Guard 并检查既有完成记录，按编号定位原计划与验收证据，再依据 Session、实际修改、验证结果与当前状态盘点：

| 文件 | 本次完成需持久化的内容 |
|---|---|
| `CURRENT_STATE` | Current Milestone、Completed Phase / Status=Completed、已完成工作、代码/working tree、Last Completed Action、Remaining Work、Known Risks、Next Phase / Next Action；修改未提交时明确写“Working tree contains uncommitted Phase changes”或等价表达 |
| `TASK_QUEUE` | 当前 Phase 标记完成，清理完成 Task，下一 Phase 设为 Next；保留未完成/延期项及归属。仅保留依赖所需的完成状态/快照链接，完整历史放 CHANGELOG |
| `CHANGELOG_AGENT` | 追加不可变式 Phase Completion Snapshot：Milestone/Phase、Date、Goal、Completed Changes、Modified Files、Debug / Technical Findings、Tests / Validation、Problems Solved、Remaining Risks、Next Step；同时记确认来源、HEAD/Commit State、Next Entry/Gate 与恢复资料。只写事实结果，区分本次测试与历史证据，不堆调试过程 |
| `DECISIONS` | 仅有新的长期架构决策、接口契约、技术策略或重要取舍时更新；沿用统一格式/稳定 ID，不记录普通实现细节、临时方案，不重复已有决策 |
| `DOCUMENT_INDEX` | 仅重要文档新增、删除或职责明显变化时更新；不因完成事件自动重写 |

技术证据仍按既有 `records/` 流程保存，按实际影响更新项目计划/索引；模板见 `.agent/CHANGELOG_AGENT.md`。输出简短 **Phase Completion Report**：Completed Phase、State Updated、Validation Result、Remaining Risks、Next Phase。核对完成/确认/提交/下一阶段状态一致后停下；除非用户明确要求，不 commit、不开始下一 Phase。

[完成模板](../../../.agent/CHANGELOG_AGENT.md#phase-completion-template) · [重开后的补充完成](../phase-reopen/README.md) · [状态分工](../../state/README.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
