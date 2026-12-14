# 重开阶段

- **触发** 刚完成阶段的范围内发现新问题。
- **输入** 原完成记录、问题与范围、下一阶段启动状态。
- **交付** 重开检查点和待办，或未满足条件。

## Phase Reopen

用于刚完成 Phase 在 review、验证、讨论或进一步检查中发现范围内问题后的重新打开。

1. 先执行 State Consistency Guard；必须同时满足：目标 Phase 已执行 Phase Completion、下一 Phase 尚未执行 Phase Start、新问题属于该已完成 Phase 的目标/实现/验收范围。不满足或无法确认时，报告状态与未满足条件并等待确认，不自动 Reopen；冲突按 Guard 处理。
2. 将 `CURRENT_STATE` 的 Active Execution Context 恢复到目标 Phase，使用既有状态 `Active（Reopened / In Progress）`；记录 reopen 原因及原完成记录链接，更新 Current Objective、Current Working Files、Next Action 和必要的未完成项，保留真实的 Last Completed Action。
3. `TASK_QUEUE` 同步该 Phase 为 `Active（Reopened / In Progress）`，补入待修复任务；下一 Phase 保持 `Pending（Planned，未开始）`，不得启动。本轮新增修改仍归属于 reopened Phase。
4. 保留原 `CHANGELOG_AGENT` Phase Completion Snapshot，不删除、覆盖或改写。只读取问题相关代码、文档和必要状态，不重新规划 Milestone 或默认全仓扫描；Reopen 本身不产生 Decision，仅实际形成长期决策时更新 `DECISIONS`。
5. 补充修改完成后必须再次执行 Phase Completion，不能用旧快照代替本轮验收：`CURRENT_STATE` 与 `TASK_QUEUE` 恢复该 Phase 为 Completed，下一 Phase 恢复为 Next；在 `CHANGELOG_AGENT` 追加 **Supplemental / Reopened Phase Completion** 记录，引用原完成记录，说明 reopen 原因、补充修改、验证结果及剩余风险，保留第一次 Completion 历史。
6. 重新完成后仍须满足既有用户确认、commit 和下一 Phase 执行授权门槛；原确认/commit 不自动覆盖本轮新增修改。

补改后返回[阶段完成](../phase-completion/README.md)，使用补充快照。

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
