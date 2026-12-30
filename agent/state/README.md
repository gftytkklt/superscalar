# 状态文件与持久化

[根规则](../../AGENTS.md) · [操作目录](../README.md) · [任务规划](../skills/plan-change/README.md)

<a id="agent-状态架构schema-version-2"></a>
<a id="定向读取"></a>
<a id="guard"></a>
## State Consistency Guard — 状态读取与转换前检查

按根入口顺序核对现场，每次转换前再检查受影响输入。可在仓库根目录定向读取，按指针选择段落。

```bash
sed '/^<!-- end-active-context -->$/q' .agent/CURRENT_STATE.md
git branch --show-current
grep -n '^<a id=' .agent/TASK_QUEUE.md
git status --short --branch --untracked-files=all
git rev-parse HEAD
git diff --stat
git diff --cached --stat
```

- 需要时核对嵌套仓、忽略资产、未跟踪输入哈希和运行中进程。已知差异要能归属。先找原始需求、有效裁决、代码、产物和当时证据，报告版本差异。用户新指令能解释旧文字时记录来源再继续。批准、验收和提交缺证写 Unknown，仅阻塞所依赖动作。
- 存在无法解释的冲突时暂停转换，按 **State Consistency Conflict** 列出用户声明与会话、状态文件、工作区、冲突位置和需确认事项。保留现场，不能自动覆盖。缺资料沿指针查回，禁止用无关扫描、模板、压缩摘要或重跑替代批准。
- 已有完成快照且无新事实，复用并简报。部分完成只补缺口。新确认、提交或更正引用原 ID/锚点追加。先核实动作是否已生效，勿重复提交、派发或重启长任务。Milestone 另查总体验收。

### Architecture Principle — 状态文件职责

沿用 Schema 2 的六个路径和旧快照格式。2026-12-30 起按[迁移记录](../../npc/verif/records/process/agent-20261230/README.md)收敛写入。

| 位置 | 何时写、写什么 |
|---|---|
| [CURRENT_STATE](../../.agent/CURRENT_STATE.md) | 冷启动只读此页首区块再跟随任务 ID。记录分支、目标、获准阶段、基线、边界、阻塞、立即动作及证据指针。一个检出分支一个入口，不复制状态表或累积日志。 |
| [TASK_QUEUE](../../.agent/TASK_QUEUE.md) | 唯一维护任务状态、依赖、任务卡和恢复步骤。阶段名、状态、授权、确认、Git 回执分栏或分别引用。任务计划定义验收，记录证明事实。 |
| [DECISIONS](../../.agent/DECISIONS.md) | 跨任务有效的决策及其来源、理由、适用范围与失效条件。建议留在计划，待决旧 ID 只作追溯。 |
| [CHANGELOG_AGENT](../../.agent/CHANGELOG_AGENT.md) | 重大交付、阶段/里程碑快照、回执、验证与遗留，按 ID 追加。原始证据归 [records](../../npc/verif/records/README.md)。 |
| [PROJECT_CONTEXT](../../.agent/PROJECT_CONTEXT.md) / [DOCUMENT_INDEX](../../.agent/DOCUMENT_INDEX.md) | 保留长期背景及历史查找路径。工程事实与新文档维护在[工程入口](../../README.md)对应专题和分区索引。只在职责或路径变化时补导航。 |

### State Persistence Policy

- 在任务交接、重要问题解决、阶段完成、里程碑交接或长期决策时更新涉及的文件。中断时保存任务 ID、最后有效步骤、脏文件、未完成项、进程/输出、派发版本、证据、授权和停点。临时探索不逐条落账，压缩本身不触发归档。
- 旧 Completed/Done 保留历史含义，不能机械升级为 ACCEPTED 或 CLOSED。旧 Active 表示已启动，Paused 保留暂停原因，Next 只是排序。任务迁移须依据原验收及记录逐项判断。旧锚点下的 Next 只对当时有效。
- 只由协调者写共享状态。独立治理与业务分开。保留原计划、稳定 ID、旧路径和历史快照，迁移须核对入链。归档原件按日期保存在同级，保持原相对路径，不参与调度。
- `.agent/`、部分政策、计划、证据、库与构建在本机被忽略。跨机器须经授权携带本地资料、依赖版本及复现配方。仅有 Git 副本时，先从现有指针找回缺失资料，不能证明下一动作获准时停下说明缺口。commit 不备份忽略资产。
