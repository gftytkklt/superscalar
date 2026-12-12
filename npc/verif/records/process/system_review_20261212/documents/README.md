# 活跃文档与归档清单

2026-12-12 · [总报告](../README.md) · [根仓与全工作树盘点](../inventory/README.md)

## 怎么读

表内覆盖 docs、docs/arch_opt、records/process、records/knowledge 四处直属 Markdown，另列过程区子目录的入口。按目录逐文件查文件名在对应索引中是否出现，正文内以链接或代码样式登记都计入。分区索引自身与项目总览可自定位。嵌套证据按交付组检索，副本不单独登记为活动计划。记录区内非文档资产纳入工作树清单。Git 列取根仓起点的跟踪状态，现有本地资料继续按原规则保留。

- 修复入口计数、开关、路径、终态、架构与旧基线错误。补录 [WORKFLOW_POLICY.md](../../../../docs/WORKFLOW_POLICY.md) 与 [DOCS_TIDY_PLAN.md](../../DOCS_TIDY_PLAN.md)。原项目规则、阶段验收和已作决策不变。
- [旧 CCR 台账](../../code_correctness_review/FINDINGS.md)末尾追加 48 个历史短锚点，覆盖 82 处原有引用，按同 ID 指向最终记录。校验补注前内容哈希，未重写原问题。已缺的 [F0085 图像证据](../../code_correctness_review/crp-f0085/README.md)只在原文末补注可用日志，保留原有失效链接。
- 链接复核使用 CommonMark 加表格解析，提取站内链接和图片，按源文档目录解析相对路径。片段检查显式 HTML 锚点及归一化 Markdown 标题。范围含根 AGENTS 和 README、nemu、npc、verif、cachesim、sdram、Linux 入口、docs、records 和 .agent。外部网址、纯文字路径和内嵌脚本不算站内链接。`original/` 冻结副本及 `local/consumers/rt/` 拷贝中的跨树引用保持原样，详见[终检](../checks/README.md)。

## 一级清单

| 分区 | 条目 | 角色 | Git | 所在索引 |
|---|---|---|---|---|
| docs | [ARCH_OPT_BACKLOG.md](../../../../docs/ARCH_OPT_BACKLOG.md) | 现行指南或原任务计划 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [B3_PLAN.md](../../../../docs/B3_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [B4_PLAN.md](../../../../docs/B4_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [B4_Q7_PLAN.md](../../../../docs/B4_Q7_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [CHIPLINK_DISK_PLAN.md](../../../../docs/CHIPLINK_DISK_PLAN.md) | 待决草案 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [CODE_CORRECTNESS_REVIEW_PLAN.md](../../../../docs/CODE_CORRECTNESS_REVIEW_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [DEBUG_WORKFLOW.md](../../../../docs/DEBUG_WORKFLOW.md) | 现行指南或原任务计划 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [LINUX_M1_PLAN.md](../../../../docs/LINUX_M1_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [LINUX_M2_PLAN.md](../../../../docs/LINUX_M2_PLAN.md) | 现行主线，P1 设计讨论 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [LINUX_PLAN.md](../../../../docs/LINUX_PLAN.md) | 现行主线，P1 设计讨论 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [LINUX_PREREQUISITE_REVIEW_PLAN.md](../../../../docs/LINUX_PREREQUISITE_REVIEW_PLAN.md) | 独立审阅 Partial | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [NPC_CORRECTNESS_REVIEW_PLAN.md](../../../../docs/NPC_CORRECTNESS_REVIEW_PLAN.md) | 独立审阅 Partial | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [OPT08_PLAN.md](../../../../docs/OPT08_PLAN.md) | 否决留档 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [PROJECT_OVERVIEW.md](../../../../docs/PROJECT_OVERVIEW.md) | 现行指南或原任务计划 | 本地 | [自身](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [RISCV_TESTS_PLAN.md](../../../../docs/RISCV_TESTS_PLAN.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [RUN_GUIDE.md](../../../../docs/RUN_GUIDE.md) | 现行指南或原任务计划 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [STAGE_B3_CACHE_PERF.md](../../../../docs/STAGE_B3_CACHE_PERF.md) | 已结档或历史计划，保留原位 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [VERIF_TESTS.md](../../../../docs/VERIF_TESTS.md) | 现行指南或原任务计划 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs | [WORKFLOW_POLICY.md](../../../../docs/WORKFLOW_POLICY.md) | 现行指南或原任务计划 | 本地 | [已录](../../../../docs/PROJECT_OVERVIEW.md) |
| docs/arch_opt | [01_timing_fmax.md](../../../../docs/arch_opt/01_timing_fmax.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| docs/arch_opt | [02_cache_geometry.md](../../../../docs/arch_opt/02_cache_geometry.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| docs/arch_opt | [03_cache_microarch.md](../../../../docs/arch_opt/03_cache_microarch.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| docs/arch_opt | [04_frontend_pipeline.md](../../../../docs/arch_opt/04_frontend_pipeline.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| docs/arch_opt | [05_layout_loader.md](../../../../docs/arch_opt/05_layout_loader.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| docs/arch_opt | [06_isa_completeness.md](../../../../docs/arch_opt/06_isa_completeness.md) | 优化台账分项 | 本地 | [已录](../../../../docs/ARCH_OPT_BACKLOG.md) |
| records/process | [B3_CTR_TRACE.md](../../B3_CTR_TRACE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_CTR_TRACE_summary.md](../../B3_CTR_TRACE_summary.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE5_PERF.md](../../B3_STAGE5_PERF.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE6_ICACHE_BMC.md](../../B3_STAGE6_ICACHE_BMC.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE7_PROMPT.md](../../B3_STAGE7_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE7_RECALIB_PERF.md](../../B3_STAGE7_RECALIB_PERF.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_AREA_N45.md](../../B3_STAGE8_AREA_N45.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PA_A1.md](../../B3_STAGE8_PA_A1.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PB_FMAX.md](../../B3_STAGE8_PB_FMAX.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PC_AMAT.md](../../B3_STAGE8_PC_AMAT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PC_AMAT_LAYOUT.md](../../B3_STAGE8_PC_AMAT_LAYOUT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PC_PD_PLAN.md](../../B3_STAGE8_PC_PD_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PD_DEBUG.md](../../B3_STAGE8_PD_DEBUG.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PD_HANDOFF.md](../../B3_STAGE8_PD_HANDOFF.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PD_PROMPT.md](../../B3_STAGE8_PD_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PE_CACHESIM_DIFF.md](../../B3_STAGE8_PE_CACHESIM_DIFF.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PE_DSE.md](../../B3_STAGE8_PE_DSE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PE_E4_PLAN.md](../../B3_STAGE8_PE_E4_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PE_E4_SAMPLE.md](../../B3_STAGE8_PE_E4_SAMPLE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PE_PLAN.md](../../B3_STAGE8_PE_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PF_LOADER.md](../../B3_STAGE8_PF_LOADER.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PG_TRAIN.md](../../B3_STAGE8_PG_TRAIN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH.md](../../B3_STAGE8_PH.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H1_summary_all.md](../../B3_STAGE8_PH_H1_summary_all.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H1_summary_cacheable.md](../../B3_STAGE8_PH_H1_summary_cacheable.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H2_compress_summary.md](../../B3_STAGE8_PH_H2_compress_summary.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H3_loc_array-sum.md](../../B3_STAGE8_PH_H3_loc_array-sum.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H3_loc_list-alloc.md](../../B3_STAGE8_PH_H3_loc_list-alloc.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_H3_loc_list-chase.md](../../B3_STAGE8_PH_H3_loc_list-chase.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_PLAN.md](../../B3_STAGE8_PH_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B3_STAGE8_PH_PROMPT.md](../../B3_STAGE8_PH_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q2_COUNTERS.md](../../B4_Q2_COUNTERS.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q3_BRANCHSIM.md](../../B4_Q3_BRANCHSIM.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q3_RAW.md](../../B4_Q3_RAW.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q4_FENCEI.md](../../B4_Q4_FENCEI.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q5_FORMAL.md](../../B4_Q5_FORMAL.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q6_JALR_LSB.md](../../B4_Q6_JALR_LSB.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q6_OPT05_STORE.md](../../B4_Q6_OPT05_STORE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q6_OPT05_store_analysis.md](../../B4_Q6_OPT05_store_analysis.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q6_OPT19_AXIBURST.md](../../B4_Q6_OPT19_AXIBURST.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q6_PROMPT.md](../../B4_Q6_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q7_CLOSE.md](../../B4_Q7_CLOSE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q7_OPT05_DESIGN.md](../../B4_Q7_OPT05_DESIGN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q7_OPT05_SPLIT.md](../../B4_Q7_OPT05_SPLIT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q7_OPT11_LDUSE.md](../../B4_Q7_OPT11_LDUSE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_Q7_PROMPT.md](../../B4_Q7_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_QUANT_EVAL.md](../../B4_QUANT_EVAL.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_QUANT_RAW.md](../../B4_QUANT_RAW.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_R5B_PROMPT.md](../../B4_R5B_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [B4_R5_RISCV_FIXES.md](../../B4_R5_RISCV_FIXES.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [CODE_CORRECTNESS_REVIEW_PLANNING.md](../../CODE_CORRECTNESS_REVIEW_PLANNING.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [DOCS_TIDY_PLAN.md](../../DOCS_TIDY_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [LINUX_M0_SPEC.md](../../LINUX_M0_SPEC.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [LINUX_M1_NEMU.md](../../LINUX_M1_NEMU.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [LINUX_M2_AMO.md](../../LINUX_M2_AMO.md) | 主线过程，P1 设计讨论 | 本地 | [已录](../../README.md) |
| records/process | [NEMU_REF_FIXES.md](../../NEMU_REF_FIXES.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [NEMU_REF_FIX_PLAN.md](../../NEMU_REF_FIX_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [NPC_MAINLINE_REVIEW_PROMPTS.md](../../NPC_MAINLINE_REVIEW_PROMPTS.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [ONSCRIPTER_FIX_PLAN.md](../../ONSCRIPTER_FIX_PLAN.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [ONSCRIPTER_NAVY_NATIVE_DEBUG.md](../../ONSCRIPTER_NAVY_NATIVE_DEBUG.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [ONSCRIPTER_PROMPT_V2.md](../../ONSCRIPTER_PROMPT_V2.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [ONSCRIPTER_RISCV_NEMU_PORT.md](../../ONSCRIPTER_RISCV_NEMU_PORT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [OPT08_SAMPLE.md](../../OPT08_SAMPLE.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [README.md](../../README.md) | 分区索引 | 跟踪 | [自身](../../README.md) |
| records/process | [RISCV_TESTS_R3.md](../../RISCV_TESTS_R3.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RISCV_TESTS_RESULT_nemu.md](../../RISCV_TESTS_RESULT_nemu.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RISCV_TESTS_RESULT_npc.md](../../RISCV_TESTS_RESULT_npc.md) | 历史，周期列有误，见验证附录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_B1.md](../../RTL_STD_MODELS_B1.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_FINAL.md](../../RTL_STD_MODELS_FINAL.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S1.md](../../RTL_STD_MODELS_S1.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S2.md](../../RTL_STD_MODELS_S2.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S3.md](../../RTL_STD_MODELS_S3.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S4.md](../../RTL_STD_MODELS_S4.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S5.md](../../RTL_STD_MODELS_S5.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S6.md](../../RTL_STD_MODELS_S6.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODELS_S7.md](../../RTL_STD_MODELS_S7.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [RTL_STD_MODEL_PROMPT.md](../../RTL_STD_MODEL_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE1_CACHE_REWORK.md](../../STAGE1_CACHE_REWORK.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE2_MEM_IF.md](../../STAGE2_MEM_IF.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE3_PSRAM_READDBG.md](../../STAGE3_PSRAM_READDBG.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_F_RTTHREAD_PROMPT.md](../../STAGE_F_RTTHREAD_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_H_ONWARDS_TASKS.md](../../STAGE_H_ONWARDS_TASKS.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_I_SDRAM_EXT.md](../../STAGE_I_SDRAM_EXT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_I_SDRAM_EXT_PROMPT.md](../../STAGE_I_SDRAM_EXT_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J0_NVBOARD.md](../../STAGE_J0_NVBOARD.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J1_GPIO.md](../../STAGE_J1_GPIO.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J2_UART.md](../../STAGE_J2_UART.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J3_PS2.md](../../STAGE_J3_PS2.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J4_VGA.md](../../STAGE_J4_VGA.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J5_RTTHREAD_AM.md](../../STAGE_J5_RTTHREAD_AM.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [STAGE_J_ONWARDS_PROMPT.md](../../STAGE_J_ONWARDS_PROMPT.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/process | [YSYXSOC_REGEN_SETUP.md](../../YSYXSOC_REGEN_SETUP.md) | 历史过程记录 | 本地 | [已录](../../README.md) |
| records/knowledge | [APB_PSRAM_HANDSHAKE_DEBUG.md](../../../knowledge/APB_PSRAM_HANDSHAKE_DEBUG.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [B3_CACHESIM_ANALYSIS.md](../../../knowledge/B3_CACHESIM_ANALYSIS.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [B3_STAGE2_PERF_ANALYSIS.md](../../../knowledge/B3_STAGE2_PERF_ANALYSIS.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [CPU_STD_MODELS.md](../../../knowledge/CPU_STD_MODELS.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [FORMAL_VERIFICATION_NPC.md](../../../knowledge/FORMAL_VERIFICATION_NPC.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [LONG_SIM_PROC_MGMT.md](../../../knowledge/LONG_SIM_PROC_MGMT.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [MEM_PIPELINE_OPT.md](../../../knowledge/MEM_PIPELINE_OPT.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [README.md](../../../knowledge/README.md) | 分区索引 | 跟踪 | [自身](../../../knowledge/README.md) |
| records/knowledge | [SDRAM_AXI_BURST_DEBUG.md](../../../knowledge/SDRAM_AXI_BURST_DEBUG.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [SYNTHESIS_STA_NPC.md](../../../knowledge/SYNTHESIS_STA_NPC.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |
| records/knowledge | [rtthread-stackoverflow-debug.md](../../../knowledge/rtthread-stackoverflow-debug.md) | 经验与方法 | 本地 | [已录](../../../knowledge/README.md) |

共 128 项。各条状态是文档角色，不能用“有索引”推断功能已通过。

## 过程区的成组交付

- [linux_prerequisite_review](../../linux_prerequisite_review/README.md)
- [npc_correctness_review](../../npc_correctness_review/README.md)
- [system_review_20261212](../README.md)
- [workspace-storage-cleanup-20261018](../../workspace-storage-cleanup-20261018/README.md)
- [code_correctness_review](../../code_correctness_review/FINAL_REPORT.md) · [修复台账](../../code_correctness_review/repair-status/README.md)
