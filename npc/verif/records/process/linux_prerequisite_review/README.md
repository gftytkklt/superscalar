# Linux主线实施前审阅（LPR）

2026-10-22（Asia/Shanghai）。**LPR-U1 Completed：整体依赖盘点与当前可执行静态审阅已落档；整体LPR Partial，结果确认Pending、commit Pending。** M2-P1仍Active，D-M2-1～5未裁决，P2～P6未Start；本轮没有实现、动态验收或设计批准。

## 本阶段结论

[整体计划](../../../docs/LINUX_PREREQUISITE_REVIEW_PLAN.md)沿现有权威计划建立审阅单元；已给LINUX_PLAN必要阶段、全部19个OPT、2项能力移交、6项CRP延期及M8/ChipLink条件项安排来源、证据、依赖、交付/验收与停点。事项去向已盘点，未来架构/代码深审仍待对应Phase细化，不称“Linux全部前置审阅已完成”。

当前实质审阅结论：

- EX_MEM请求接受、中间读响应、CPU侧写完成、流水交付、WB退休必须分别定义；WR_HIT不等于AXI B，同拍ready/valid可能是不同事务。用户草图仍是P1下一输入。
- A地址需在截断前核完整64位地址；已有cause0/mtval的32位载荷与A数据异常、未来Sv39高VA有不同边界；当前CPU侧没有RRESP/BRESP错误传播。均为待冻结的新能力契约，不否定D23已批窄范围。
- 当前源码/生成顶层能支持限定“ChipLink写通路未启用”，但未证明现有可执行模型配对或动态原子性。REF的store尝试、错位SC、trap/mret reservation行为与候选不自动一致。
- P2及后续证据必须处理原NCR判据/身份/formal观察缺口；沿原ID承接，不重复登记缺陷、不整体阻塞P1设计。
- M3原虚存验收依赖M4，LPR-D01给出分层或提前PTW两种方案，**未修改验收和阶段顺序**。F0031/F0071也可能在选定M3/M4 nanos负载时成为真实依赖，不能一律拖到M5。
- M5现配方仅NEMU，NPC专用DTB/地址图/交接与历史槽位重叠尚待处理。暂停/否决OPT、ChipLink及六CRP延期均只按真实需求触发，不自动重启。

## 交付与证据导航

| 文件 | 内容与边界 |
|---|---|
| [PREREQUISITES](PREREQUISITES.md) | 来源分母、M2的19项前置义务、历史/跨阶段保障、依赖排序；未来及条件分表由此统一导航 |
| [M2_STATIC_REVIEW](M2_STATIC_REVIEW.md) | 本轮限定源码实审、精确路径/当前行号、REF差异、平台边界、未来用户定向步骤 |
| [FUTURE_PHASES](FUTURE_PHASES.md) | M3～M7逐源需求、验收依赖、规范/测试名核对、未来操作步骤；23个阶段行及复用跨阶段行 |
| [OPT_CRP_CONDITIONS](OPT_CRP_CONDITIONS.md) | 全部OPT-01～19，D-CL-1～3、M8条件、F0031/F0071与六延期的真实依赖/触发 |
| [DECISIONS_AND_EVIDENCE](DECISIONS_AND_EVIDENCE.md) | D-M2及LPR-D01～07的事实/缺口/备选/推荐/具体问题、E01～09缺证与判据；推荐不等于批准 |
| [DELIVERY_CHECKLIST](DELIVERY_CHECKLIST.md) | M2每Phase及M3～M7/条件项逐阶段落档、验收、责任和确认/commit停点 |
| [u1/baseline.json](u1/baseline.json) / [u1/validation.json](u1/validation.json) | 输入身份、初始Git/嵌套状态；本轮文档/链接/原增量保护与范围终检 |
| [u1/artifact-manifest.json](u1/artifact-manifest.json) | 本轮文档与终检文件hash；仅本地身份清单，不等于备份 |

## 恢复与State Consistency Guard

本轮授权来源为用户明确要求读取NPC_MAINLINE_REVIEW_PROMPTS并执行通用约束和提示词B，完成依赖、证据、裁决、落档清单及当前可执行审阅单元；明确不得代批设计或推进实现。先读AGENTS→CURRENT_STATE Active Execution Context→TASK_QUEUE#linux-next→Git，再定向读计划/记录/源码。可执行静态核实与文档已同轮完成，没有另设等待再次执行的准备阶段。

- 业务M1已Completed/确认/提交；CRP既有范围关闭提交65edf6c；M2 v0.2已确认、P1设计Active，完成/结果确认/提交均未达成。NCR-U1独立Completed但整体Partial，结果确认/commit Pending。
- 初始root分支boot_linux，HEAD `65edf6ce7b16cff8acd478bee0e564db6177d8be`，5份README已有修改及NCR目录未跟踪，index为空；与当前NCR检查点相符。新用户授权解释本轮独立审阅，不改变业务交互主线，无State Consistency Conflict。
- 保留既有README/NCR增量、嵌套差异、旧完成快照；没有从文件存在或历史PASS推定新批准。ARCH_OPT v0.1/P1未Start和ChipLink回M1排序可由明确新批准来源解释，只作导航勘误。

## 文档改动与验证

新增LPR计划及本目录报告/矩阵/证据；现有LINUX_PLAN、LINUX_M2_PLAN与M2过程记录只增加审阅导航，原验收不改。ARCH_OPT的M2状态同步v0.2/P1 Active；ISA专题标明旧B4异常盘点及D23现行边界；cache/frontend专题加暂停/否决覆盖注；ChipLink与队列旧M1排序标明历史提案，仍待真实需求后裁决。PROJECT_OVERVIEW旧“待计划确认”索引同步当前已确认状态；入口链/process索引及独立状态检查点补LPR导航。

验证仅限只读源/配置/身份核对、规范官方固定版本查证与文档检查：链接/锚点、来源去向、状态/原唯一入口、原增量/源码hash、Git范围/HEAD/index及嵌套状态、空白。详见validation.json。本轮三条并行只读专题证据已合并；两份独立交叉复核提出的M8分项、NCR门槛、WR_HIT边沿与负载范围措辞已修正，限定复核无剩余需改项。没有运行构建、仿真、guest、formal、STA或故障注入；历史验收只作历史，新动态PASS数量为0。

规范版本/字段和测试名称的问题作为有据审阅项落档；未把SRWS猜成某个字段、未将rv64sv不存在变成自动排除。默认REF配对Unknown、用户AMO草图缺失、所有D-M2未裁决、未来架构未深审、NPC完整nanos等原未测限制保留。本轮仅修导航，不声称工具缺陷已修。

<a id="u1-completion-20261022"></a>
## 完成、停点与唯一恢复入口

LPR-U1已完成本计划限定的全路线事项盘点及当前静态实审；**整体LPR Partial**。Working tree contains uncommitted LPR-U1 document changes；用户结果确认Pending、commit Pending；未commit/push，没有本轮运行中构建或仿真。记录/计划/.agent与多数证据为ignored本地资产，普通commit不等于备份，未变更ignore或上传。

业务唯一下一入口保持[TASK_QUEUE#linux-next](../../../../../.agent/TASK_QUEUE.md#linux-next)：用户正常AMO控制草图，AI随后沿D-M2-1～5逐项审查。不能由U1完成推定M2-P1完成或进入P2。

独立LPR恢复资料只由[TASK_QUEUE#lpr-review-checkpoint](../../../../../.agent/TASK_QUEUE.md#lpr-review-checkpoint)引用本报告，不参与裸“继续”调度。后续U2候选是在用户提供草图后补P1缺口；须先U1结果确认/commit或明确持久化门槛处理，再明确授权该审阅单元。未来U3～U7只在对应业务阶段前细化，不自动开活动Phase；M3前需实际裁决LPR-D01。原NCR-U2门槛保持，未被本轮批准或启动。
