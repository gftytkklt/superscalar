# NPC全量正确性审阅（NCR）

2026-10-22（Asia/Shanghai）。**NCR-U1 Completed（首个实质审阅单元）；整体NCR Partial；结果确认Pending、commit Pending。** 全量审阅未完成，18项首轮发现全部未修复；未运行构建、仿真、formal、STA或动态验收。

## 本阶段结论

已恢复当前状态、建立[整体计划](../../../docs/NPC_CORRECTNESS_REVIEW_PLAN.md)，完成范围/选源/身份盘点及验证判据首轮实审。旧CCR X02/X03/S04明确未全面覆盖NPC RTL/验证体系；本轮不将旧CCR/CRP闭合外推为NPC已全审。

关键发现：riscv runner先GOOD且不传播失败汇总、make all吞子失败；裸核finish不等于逐例结果正确；SDRAM错误/timeout未提供可靠自动失败状态；pipeline formal存在未驱动ready、非空/比较/当前模型身份缺口；测试harness还有两处边界越界风险。具体触发和等级见台账，不能把这些描述成已运行发现的DUT故障。

| 交付 | 入口 |
|---|---|
| 权限、范围、U1～U6及停点 | [整体计划](../../../docs/NPC_CORRECTNESS_REVIEW_PLAN.md) |
| 文件/模块/配置/三层覆盖 | [COVERAGE](COVERAGE.md)、[物理盘点](u1/INVENTORY.md) |
| 契约/接口与剩余责任 | [INTERFACES](INTERFACES.md) |
| 18项发现、裁决和限制 | [FINDINGS](FINDINGS.md) |
| 修复批次/真实消费者回归与Linux依赖 | [REPAIR_AND_REGRESSION](REPAIR_AND_REGRESSION.md) |
| 输入、历史边界、终检与manifest | [EVIDENCE_INDEX](EVIDENCE_INDEX.md) |
| 首单元实审证据 | [runner](u1/RUNNER_REVIEW.md)、[formal](u1/FORMAL_REVIEW.md)、[宿主/构建](u1/HOST_BUILD_REVIEW.md) |

文件分母快照121,108入口，111,605普通文件均有SHA256；核33 module、45实例声明、795连接。它们是身份/导航，不能计为内容已审。当前127条路径记录中61条限定维度ReviewedStatic，ReviewedWithValidation=0；剩余枚举/历史/身份读取分列。大物与上游源码不按自有代码数混算，详情见覆盖表。

## 恢复、授权和状态Guard

- 用户本轮明确：“读取NPC_MAINLINE_REVIEW_PROMPTS，执行通用执行约束和提示词A；先恢复、计划，同轮完成首具备条件实质单元并落档，保留停点、不修复”。本轮先读AGENTS→CURRENT_STATE→TASK_QUEUE→Git，再读必需计划/现状及旧CCR边界。此授权足以执行U1，不额外设仅规划回合。
- 业务M1 Completed/Handoff，M2-P1 Active（设计），v0.2已确认、P1完成/结果确认/提交未达成，仍等待用户AMO控制草图及D-M2-1～5。CRP既有范围关闭提交65edf6c，109修复验收/6延期/2移交/2无需实施的原限制保留。
- 根分支boot_linux，HEAD `65edf6ce7b16cff8acd478bee0e564db6177d8be`，初始只有5份已知README未提交、index为空；与当前状态和提示词编制记录相符，无State Consistency Conflict。嵌套仓库差异由身份清单记录，保持原状。
- 本轮是独立审阅，不改变Linux交互主线或业务阶段顺序；裸“继续”仍只沿[TASK_QUEUE#linux-next](../../../../../.agent/TASK_QUEUE.md#linux-next)。独立NCR检查点见[TASK_QUEUE#ncr-review-checkpoint](../../../../../.agent/TASK_QUEUE.md#ncr-review-checkpoint)，不是第二个可由裸“继续”调度的Next。

## 文档改动、验证与限制

新增计划、本报告/矩阵/台账/修复建议及只读身份证据；增量更新入口索引与独立NCR状态/完成快照，保留M2业务Active Execution Context。没有修改生产/测试/构建代码或已批准架构Decision。

终检只验证文档/身份：输入SHA、索引/锚点、原README增量保留、Git范围/index/HEAD、源文件元数据漂移和矩阵计数；详细[validation.json](u1/validation.json)。独立复核确认关键runner/越界/构建/形式化结论有源码支撑。历史PASS/日志、用户原验收与本轮只读结论严格区分；本轮没有新动态测试。

默认REF源码与二进制配对仍Unknown；现存formal模型早于当前cause0/mtval/MRET改动；核/存储/SoC/性能大部内容仍未审。动态补证步骤及判据已列各报告；任何例外/规避须明确范围，不以“限制已写”宣称全量完成。`.agent/`、计划、证据多数被忽略，普通commit不构成备份；未修改ignore或上传资产。

<a id="u1-completion-20261022"></a>
## U1完成停点和后续单元

本单元已完成计划内的首轮身份/范围及验证判据实审并落档；整体NCR仍Partial。Working tree contains uncommitted NCR-U1 document changes；结果用户确认Pending、commit Pending，未执行push。无本轮运行中构建/仿真或待续进程。

后续候选为**NCR-U2核执行与流水实审**：从33模块导航中按decode/PC/ALU/MDU/GPR/CSR/前递/流水/异常/退休展开契约与逐分支事件表，逐路径核正常/边界/错误/reset/等待，仍不修复。必须先确认U1结果并commit本批可归属文档（或明确本地资产/提交门槛处理），再明确授权NCR-U2；不能因本报告写“后续”自动开始。没有把U2设置为裸“继续”的调度入口，也没有启动M2-P2。
