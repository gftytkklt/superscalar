# AGENTS.md — 全局工作规则

本工作区（ysyx-workbench）内的开发/验证/文档任务**一律遵守** [`npc/verif/docs/WORKFLOW_POLICY.md`](npc/verif/docs/WORKFLOW_POLICY.md)：

1. **计划先行，明确后直接执行**：新任务先形成必要的《整体计划文档》（目标、范围、阶段、交付物、
   验收、结束节点及人工决策/安装标识）；既有任务复用原计划。范围、方案、验收已明确且无需用户裁决时，
   同轮直接执行，不另设仅计划/准备/等待再次下令的回合；真实未决项经用户裁决后再继续。
2. **一次只做一个阶段，每阶段停下来**：阶段完成后向用户报告"本阶段结论/改动/验证 + 下一阶段内容"，
   **用户确认无误并 commit 后**才开始下一阶段。
3. **人工确认 / 软件安装即停**：凡涉及 `sudo`/`apt`/`pip` 等软件安装或系统级改动、以及任何需要
   人工决策/知情的取舍，**立即停下由用户操作/拍板**，用户完成后再继续。
4. **不擅自 commit、不擅自安装**；默认由用户 commit。
5. **每阶段留档**：结果写入 `npc/verif/records/` 并更新记录索引。

## Agent 状态架构（Schema Version: 2）

`.agent/` 是模型无关的镜像、恢复与导航层。技术事实以项目代码、活跃计划及 `npc/verif/records/` 证据为准；阶段范围、验收与任务专用规则沿 `CURRENT_STATE` → `TASK_QUEUE` 定位对应任务的权威计划/流程，不在全局规则固定某一业务计划。用户最新明确指令优先于旧状态文字；记录其来源，不能从文件存在、测试通过或 context compression 自行推定阶段获批。

<a id="architecture-principle--状态文件职责"></a>
<a id="state-persistence-policy"></a>

按[状态文件职责与持久化规则](agent/state/README.md)读写。接管时读 [CURRENT_STATE](.agent/CURRENT_STATE.md#active-execution-context) 至 `end-active-context`，再沿指针读取 [TASK_QUEUE](.agent/TASK_QUEUE.md) 对应条目。Agent 管理维护不推进业务阶段。保留历史路径与稳定 ID，未经授权不改变跟踪规则、不上传本地资料。

## Agent Lifecycle Protocol

以下协议细化 `WORKFLOW_POLICY.md`：新工作仍须计划先行；已规划任务的恢复、开始与完成使用本节入口，不因生命周期操作重新立项、重规划 Milestone 或全仓扫描。所有生命周期操作前先执行下述 Guard，并遵守完成/批准/提交门槛和持久化规则。

### State Consistency Guard — 状态读取与转换前检查

1. 轻量核对顺序：当前 Session 明确上下文 → `CURRENT_STATE`（优先 Active Execution Context）→ `TASK_QUEUE` → 当前 Git/working tree。其他 `.agent` 文档、相关代码与产物仅在需要时读取；不默认全仓扫描或重跑已验收测试。
2. `Completed`、用户确认和 commit 分开记录；未提交可以 Completed，`Next` 仅是队列入口。Milestone 完成须独立核对总体验收，不能从单个 Phase 或压缩恢复推定。
3. 若用户声明、Session、状态文件或工作区存在无法由当前明确上下文解释的冲突，暂停生命周期转换，输出 **State Consistency Conflict**：用户声明状态、`.agent` 记录状态、当前工作区状态、冲突位置、建议确认事项。不能猜测或自动覆盖任何一方；能由明确上下文解释时，说明依据再继续。
4. 缺失资料按导航入口定向找回；不能证明的验收/批准/提交写 Unknown，说明影响下一动作的缺失信息，不能以扩大探索代替澄清。
5. 重复调用须先核对已有结果。同一 Phase/Milestone 的完成快照已存在且无新事实时，复用记录并简短报告，不重复归档。部分完成只补缺失步骤；新确认、提交或更正用引用原 ID/锚点的补充记录，不重写原快照。

### 每轮执行与提交收尾

每轮遵守[执行与收尾全文](agent/skills/turn/README.md)。用户示意“提交”只确认已报告范围并授权本批提交。提交前核对已有收尾，提交后按第 6 条给出会话建议和依据，停止。不得据此 push 或进入下一单元。

<a id="minimal-lifecycle-commands"></a>

### 操作入口

按事件查阅[操作目录](agent/README.md)及[原短指令](agent/README.md#commands)。执行前读取对应模块及任务专用计划，步骤和停点与本文件一同适用。

- <a id="project-resume"></a><a id="context-recovery--context-compressed-处理"></a><a id="task-resume"></a>[Project Resume、Context Recovery、Task Resume](agent/skills/resume/README.md) 分别处理接管、压缩和中断，质量受影响时执行工作流 §6。
- <a id="继续--已批准主线的一个工作单元"></a>[“继续”](agent/skills/continue/README.md) 先接管，只执行已授权主线唯一入口的一个单元。“继续”“落档”不授权提交或推送。
- <a id="phase-start"></a><a id="phase-completion--正式持久化边界"></a><a id="phase-reopen"></a>[Phase Start](agent/skills/phase-start/README.md) · [Phase Completion](agent/skills/phase-completion/README.md) · [Phase Reopen](agent/skills/phase-reopen/README.md)
- <a id="milestone-handoff--最高级持久化边界"></a>[Milestone Handoff](agent/skills/milestone-handoff/README.md) 需独立总体验收。
- [多 agent 协作](agent/skills/collaboration/README.md) 仅拆分同一已授权单元。协调者独写共享状态、索引和正式记录，执行者限分派范围，复核者默认只读。所有角色继承原权限与停点。

文档入口链：根 `README.md` → `npc/README.md` → `npc/verif/README.md` → `npc/verif/docs/PROJECT_OVERVIEW.md`。

> 改动最小、可回滚、不引入无关改动。
