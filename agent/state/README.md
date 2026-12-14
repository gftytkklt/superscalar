# 状态文件与持久化

## Agent 状态架构（Schema Version: 2）

[根规则](../../AGENTS.md)定义状态和证据的优先级。下表区分稳定行为与本地六份状态文件。

### Architecture Principle — 状态文件职责

| 文件 | 唯一主要职责 |
|---|---|
| `AGENTS.md` | Stable behavior：稳定行为、生命周期协议、状态管理规则 |
| `.agent/PROJECT_CONTEXT.md` | Project knowledge：长期项目背景、架构与核心知识 |
| `.agent/CURRENT_STATE.md` | Current execution state：当前执行检查点与 Active Execution Context |
| `.agent/TASK_QUEUE.md` | Future work：Milestone → Phase → Task 的未来工作、依赖与入口 |
| `.agent/CHANGELOG_AGENT.md` | Historical completion：已完成 Phase / Milestone 的历史快照 |
| `.agent/DECISIONS.md` | Durable technical rationale：具有长期影响的架构/技术决策及理由 |
| `.agent/DOCUMENT_INDEX.md` | Document navigation：重要文档索引与用途 |

同一信息以职责文件为主，其他文件仅保留必要摘要或链接，避免重复保存同一内容。任务专用约束写入对应计划/流程，并列入 TASK_QUEUE 的必读入口；任务开始、恢复或收尾时按需读取。移动规则须同步现行引用与状态入口，历史记录保留原事实并补迁移指向，不能因迁移丢失验收或门槛。保留现有文件、稳定 ID 和历史路径；协议升级不要求重写历史或重建快照。

根 [AGENTS.md](../../AGENTS.md) 负责执行约束和协议入口，具体步骤按[操作目录](../README.md)读取。

### State Persistence Policy

- 优先在语义边界持久化：Phase Completion、Milestone Handoff、长期架构决策、必须跨 Session 保存的重要问题解决结果；写入对应职责文件，不为每类边界都创建完成快照。
- 不在每次代码编辑/测试后更新 `.agent`；短暂尝试、失败命令和临时推理留在 Session。压缩本身不触发完整 Handoff。
- 中断前确有未完成动作需要保存时，可更新 Active Execution Context 的最后完成动作、工作文件、Next Action、进程/输出路径、授权与停点；只写检查点，不把启动中的操作记为完成。
- `.agent/` 为 git 忽略的本地资料。长期冷启动/交接须携带本地记录、工作区外资产或可复现配方；commit 不等于备份这些资料。未经授权不改跟踪规则、不上传。
- Agent 管理维护不占用或推进业务 Milestone/Phase；协议迁移不回填或重复已完成事件。

## 定向读取

先看 [CURRENT_STATE 页首和 Active Execution Context](../../.agent/CURRENT_STATE.md#active-execution-context)，按 Next Action 读取 [TASK_QUEUE](../../.agent/TASK_QUEUE.md) 对应锚点及其必读材料。旧检查点按日期或 ID 定位，旧条目里的 Next 只对当时有效。

在仓库根目录可用下列只读命令。第一条读到现行检查点结束，第二条定位队列中的稳定锚点。再打开对应条目，按 [Guard](../../AGENTS.md#state-consistency-guard--状态读取与转换前检查) 核对现场。更新现行状态时把执行检查点放在结束标记之前。

```bash
sed '/^<!-- end-active-context -->$/q' .agent/CURRENT_STATE.md
grep -n '^<a id=' .agent/TASK_QUEUE.md
```

- 对照长期知识或分工时查 [PROJECT_CONTEXT](../../.agent/PROJECT_CONTEXT.md)，追溯取舍查 [DECISIONS](../../.agent/DECISIONS.md)。
- 查快照、回执或模板用 [CHANGELOG_AGENT](../../.agent/CHANGELOG_AGENT.md)，查文档用途用 [DOCUMENT_INDEX](../../.agent/DOCUMENT_INDEX.md)。
- 多人协作时只由协调者维护共享状态，分片结果按[协作流程](../skills/collaboration/README.md)回报。单人执行时沿用同一套文件。

仅有 Git 副本时，先按[状态检查](../../AGENTS.md#state-consistency-guard--状态读取与转换前检查)找回本地材料。缺失的权限、审批、验收或提交记录不能由模板或他人的回报补全。
