# AG-20261230 · Agent 工作流迁移与核验

## 整体计划

2026-12-30 用户附件《重构当前项目的 Agent 工程架构与开发工作流》授权本次单阶段治理。基线为根仓 `ooo@f427d4b18a5e3ded8db43bdba0d6b7b90d974a4b` 加未提交 P4 工作区，沿用[前次整理](../agent-architecture-20261214/README.md)的路径和短指令。依赖本地状态、任务计划和证据，先只读核实，再由协调者串行迁移，最后集成、独立演练和留档。

- 交付根入口、技能目录与状态契约、任务队列和原件、工程导航、迁移对照与可复验结果。只改文档治理及其检查，保留源码、运行环境、历史证据、忽略规则和已有差异。不推进业务，不安装，不暂存、提交、推送或部署。
- 验收要求为原件指纹和旧入口可追溯，任务、依赖和停点无歧义，受影响链接、技能、正反例和冷热接续通过，原有 Git 差异可逐项对账。历史副本的断链按增量核查，禁止篡改原报告。无已知安装或待决治理方案。遇实际授权冲突或安装即停。
- 完成本单元后报告并停，等待本批反馈。原核与新核权限分别保留。

## 盘点与迁移对照

根 `AGENTS.md` 是唯一工作区规则入口。原历史提示词、日期快照与已结档计划继续按原路径查证。受影响范围覆盖根、Agent 与 NPC 的工程导航和本地状态。没有重排源码、生成物、工艺库或运行目录。

| 原内容与问题 | 现行归属与兼容方式 |
|---|---|
| 根规则 54 行，混有详细检查步骤 | [AGENTS](../../../../../AGENTS.md) 保留权限与操作入口。[状态职责](../../../../../agent/state/README.md#guard)负责 Guard 和持久化。[原政策](../../../docs/WORKFLOW_POLICY.md)保留阶段、人工和安装停点，操作转到技能。 |
| 11 个操作模块，工程命令夹在技能内 | [注册表与原 10 条指令](../../../../../agent/README.md#commands)增加规划变更、执行验证，共 13 项。原路径与短指令保留。状态/总结只读，落档与提交分开。连续授权只在同阶段已批准范围生效。 |
| 仿真模块兼作使用手册 | 4 段命令原样移到[工程指南](../../../docs/simulation/README.md)，旧技能锚点逐项跳转。需求与计划仍在 [docs](../../../docs/ooo/README.md)，原核架构和新核接口分别查 [NPC](../../../../README.md) 和 [OOO](../../../../ooo/README.md)。运行判据查[验证文档](../../../docs/VERIF_TESTS.md)，证据查[过程索引](../README.md)。 |
| CURRENT_STATE 2051 行，混有旧任务和多处 Next | [冷启动](../../../../../.agent/CURRENT_STATE.md#active-execution-context)只读结束标记前 13 行，按实际分支取一个任务指针。41 个旧显式锚点在标记后跳转到[原件](../../../../../.agent/archive-20261229-CURRENT_STATE.md)。 |
| TASK_QUEUE 366 行，镜像与审批回执交错 | [任务队列](../../../../../.agent/TASK_QUEUE.md)独管任务状态与依赖。[旧队列原件](../../../../../.agent/archive-20261229-TASK_QUEUE.md)保留原文和原相对路径，17 个旧显式锚点仍可用。两份原件同级按日期命名，不参与调度。 |
| 六件中重复的工程摘要、清单及决策 | [D33](../../../../../.agent/DECISIONS.md#d33)只记用户明确的工作规则。D25、U02–06 和原核五项建议不转为批准。[变更记录](../../../../../.agent/CHANGELOG_AGENT.md#ag-20261230)保留原快照。PROJECT_CONTEXT 与 DOCUMENT_INDEX 仅作长期背景和历史检索，新增工程条目归原分区。 |

**冲突核实。** `git branch -vv` 与提交链证明检出的是 `ooo`，`boot_linux@c2a5154` 单独保留。旧“当前主线”按原核日期解读。P3 基线 d63346e 和 P4 评审 f427d4b 分开。原核 [tb_main.cpp](../../../tb_main.cpp) 调用 signature.check，[div.sby](../../../formal/div.sby) 使用 Boolector，已纠正 NPC 索引。NCR/LPR 首轮报告入库不证明其结果确认。旧 REF 差异、CCR 缺源豁免、CRP 延期与移交、CLINT 未决均保留。治理不重判业务验收。

**跟踪与工具。** 本客户端 `.agents/` 不可写，根忽略规则覆盖 `SKILL.md`，而原 `agent/skills/*/README.md` 可跟踪。只用这一套，YAML 声明名称和描述，由根入口显式注册。临时将每个 README 以符号链接映射为同名目录下的 SKILL.md 供 `skill-creator/scripts/quick_validate.py` 检查，不在项目保留副本。验证了显式读取和格式，未声称客户端自动发现。普通 Git 副本缺少 `.agent/`、部分计划、政策、证据和依赖。仅在本工作树验证，未切换或同步其他分支。

## 现场及输入身份

- LOCAL 为 Ubuntu 24.04.5 x86_64，Git 2.43.0、Python 3.12.3、markdown-it-py 3.0.0、PyYAML 6.0.1。Make 4.3、G++ 与 RISC-V GCC 13.3.0、Verilator 5.050、Icarus 12.0、Yosys 0.33、SBY 0.68、DTC 1.7.0 仅探测版本。原核裸测需要本地 linker-soc.ld，独立新核复用部分原 RTL 与 P8 资产。整机和 NEMU 的部分目标会执行课程 Git 钩子，未调用。
- 根仓 `git submodule status` 为空。按 `find . -name .git -prune` 分别核对 17 个嵌套仓，12 个有原差异。独立 SoC 82d85c6c、rocket-chip e4572b08 等的 HEAD、状态文字与 tracked diff 指纹前后一致。另查 `git -C npc/ysyxSoC submodule status --recursive`，两项 Berkeley 浮点子模块和 torture 未初始化。未读取全部未跟踪资产内容。未安装或更新依赖。
- 本机 yosys-sta 72495ad 的 iEDA 与 Nangate45 库文件存在。PATH 未发现独立 sta、dc_shell、icc_shell、pt_shell、fm_shell。SERVER、Windows、许可证、实板、部署、服务和签核均未验证。没有借用任何历史或本地结果作远端验收。
- 本轮只核实取指版[原始记录](../ooo-p4/fetch/README.md#复现)。在 `npc/ooo` 执行 `sha256sum -c build/p4/check-4ZCN2Fpo/source.sha256` 退出 0，19 项全匹配。重读 timing.log 有 11 个终态 rc=0。两份 IPC summary 各 26 项哈希匹配，各 8 组结果。新核窗口 4224 次退休，串行 8576 拍与连续 4480 拍。高延迟下边界和 OpenSBI 回退仍须分析。未运行构建、RTL/软件测试、Linux、综合或 STA。

<a id="checks"></a>
## 一致性核验

从工作区根执行。以下只读检查要求原本地状态和[历史缺口表](../system_review_20261212/checks/historical-link-gaps.tsv)。普通模式检查现行链接、技能、队列和分支指针。迁移模式另用本批基线，只适用于本次迁移现场。依赖缺失则保留未验，禁止据此推断通过。

```bash
audit=npc/verif/records/process/agent-20261230/check.py
python3 -B "$audit" --self-test
python3 -B "$audit" --migration
git diff --check
git diff --cached --quiet
git status --short --branch --untracked-files=all
git check-ignore -v --no-index .agent/CURRENT_STATE.md agent/skills/resume/SKILL.md \
  agent/skills/resume/README.md npc/verif/docs/WORKFLOW_POLICY.md npc/ooo/build
```

| 验收 | 观察与判定 |
|---|---|
| 盘点和入口 | [本地清单](inventory.tsv) 175 项，按原分区核对文件、归属、索引及 Git 分类。根 → NPC → verif → PROJECT_OVERVIEW 主链可达。工程静态计数为 33 个原核模块、15 份微测、12 份断言源、62 处 `$error`、4 个 sby 入口。 |
| 引用与锚点 | 立计划后迁移前 519 页、6902 处，迁移后 524 页、7106 处。变更与归档的 35 页共 1951 处。首次检查捕获旧“每轮执行与提交收尾”锚点缺失，已恢复。最终新增失效 0，变更文档失效 0。原件副本 153 处、RT 历史副本 354 处、F0085 图像 1 处仍缺，逐来源、目标、片段和出现次数与历史清单比对，不修改旧证据。 |
| 注册和接续 | 13 份元数据、目录与回链、10 条原短指令、20 个任务 ID 和依赖、两个分支入口、两原件 SHA-256 与 58 个旧显式锚点通过。4 个旧命令块逐字一致，8 段受影响 Bash 示例通过 `bash -n`。 |
| 可证伪性 | [检查器](check.py) 的有效样例通过，19 个内存反例全部拒绝，含错误状态、依赖缺失/循环、重复 ID、路由缺失/串线、未通过就关闭、技能缺描述、坏链接与越界。另用真实队列的内存副本将 ooo 指向 linux-next、将单宽取指标为 CLOSED 且 FAIL，两次均退出 1。原文件未改。 |
| 差异 | [本地基线](baseline.json) 保存初始清单与指纹。原 10 改、2 未跟踪逐项相符，两索引仅剔除本批独立插入段再比对。根仓原已跟踪非 Markdown 文件内容汇总哈希未变。最终 27 改、7 未跟踪中本批涉及 19 个已有文件和 5 个新文件，两份索引与原工作重叠，差异块分离。暂存为空，忽略规则未改。 |

[本地结果](validation.log)记录执行输出与退出码。日志中的临时辅助程序与格式验证链接仅用于本次比对，复验入口为上述检查器。链接扫描采用 CommonMark 和表格扩展，覆盖根和选定工程入口、agent、.agent、docs、records、verif/linux，排除 build、外部 URL、绝对路径、代码示例及裸文本。标题按常用 Markdown 片段规则与显式锚点解析。工程命令及主要路径另对照源码。检查器核对结构和本批输入，无法自动证明技术判据、用户授权或语义一致性，仍需复核原件。

## 接续与协作演练

- 实际分工为协调者独写，A 只读核查工程、嵌套依赖和检查器，B 只读核查原状态、权限与协作，C 不继承对话，按根规则接管。C 从 `ooo@f427d4b` 恢复到单宽取指，能区分历史仿真和 P4 验收、500 MHz 目标和仿真时基。“状态”只报告，“继续”保留用户暂停。按复核意见明确分支查询顺序、两索引差异分离和历史锚点边界。
- 纸面中断场景中，B 单元在运行且日志半写，重连先查版本、进程和输出，不重启、不签收。稳定后验证、复核、集成和留档。单次“继续”止于 B，已明确连续授权 B 与 C 且无单元停点时，复查依赖后才接续 C。
- 旧基线或已失效派发版本一律拒收，保留原证据并重验受影响部分。两人请求同一波形时隔离或串行，索引只交协调者写。只读者不能关单。必要负例误放行即使退出 0 仍为 FAIL，B 返工，依赖它的 C 停下。未实际制造并发写冲突或中断生产进程。

## 交付边界

单阶段治理按上述范围完成。用户确认与提交另计，未暂存、提交、推送或部署。下一动作是等待本批反馈。业务接续仍由[当前分支指针](../../../../../.agent/CURRENT_STATE.md#active-execution-context)决定。本次没有额外业务或跨阶段授权。
