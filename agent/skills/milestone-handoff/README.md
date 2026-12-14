# 里程碑交接

- **触发** 用户要求交接或里程碑到达独立总体验收边界。
- **输入** 计划、各阶段快照、总体验收、延期依据和最终资产。
- **交付** 里程碑交接报告、总快照和下一里程碑门槛。

## Milestone Handoff — 最高级持久化边界

1. 用 `Mx` 定位既有计划和队列，核对所有必要 Phase、独立的 Milestone 总体验收及获准延期/排除项，执行 Guard。证据不全不能标记 Completed。
2. `CURRENT_STATE` 标记 Milestone Completed，记录最终状态、最后执行结果及下一 Milestone 入口/启动条件；`TASK_QUEUE` 清理该 Milestone 完成任务，保留必要摘要/快照链接、延期项及归属，将下一 Milestone 设为未来入口。
3. `CHANGELOG_AGENT` 追加 **Milestone Completion Snapshot**（沿用 Milestone Handoff 模板/锚点）：Goal、Completed Phases、Major Changes、Validation / Tests、Important Findings、Remaining Risks、Next Milestone Entry；包含最终配置/产物路径与哈希、关联决策、分支/HEAD/提交状态、恢复材料。
4. 确认长期决策已录入 `DECISIONS`，不重复记录；`PROJECT_CONTEXT` 只同步确已变化的稳定事实；`DOCUMENT_INDEX` 仅实际文档结构/职责变化时更新。保留历史路径。
5. 输出 **Milestone Handoff Report** 后停下，除非用户明确要求，不 commit、不自动开始下一 Milestone。

[交接模板](../../../.agent/CHANGELOG_AGENT.md#milestone-handoff-template) · [状态分工](../../state/README.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
