# Agent 操作目录

[全局规则与 Guard](../AGENTS.md) · [工作流政策](../npc/verif/docs/WORKFLOW_POLICY.md) · [状态职责与持久化](state/README.md) · [工程入口](../README.md)

从根规则进入。核对当前交互主线和授权后，按触发条件读对应模块。各模块共用原计划、队列和证据，目录顺序不代表执行顺序。

本地资料沿用原忽略策略。仅有 Git 副本时，请先按[状态职责与持久化](state/README.md)核对与任务有关的本地状态、政策和证据。缺失信息按 Guard 处理。

## 常用操作

默认按接管 → 规划 → 实施与自验 → 复核 → 集成 → 留档 → 停点执行。已有计划、验收或快照按 ID 复用。下表和短指令表合为一份技能注册表，按事件选读。

| 何时使用 | 入口 | 产出或停点 |
|---|---|---|
| 新目标、调整依赖或验收范围 | [规划与变更](skills/plan-change/README.md) | 任务卡、阻塞条件和状态转换 |
| 实施、验证、返工、集成 | [执行与验证](skills/execute-verify/README.md) | 按原判据核实正反例，区分失败、缺测和失效 |
| 每轮执行、补改、用户示意提交 | [每轮执行与提交收尾](skills/turn/README.md) | 报告、授权范围内的回执与会话建议 |
| 同一单元多人协作 | [多 agent 协作](skills/collaboration/README.md) | 派发单、回报单、集成单 |
| 文档清点、迁移、索引复核 | [文档资产整理](skills/document-maintenance/README.md) | 对照清单与终检 |
| 历史复测或实验清理 | [复测与临时文件清理](skills/retest/README.md) | 复现资料与清理范围 |
| NPC 整机、裸核、调试 | [仿真与验证命令](skills/simulation/README.md) | 按原判据取证，先核对 Git 副作用 |

<a id="commands"></a>
## Minimal Lifecycle Commands

| 操作 | 用户短指令 |
|---|---|
| [继续当前交互主线](skills/continue/README.md) | `继续`（按上述规则恢复并执行唯一入口的一个工作单元） |
| [Project Resume](skills/resume/README.md#project-resume) | `接管当前项目。执行 Project Resume。` |
| [Phase Start](skills/phase-start/README.md) | `开始 Mx-Py。执行 Phase Start。` |
| [Phase Completion（未提交）](skills/phase-completion/README.md) | `Mx-Py 已完成，修改尚未 commit。执行 Phase Completion。` |
| [Phase Completion（已提交）](skills/phase-completion/README.md) | `Mx-Py 已完成并已 commit。执行 Phase Completion。` |
| [Phase Reopen](skills/phase-reopen/README.md) | `重新打开 Mx-Py。执行 Phase Reopen。` |
| [Phase Completion（重新完成）](skills/phase-completion/README.md) | `Mx-Py 补充修改已完成。执行 Phase Completion。` |
| [Context Recovery](skills/resume/README.md#context-recovery--context-compressed-处理) | `执行 Context Recovery，然后继续当前 Phase。` |
| [Task Resume](skills/resume/README.md#task-resume) | `执行 Task Resume，从最近有效状态继续。` |
| [Milestone Handoff](skills/milestone-handoff/README.md) | `Mx 已完成。执行 Milestone Handoff。不要开始下一 Milestone。` |
| [只读报告](skills/resume/README.md#project-resume) | `状态` / `总结`，核实后仅报告，不落档或开工 |
| [收尾](skills/turn/README.md) | `落档` 只补必要留档，`提交` 仅确认和授权本批已报告改动 |

这些指令只触发协议事件，所需范围/验收从当前状态与已有计划定位，不要求用户重述规则；不能跳过 Guard、提交门槛或用户停点。

压缩后仍清楚当前目标时直接续作。上下文长度已影响质量时执行[工作流 §6 交接](skills/resume/README.md#quality-stop)。

## 专项流程

从 [CURRENT_STATE](../.agent/CURRENT_STATE.md) 的 Next Action 找到 [TASK_QUEUE](../.agent/TASK_QUEUE.md) 中对应的必读入口。下列链接仅用于检索，不激活任务。

| 主题 | 原有材料 |
|---|---|
| 独立乱序核 | [定义与验收](../npc/verif/docs/ooo/README.md) · [接口与复现](../npc/ooo/README.md) · [证据索引](../npc/verif/records/process/README.md) |
| 运行、验证和调试 | [运行速查](../npc/verif/docs/RUN_GUIDE.md) · [验证体系](../npc/verif/docs/VERIF_TESTS.md) · [调试方法](../npc/verif/docs/DEBUG_WORKFLOW.md) · [技术目录](../npc/verif/README.md) |
| Linux | [双端启动计划](../npc/verif/docs/LINUX_PLAN.md) · [M2 分工与审查](../npc/verif/docs/LINUX_M2_PLAN.md) |
| 系统栈审阅、修复 | [CCR 计划](../npc/verif/docs/CODE_CORRECTNESS_REVIEW_PLAN.md) · [CRP 批次、验证与证据](../npc/verif/records/process/code_correctness_review/workflow/README.md) |
| NPC 与 Linux 前置审阅 | [原提示词](../npc/verif/records/process/NPC_MAINLINE_REVIEW_PROMPTS.md) · [NCR](../npc/verif/docs/NPC_CORRECTNESS_REVIEW_PLAN.md) · [LPR](../npc/verif/docs/LINUX_PREREQUISITE_REVIEW_PLAN.md) |

## 维护约定

只维护 `agent/skills/<name>/README.md`。以 YAML 的 `name`（同目录名）、`description` 声明用途，正文给触发与排除、输入、交付、步骤、边界、验收和异常处理，登记本页并回链。根入口显式加载，沿用 Git 跟踪的 README 文件名。当前工作区 `.agents/` 只读，`SKILL.md` 被忽略，不能依赖客户端自动发现。保留旧路径和锚点，专项命令、计划及证据从项目原件引用。
