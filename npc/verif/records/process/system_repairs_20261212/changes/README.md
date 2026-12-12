# 修复增量清单

本表相对文档提交 `06158ca`，不含该提交自身的 28 份文档增量。根库修复与说明 70 个文件，其中 63 个更新、7 个新增。另有本次记录和测试夹具 20 个文件、嵌套库 6 个文件和 1 个现场副本。未使用暂存区或创建修复提交。

## 根仓库代码、测试和现行说明

下列 [root-repairs.patch](root-repairs.patch) 仅对应本节，含新增源码。原地已修，供查阅。每行链接右侧给出实验或说明。

| 变更 | 文件 | 复核入口 |
|---|---|---|
| 改 | [README.md](../../../../../../README.md) | [导航与说明](../README.md) |
| 改 | [nemu/README.md](../../../../../../nemu/README.md) | [导航与说明](../README.md) |
| 改 | [nemu/tests/m1_p8_fg.c](../../../../../../nemu/tests/m1_p8_fg.c) | [software](../software/README.md) |
| 增 | [nemu/tests/m1_p8_smoke.py](../../../../../../nemu/tests/m1_p8_smoke.py) | [software](../software/README.md) |
| 改 | [nemu/tests/m1_p9_ref.py](../../../../../../nemu/tests/m1_p9_ref.py) | [simulator](../simulator/README.md) |
| 改 | [nemu/tools/spike-diff/difftest.cc](../../../../../../nemu/tools/spike-diff/difftest.cc) | [simulator](../simulator/README.md) |
| 改 | [npc/Makefile](../../../../../Makefile) | [simulator](../simulator/README.md) |
| 改 | [npc/README.md](../../../../../README.md) | [导航与说明](../README.md) |
| 改 | [npc/csrc/include/memory.h](../../../../../csrc/include/memory.h) | [simulator](../simulator/README.md) |
| 改 | [npc/csrc/soctest.cpp](../../../../../csrc/soctest.cpp) | [simulator](../simulator/README.md) |
| 改 | [npc/csrc/trace.cpp](../../../../../csrc/trace.cpp) | [performance](../performance/README.md) |
| 改 | [npc/csrc/util/difftest.cpp](../../../../../csrc/util/difftest.cpp) | [simulator](../simulator/README.md) |
| 改 | [npc/csrc/util/memory.cpp](../../../../../csrc/util/memory.cpp) | [simulator](../simulator/README.md) |
| 改 | [npc/csrc/util/probe.cpp](../../../../../csrc/util/probe.cpp) | [performance](../performance/README.md) |
| 改 | [npc/verif/Makefile](../../../../Makefile) | [verification](../verification/README.md) |
| 改 | [npc/verif/README.md](../../../../README.md) | [导航与说明](../README.md) |
| 改 | [npc/verif/assert/axi_protocol_check.sv](../../../../assert/axi_protocol_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/assert/cache_bypass_check.sv](../../../../assert/cache_bypass_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/assert/dcache_write_check.sv](../../../../assert/dcache_write_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/assert/div_zero_check.sv](../../../../assert/div_zero_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/assert/hazard_forward_check.sv](../../../../assert/hazard_forward_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/assert/mdu_pair_check.sv](../../../../assert/mdu_pair_check.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/cachesim/README.md](../../../../cachesim/README.md) | [software](../software/README.md) |
| 改 | [npc/verif/cachesim/cachesim.cpp](../../../../cachesim/cachesim.cpp) | [software](../software/README.md) |
| 改 | [npc/verif/cachesim/cachesim.h](../../../../cachesim/cachesim.h) | [software](../software/README.md) |
| 改 | [npc/verif/cachesim/dse_area.py](../../../../cachesim/dse_area.py) | [software](../software/README.md) |
| 改 | [npc/verif/cachesim/main.cpp](../../../../cachesim/main.cpp) | [software](../software/README.md) |
| 增 | [npc/verif/cachesim/test_cachesim.py](../../../../cachesim/test_cachesim.py) | [software](../software/README.md) |
| 改 | [npc/verif/formal/div.sby](../../../../formal/div.sby) | [verification](../verification/README.md) |
| 改 | [npc/verif/formal/props_axiburst.sv](../../../../formal/props_axiburst.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/formal/props_div.sv](../../../../formal/props_div.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/formal/props_icache.sv](../../../../formal/props_icache.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/formal/props_pipeline.sv](../../../../formal/props_pipeline.sv) | [verification](../verification/README.md) |
| 改 | [npc/verif/formal/trim_rtl.py](../../../../formal/trim_rtl.py) | [verification](../verification/README.md) |
| 改 | [npc/verif/linux/boot/Makefile](../../../../linux/boot/Makefile) | [software](../software/README.md) |
| 改 | [npc/verif/linux/boot/README.md](../../../../linux/boot/README.md) | [software](../software/README.md) |
| 改 | [npc/verif/linux/boot/run.py](../../../../linux/boot/run.py) | [software](../software/README.md) |
| 改 | [npc/verif/perf/amat_report.py](../../../../perf/amat_report.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/b4_quant_eval.py](../../../../perf/b4_quant_eval.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/branchsim.py](../../../../perf/branchsim.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/ctr_trace_plot.py](../../../../perf/ctr_trace_plot.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/dcache_axi_probe.sv](../../../../perf/dcache_axi_probe.sv) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/dcache_stats.sv](../../../../perf/dcache_stats.sv) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/icache_stats.sv](../../../../perf/icache_stats.sv) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/perf_counters.sv](../../../../perf/perf_counters.sv) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/store_path_analysis.py](../../../../perf/store_path_analysis.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/trace_compress.py](../../../../perf/trace_compress.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/perf/trace_locality.py](../../../../perf/trace_locality.py) | [performance](../performance/README.md) |
| 增 | [npc/verif/perf/trace_reader.py](../../../../perf/trace_reader.py) | [performance](../performance/README.md) |
| 改 | [npc/verif/records/README.md](../../../README.md) | [导航与说明](../README.md) |
| 改 | [npc/verif/records/process/README.md](../../README.md) | [导航与说明](../README.md) |
| 改 | [npc/verif/riscv_tests_build.sh](../../../../riscv_tests_build.sh) | [runner](../runner/README.md) |
| 改 | [npc/verif/riscv_tests_patch_env.py](../../../../riscv_tests_patch_env.py) | [runner](../runner/README.md) |
| 增 | [npc/verif/riscv_tests_run.py](../../../../riscv_tests_run.py) | [runner](../runner/README.md) |
| 改 | [npc/verif/riscv_tests_run.sh](../../../../riscv_tests_run.sh) | [runner](../runner/README.md) |
| 改 | [npc/verif/sdram/README.md](../../../../sdram/README.md) | [fabric](../fabric/README.md) |
| 改 | [npc/verif/sdram/run.sh](../../../../sdram/run.sh) | [fabric](../fabric/README.md) |
| 增 | [npc/verif/sdram/tb_axi64to32.sv](../../../../sdram/tb_axi64to32.sv) | [fabric](../fabric/README.md) |
| 改 | [npc/verif/sdram/tb_sdram_ctrl.sv](../../../../sdram/tb_sdram_ctrl.sv) | [fabric](../fabric/README.md) |
| 改 | [npc/verif/tb_axiburst.cpp](../../../../tb_axiburst.cpp) | [verification](../verification/README.md) |
| 改 | [npc/verif/tb_main.cpp](../../../../tb_main.cpp) | [verification](../verification/README.md) |
| 增 | [npc/verif/tb_signatures.h](../../../../tb_signatures.h) | [verification](../verification/README.md) |
| 增 | [npc/verif/test_verif.py](../../../../test_verif.py) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/cache_data.S](../../../../tests/cache_data.S) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/cache_region.S](../../../../tests/cache_region.S) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/lduse_fwd.S](../../../../tests/lduse_fwd.S) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/partial_store.S](../../../../tests/partial_store.S) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/psram_burst.S](../../../../tests/psram_burst.S) | [verification](../verification/README.md) |
| 改 | [npc/verif/tests/shift_fwd.S](../../../../tests/shift_fwd.S) | [verification](../verification/README.md) |
| 改 | [npc/vsrc/ysyx_22040750.v](../../../../../vsrc/ysyx_22040750.v) | [core](../core/README.md) |

## 嵌套仓库与工作区副本

比较基点为动手时的文件，排除了嵌套库原有的差异。详见 [SoC 增量](../fabric/ysyxSoC.patch)、[CPU 批测增量](../integration/am-kernels.patch)和[接入说明](../integration/README.md)。

- [npc/ysyxSoC/perip/amba/axi4_delayer.v](../../../../../ysyxSoC/perip/amba/axi4_delayer.v)
- [npc/ysyxSoC/perip/amba/axi64to32.v](../../../../../ysyxSoC/perip/amba/axi64to32.v)
- [npc/ysyxSoC/perip/sdram/core_sdram_axi4/sdram_axi_core.v](../../../../../ysyxSoC/perip/sdram/core_sdram_axi4/sdram_axi_core.v)
- [npc/ysyxSoC/perip/sdram/sdram.v](../../../../../ysyxSoC/perip/sdram/sdram.v)
- [npc/ysyxSoC/soc/SoC.scala](../../../../../ysyxSoC/soc/SoC.scala)
- [am-kernels/tests/cpu-tests/Makefile](../../../../../../am-kernels/tests/cpu-tests/Makefile)
- [npc/ysyxSoC/rocket-chip/src/main/scala/ysyxSoC/SoC.scala](../../../../../ysyxSoC/rocket-chip/src/main/scala/ysyxSoC/SoC.scala) 为现用同步副本，已核对与上列 soc/SoC.scala 一致。

## 本批报告和可跟踪复测夹具

以下文件均在本报告目录内。控制脚本、波形、日志和补丁等本地忽略项不计入本节。

- [README.md](../README.md)
- [changes/README.md](README.md)
- [core/README.md](../core/README.md)
- [core/core_edges.cpp](../core/core_edges.cpp)
- [fabric/README.md](../fabric/README.md)
- [integration/README.md](../integration/README.md)
- [performance/README.md](../performance/README.md)
- [performance/probe_smoke.py](../performance/probe_smoke.py)
- [performance/tool_smoke.py](../performance/tool_smoke.py)
- [plan/README.md](../plan/README.md)
- [runner/README.md](../runner/README.md)
- [runner/check_runner.py](../runner/check_runner.py)
- [simulator/README.md](../simulator/README.md)
- [simulator/check_cpp.py](../simulator/check_cpp.py)
- [simulator/check_host.py](../simulator/check_host.py)
- [simulator/check_memory.cc](../simulator/check_memory.cc)
- [simulator/spike_cfg.cc](../simulator/spike_cfg.cc)
- [software/README.md](../software/README.md)
- [verification/README.md](../verification/README.md)
- [verification/evidence/README.md](../verification/evidence/README.md)

## 本地说明和状态

下列资料只在现场更新，不改跟踪策略。可执行文件、库及构建戳见[身份和备份](../integration/README.md)。

- [.agent/CURRENT_STATE.md](../../../../../../.agent/CURRENT_STATE.md)
- [.agent/TASK_QUEUE.md](../../../../../../.agent/TASK_QUEUE.md)
- [.agent/PROJECT_CONTEXT.md](../../../../../../.agent/PROJECT_CONTEXT.md)
- [.agent/DOCUMENT_INDEX.md](../../../../../../.agent/DOCUMENT_INDEX.md)
- [.agent/CHANGELOG_AGENT.md](../../../../../../.agent/CHANGELOG_AGENT.md)
- [npc/verif/docs/DEBUG_WORKFLOW.md](../../../../docs/DEBUG_WORKFLOW.md)
- [npc/verif/docs/LINUX_M2_PLAN.md](../../../../docs/LINUX_M2_PLAN.md)
- [npc/verif/docs/LINUX_PLAN.md](../../../../docs/LINUX_PLAN.md)
- [npc/verif/docs/PROJECT_OVERVIEW.md](../../../../docs/PROJECT_OVERVIEW.md)
- [npc/verif/docs/RISCV_TESTS_PLAN.md](../../../../docs/RISCV_TESTS_PLAN.md)
- [npc/verif/docs/RUN_GUIDE.md](../../../../docs/RUN_GUIDE.md)
- [npc/verif/docs/VERIF_TESTS.md](../../../../docs/VERIF_TESTS.md)
