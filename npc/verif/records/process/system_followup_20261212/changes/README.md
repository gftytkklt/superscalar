# 本次增量文件清单

基线为本轮获准补改前的工作树，含首批未提交修复。[补丁](followup.patch)覆盖下表全部文件，路径相对于仓库根。首次验证在隔离的改前副本，全部文件回放后逐一核对 SHA-256，并检查反向可应用性。[两侧完整哈希](paths.tsv)中的短横线表示新增。当前工作树已经应用，请勿重复套补丁。

“位置”给出修改后各差异块的起始行，含最多三行上下文。完整说明分别见[核与断言](../core/README.md)、[裸机](../probes/README.md)、[虚拟板卡](../board/README.md)、[事件](../ons/README.md)、[进程](../navy/README.md)和[监测](../perf/README.md)。新增实验、记录和本地证据在[本阶段目录](../README.md)下，列入[证据清单](../SHA256SUMS)。默认模型和历史模型另见[整机清单](../integration/README.md)。

| 文件 | 位置 | 归属 |
|---|---|---|
| [README.md](../../../../../../README.md) | 1,50 | 根仓库 |
| [abstract-machine/am/src/riscv/npc/timer.c](../../../../../../abstract-machine/am/src/riscv/npc/timer.c) | 1 | 根仓库 |
| [navy-apps/libs/libminiSDL/include/sdl-event.h](../../../../../../navy-apps/libs/libminiSDL/include/sdl-event.h) | 20 | 根仓库 |
| [navy-apps/libs/libminiSDL/src/event.c](../../../../../../navy-apps/libs/libminiSDL/src/event.c) | 12,153 | 根仓库 |
| [navy-apps/tests/exec-test/main.c](../../../../../../navy-apps/tests/exec-test/main.c) | 9 | 根仓库 |
| [npc/README.md](../../../../../../npc/README.md) | 1,42,103,253 | 根仓库 |
| [npc/test_prog/cache_soc.c](../../../../../../npc/test_prog/cache_soc.c) | 6,22 | 本地裸机目录 |
| [npc/test_prog/char-test.c](../../../../../../npc/test_prog/char-test.c) | 1 | 本地裸机目录 |
| [npc/test_prog/clint_probe.c](../../../../../../npc/test_prog/clint_probe.c) | 1,9 | 本地裸机目录 |
| [npc/test_prog/flash_data_probe.c](../../../../../../npc/test_prog/flash_data_probe.c) | 2 | 本地裸机目录 |
| [npc/test_prog/flash_inst_probe.c](../../../../../../npc/test_prog/flash_inst_probe.c) | 5 | 本地裸机目录 |
| [npc/test_prog/flash_probe.c](../../../../../../npc/test_prog/flash_probe.c) | 1,18 | 本地裸机目录 |
| [npc/test_prog/makefile](../../../../../../npc/test_prog/makefile) | 25 | 本地裸机目录 |
| [npc/test_prog/memtest_soc.c](../../../../../../npc/test_prog/memtest_soc.c) | 8,21,71 | 本地裸机目录 |
| [npc/test_prog/mtime.h](../../../../../../npc/test_prog/mtime.h) | 1 | 本地裸机目录 |
| [npc/test_prog/mtime_probe.c](../../../../../../npc/test_prog/mtime_probe.c) | 9,30,39,60 | 本地裸机目录 |
| [npc/test_prog/psram_asm64.c](../../../../../../npc/test_prog/psram_asm64.c) | 1,9 | 本地裸机目录 |
| [npc/test_prog/psram_c64.c](../../../../../../npc/test_prog/psram_c64.c) | 4 | 本地裸机目录 |
| [npc/test_prog/psram_dt.c](../../../../../../npc/test_prog/psram_dt.c) | 1,20 | 本地裸机目录 |
| [npc/test_prog/psram_evict.c](../../../../../../npc/test_prog/psram_evict.c) | 1,23 | 本地裸机目录 |
| [npc/test_prog/psram_lw.c](../../../../../../npc/test_prog/psram_lw.c) | 6,17 | 本地裸机目录 |
| [npc/test_prog/psram_mix.c](../../../../../../npc/test_prog/psram_mix.c) | 1,26 | 本地裸机目录 |
| [npc/test_prog/psram_p64.c](../../../../../../npc/test_prog/psram_p64.c) | 4 | 本地裸机目录 |
| [npc/test_prog/psram_probe.c](../../../../../../npc/test_prog/psram_probe.c) | 1,9,22 | 本地裸机目录 |
| [npc/test_prog/psram_wb.c](../../../../../../npc/test_prog/psram_wb.c) | 5,18 | 本地裸机目录 |
| [npc/test_prog/regression.c](../../../../../../npc/test_prog/regression.c) | 1,52,65 | 本地裸机目录 |
| [npc/test_prog/sram_probe.c](../../../../../../npc/test_prog/sram_probe.c) | 6,20 | 本地裸机目录 |
| [npc/verif/README.md](../../../../../../npc/verif/README.md) | 1,22,62 | 根仓库 |
| [npc/verif/assert/csr_hazard_check.sv](../../../../../../npc/verif/assert/csr_hazard_check.sv) | 42 | 根仓库 |
| [npc/verif/assert/dcache_write_check.sv](../../../../../../npc/verif/assert/dcache_write_check.sv) | 2,12,32,55 | 根仓库 |
| [npc/verif/docs/PROJECT_OVERVIEW.md](../../../../../../npc/verif/docs/PROJECT_OVERVIEW.md) | 1,58,112 | 根仓库 |
| [npc/verif/docs/RUN_GUIDE.md](../../../../../../npc/verif/docs/RUN_GUIDE.md) | 7,93,120,138 | 根仓库 |
| [npc/verif/docs/VERIF_TESTS.md](../../../../../../npc/verif/docs/VERIF_TESTS.md) | 40,112,125 | 根仓库 |
| [npc/verif/perf/sdramprobe.sv](../../../../../../npc/verif/perf/sdramprobe.sv) | 2,19,40,75,119,131 | 根仓库 |
| [npc/verif/records/README.md](../../../../../../npc/verif/records/README.md) | 1 | 根仓库 |
| [npc/verif/records/knowledge/README.md](../../../../../../npc/verif/records/knowledge/README.md) | 64 | 根仓库 |
| [npc/verif/records/process/README.md](../../../../../../npc/verif/records/process/README.md) | 1 | 根仓库 |
| [npc/verif/tests/bug2_csr.S](../../../../../../npc/verif/tests/bug2_csr.S) | 1,17 | 根仓库 |
| [npc/vsrc/ysyx_22040750.v](../../../../../../npc/vsrc/ysyx_22040750.v) | 596,627,636,1176,1196,1551,1566,1817,1960,2127,3419 | 根仓库 |
| [npc/ysyxSoC/perip/vga/vga_top_apb.v](../../../../../../npc/ysyxSoC/perip/vga/vga_top_apb.v) | 8,70,85,98 | 独立 SoC 库 |
