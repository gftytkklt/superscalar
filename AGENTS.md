# AGENTS.md — 全局工作规则

适用于全工作区。遵守[工作流政策](npc/verif/docs/WORKFLOW_POLICY.md)。[工程地图与构建](README.md#使用) · [验证环境](npc/verif/README.md) · [独立新核](npc/ooo/README.md)。运行前核查副作用，整机 `sim` 等会触发课程自动提交。

<a id="agent-状态架构schema-version-2"></a>
<a id="agent-lifecycle-protocol"></a>
<a id="architecture-principle--状态文件职责"></a>
<a id="state-persistence-policy"></a>

## 接管与权限

1. 以用户最新明确指令为准。依次核对本轮上下文 → [CURRENT_STATE](.agent/CURRENT_STATE.md#active-execution-context) 至 `end-active-context` → 按检出分支（未知时只查 `git branch --show-current`）读取 [TASK_QUEUE](.agent/TASK_QUEUE.md) 指定条目 → Git 分支、HEAD、暂存、未提交及未跟踪差异。只读相关计划和证据。队列独管任务状态和依赖，范围与验收查原计划，事实查源码、产物和记录。
2. 执行[一致性检查](agent/state/README.md#guard)。缺证记 Unknown，无法解释的冲突暂停转换并报告 **State Consistency Conflict**。保留他人改动、本地忽略资料和稳定 ID，不擅改跟踪规则或上传。管理维护不推进业务。
3. 先计划，复用已有计划。范围明确则同轮实施、验证、复核、集成、留档。一次一个阶段，默认一个单元。阶段结束报告结论、改动、验证、限制及下一阶段，等待用户确认、实际 commit 和下阶段授权。安装、系统改动或真实人工取舍立即停下。
4. 协调者独写共享状态、索引与正式记录。结果写入 [records](npc/verif/records/README.md) 并更新相应索引。技术验收、用户确认、提交和继续授权分开核实。默认由用户提交，禁止擅自提交、推送、发布或部署。

<a id="state-consistency-guard--状态读取与转换前检查"></a>
<a id="每轮执行与提交收尾"></a>
<a id="minimal-lifecycle-commands"></a>
<a id="project-resume"></a>
<a id="context-recovery--context-compressed-处理"></a>
<a id="task-resume"></a>
<a id="继续--已批准主线的一个工作单元"></a>
<a id="phase-start"></a>
<a id="phase-completion--正式持久化边界"></a>
<a id="phase-reopen"></a>
<a id="milestone-handoff--最高级持久化边界"></a>

## 操作入口

按[操作目录](agent/README.md)和[短指令](agent/README.md#commands)选读 `agent/skills/<name>/README.md`。每轮沿用[收尾规则](agent/skills/turn/README.md)。状态/总结只读，继续只处理唯一已授权入口，尊重暂停。提交仅限已报告批次，提交后回执、给会话建议和依据并停止。
