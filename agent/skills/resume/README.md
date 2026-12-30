---
name: resume
description: 接管、压缩后目标不清或中断时恢复基线与权限。目标清楚的压缩不触发重建或归档。
---

# 接管、压缩恢复与中断续作

- **触发** 新会话接管、上下文不确定、任务中断，或会话长度已影响质量。
- **输入** 当前 Session、[执行检查点](../../../.agent/CURRENT_STATE.md)、[队列](../../../.agent/TASK_QUEUE.md)、Git 与必要证据。
- **交付** 按触发原因恢复原停点，保留授权边界。

选择对应情形。压缩、中断和质量风险的处理条件各自独立。

## Project Resume

用于新 Session 接管：先读 `AGENTS.md` → `CURRENT_STATE` → `TASK_QUEUE`，执行 Guard；按当前任务需要读取 `PROJECT_CONTEXT`、`DECISIONS`、`DOCUMENT_INDEX` 与 `CHANGELOG_AGENT` 的相关部分，不强制读全六件。

恢复 Current Milestone、Current Phase、Current Objective、Last Completed Action、Next Action、Known Risks / Blockers；只读取继续任务必需的代码/文档。若用户说“状态”或“总结”，只报告已核事实、授权、阻塞及下一动作，直接结束，禁止写入、启动验证或推进工作。通常接管只读，不修改 `.agent`。输出简短 **Project Resume Report**，随后按已有明确授权继续；无待执行授权则等待。

## Context Recovery — context compressed 处理

context compression 本身不触发恢复、Completion 或 Handoff。若 Milestone、Phase、Current Objective、Next Action 仍清楚，直接遵循原授权与停点继续。

不确定时先读 `CURRENT_STATE`、`TASK_QUEUE`，结合保留的 Session 执行 Guard；必要时才读其他 `.agent` 或任务相关资料，恢复目标与下一动作。信息足够则从该动作继续（已完成 Phase 仍遵循等待门槛）；不足则说明缺失/冲突，不大规模探索。

恢复本身不写 CHANGELOG、不制造 Decision、不修改历史。压缩不要求再次确认或开启新会话。`WORKFLOW_POLICY.md` §6 只在上下文确实影响任务质量时触发其风险交接/停点；这种续作交接也不等于 Phase Completion 或 Milestone Handoff。

## Task Resume

用于 usage limit、Agent interruption、IDE restart、temporary failure 或用户暂停后的续作。执行 Guard，核对已完成操作、已改文件、已跑测试、未完成步骤与 Next Action；Session 足够时直接从中断处继续，否则结合 `CURRENT_STATE`、`TASK_QUEUE` 与 working tree 定向恢复。

中断不扩大原授权。用户主动暂停时须先核实解除指令。比较任务 ID、派发版本、输入哈希及现场差异，丢弃失效的验收推断。重试写入、commit 或长任务前先检查是否已生效、进程是否仍在运行；部分完成只补缺失部分，不从头执行原 Prompt。Task Resume 本身不生成完成快照。

<a id="quality-stop"></a>
## 6. 上下文长度管理与交接（2026-09-22 新增）
当会话上下文长度开始影响任务质量时（典型信号：长调试/大量日志与波形输出、反复引用早期结论、
易混淆历史证据），**必须停下来**，按以下顺序处理，而不是在重上下文中仓促改动核心 RTL：
1. **总结进度**：当前结论、已改动文件、未完成项、下一步；
2. **校对文档**：确认记录/台账/索引与事实一致（可冷启动复现）；
3. **更新现有恢复入口**：`CURRENT_STATE` 只保留恢复指针、授权和阻塞，
   `TASK_QUEUE` 补齐任务工作文件、进程/产物、最后有效动作、验收证据和停点。仅确有额外复杂信息时补充续作说明，不要求每批新建Prompt；
4. **提醒用户开启新对话**并把该流程本身固化为惯例（本轮已写入本节）；
5. 交接前**不开始**需要多轮迭代的高风险改动（如核 RTL 时序修复）。

[继续一个单元](../continue/README.md) · [工作流 §6](../../../npc/verif/docs/WORKFLOW_POLICY.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
