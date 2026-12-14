# 启动阶段

- **触发** 已有计划的阶段收到启动指令。
- **输入** 阶段 ID、队列、对应计划、上一阶段完成记录、确认和提交证据。
- **交付** 活动检查点、队列状态及原阶段的执行边界。

## Phase Start

1. 用 `Mx-Py` 定位 `TASK_QUEUE` 的目标 Phase、Goal、Tasks、依赖和相关计划；队列是摘要时沿链接补齐该 Phase 的验收与停点，不重新规划整个 Milestone。
2. 核对上一 Phase 已完成、获用户确认且已 commit，以及目标 Phase 的执行授权。提前进入或豁免必须有用户明确指令，并记录原因/来源；不能仅凭 Next 放行。
3. 边界和门槛满足后，按需读取知识与代码，更新 `CURRENT_STATE` 的 Milestone、Phase、Current Objective、Last Completed Action、Current Working Files、Next Action、Blocked By，并同步队列活动状态；无阻塞写无。
4. 只执行已规划的本 Phase，按其验收和停点结束。

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
