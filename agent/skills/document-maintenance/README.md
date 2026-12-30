---
name: document-maintenance
description: 文档迁移、结档或索引失真时核对原件与引用。普通接管不全库盘点。
---

# 文档资产整理

- **触发** 大任务结档、阶段性总结或索引失真。
- **输入** 文档分区、Git 清单、当前证据、历史引用及受影响的索引。
- **交付** 盘点、引用和口径核验、索引及留档。

下文沿用 [WORKFLOW_POLICY §7](../../../npc/verif/docs/WORKFLOW_POLICY.md) 原步骤。盘点命令从 `npc/verif/` 执行。下文 `docs/` 和 `records/` 以该目录为基准，涉及顶层入口和 Agent 模块时从仓库根目录核对。第 6 步仅在用户授权提交时执行，按[每轮执行与提交收尾](../turn/README.md)限定范围。

## 7. 文档资产整理 SOP（2026-09-23 固化；触发时机：大任务结档后/阶段性总结/发现索引失真时）

**目标**：活跃文档内容正确、总体覆盖全面、叙述结构化；整理动作本身可复现、可审计。

**固定步骤（按序执行，每步有产物）**：

1. **盘点（inventory）**：`ls docs/ docs/arch_opt/ records/process/ records/knowledge/` +
   `git ls-files` 对照——产出"现存文件 × 状态（活跃/历史/已结档/否决） × 索引是否收录"清单；
   发现无索引孤儿文件即补录。
2. **过期事实扫描（staleness pass）**：以最新一批 commit/记录为基准，grep 活跃文档中的
   **计数**（断言/测试数）、**口径**（f_max、r、PERF 开关、逐位基线）、**状态行**（🔶/📊 等）、
   **命令示例**（开关名是否仍存在）——不一致即改；历史记录文件（records/process/*）**不改写事实**，
   只允许追加"更正/v2"附记。
3. **索引同步**：三级索引联动——`records/process/README.md`（日志型行）、
   `records/knowledge/README.md`（经验型行 + 经验地图）、`docs/PROJECT_OVERVIEW.md` §3 阶段表
   /§4 文档索引；`verif/README.md` §5 文档区。新文档必须有索引行；结档文件状态列同步翻转。
4. **结构调整（最小扰动）**：已结档的阶段计划**保留原位**（引用链接完整性优先，不搬运——
   搬运会批量断链）；仅在索引中以"历史（已结档）"分组标注。确需移动时：先全库 grep 引用、
   逐条改链、再移动。
5. **一致性终检**：入口链走查（根 README → npc/README → verif/README → PROJECT_OVERVIEW 一路
   可达且无死链）；状态图例统一（✅/🔶/🔬/📊/❌/⏸/🧭）；数字交叉核对（同一事实在多处引用时
   以记录文件为准勘误活跃文档）。
6. **提交留档**：tracked 文件（各级 README、docs 部分白名单）单独一个"文档整理" commit；
   本地档（gitignore 区）改动在 commit message 中说明范围。

链接按源目录解析，计入标题和显式锚点。对比修改前后失效集合，改动范围内断链、重复状态源或新增缺失需返工。原始历史副本只登记差异，不改原件。可复用[治理检查与边界](../../../npc/verif/records/process/agent-20261230/README.md#checks)。

**整理中固化的判例**：① 指控协议违例/伙伴行为前必须源码佐证（S5 教训）；② 计数类数字
以 `grep` 实测为准而非记忆（B1 后断言计数勘误）；③ 口径变更（如 r）必须同步五处：
delayer/checker 实现口径、Makefile 开关、README/DEBUG_WORKFLOW 开关表、台账 §0、RUN_GUIDE 示例。

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
