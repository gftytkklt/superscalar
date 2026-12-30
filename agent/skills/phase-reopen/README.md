---
name: phase-reopen
description: 刚完成的阶段出现范围内问题时重开核验。下一阶段已启动或需求越界时不自动重开。
---

# 重开阶段

- **触发** 刚完成阶段的范围内发现新问题。
- **输入** 原完成记录、问题与范围、下一阶段启动状态。
- **交付** 重开检查点和待办，或未满足条件。

## Phase Reopen

用于刚完成 Phase 在 review、验证、讨论或进一步检查中发现范围内问题后的重新打开。

1. 先执行 State Consistency Guard；必须同时满足：目标 Phase 已执行 Phase Completion、下一 Phase 尚未执行 Phase Start、新问题属于该已完成 Phase 的目标/实现/验收范围。不满足或无法确认时，报告状态与未满足条件并等待确认，不自动 Reopen；冲突按 Guard 处理。
2. 将 `CURRENT_STATE` 的 Active Execution Context 恢复到目标 Phase，只保留恢复任务 ID、目标、基线、授权和停点。
3. `TASK_QUEUE` 记录重开原因、原快照、工作文件和最后有效动作。相关任务转 REWORK，明确授权后经 IN_PROGRESS 重新验收。下一 Phase 仍未开始，其任务保持 PLANNED，不得启动。本轮新增修改仍归属于 reopened Phase。
4. 保留原 `CHANGELOG_AGENT` Phase Completion Snapshot，不删除、覆盖或改写。只读取问题相关代码、文档和必要状态，不重新规划 Milestone 或默认全仓扫描；Reopen 本身不产生 Decision，仅实际形成长期决策时更新 `DECISIONS`。
5. 补充修改完成后必须再次执行 Phase Completion，不能用旧快照代替本轮验收：队列按新证据登记补充完成，恢复入口指向下一门槛；在 `CHANGELOG_AGENT` 追加 **Supplemental / Reopened Phase Completion** 记录，引用原完成记录，说明 reopen 原因、补充修改、验证结果及剩余风险，保留第一次 Completion 历史。
6. 重新完成后仍须满足既有用户确认、commit 和下一 Phase 执行授权门槛；原确认/commit 不自动覆盖本轮新增修改。

补改后返回[阶段完成](../phase-completion/README.md)，使用补充快照。

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
