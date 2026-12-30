---
name: milestone-handoff
description: 里程碑独立总验收与交接。仅有单阶段完成或压缩事件时不触发。
---

# 里程碑交接

- **触发** 用户要求交接或里程碑到达独立总体验收边界。
- **输入** 计划、各阶段快照、总体验收、延期依据和最终资产。
- **交付** 里程碑交接报告、总快照和下一里程碑门槛。

## Milestone Handoff — 最高级持久化边界

1. 用 `Mx` 定位既有计划和队列，核对所有必要 Phase、独立的 Milestone 总体验收及获准延期/排除项，执行 Guard。证据不全不能标记 Completed。
2. `TASK_QUEUE` 记录里程碑完成及总验收，保留已关闭任务的必要 ID、快照链接、延期归属及未来依赖。`CURRENT_STATE` 仅指向交接门槛，不启动下一里程碑。
3. `CHANGELOG_AGENT` 追加 **Milestone Completion Snapshot**（沿用 Milestone Handoff 模板/锚点）：Goal、Completed Phases、Major Changes、Validation / Tests、Important Findings、Remaining Risks、Next Milestone Entry；包含最终配置/产物路径与哈希、关联决策、分支/HEAD/提交状态、恢复材料。
4. 确认长期决策已录入 `DECISIONS`，不重复记录；稳定工程事实更新在对应文档。仅在路径或职责变化时给 `PROJECT_CONTEXT` 与 `DOCUMENT_INDEX` 补充导航。保留历史路径。
5. 输出 **Milestone Handoff Report** 后停下，除非用户明确要求，不 commit、不自动开始下一 Milestone。

[交接模板](../../../.agent/CHANGELOG_AGENT.md#milestone-handoff-template) · [状态分工](../../state/README.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
