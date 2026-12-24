# OOO-P2 复现与证据

2026-12-24 · [实测与限制](../README.md) · [输入和运行接口](../../../../../ooo/README.md) · [P1 指纹和工艺配方](../../ooo-p1/evidence/README.md)

根仓 `ooo@54954457108c0131581bfb0c023734e27f71b7ad` 加本阶段修改。`HEAD^`、`boot_linux` 和本地 `superscalar/boot_linux` 都指向 `c2a5154bc23927d6e47ddedac0e5dbec8bdae22a`。独立 yosys-sta 在 72495ad。主机 Python 3.12.3、G++ 与 riscv64-linux-gnu-gcc 13.3.0、Verilator 5.050、Icarus 12.0、Yosys 0.33，与 [P1](../../ooo-p1/evidence/README.md) 共用本地 iEDA 和 Nangate45 典型库。

## 命令

从仓库根目录开始，顺序运行。每条均退出 0。系统入口在 `build/p2` 下生成两个 Verilator 模型和独立 run 目录。使用 `nemu/tests/m1_p9_ref.py` 的 build 在临时源树执行 `make -o compile_git riscv64-ref_defconfig` 和 `make -o compile_git -j8 app LIBS="-lreadline -ldl"`。没有调用默认整机流程或重写默认库。

```bash
cd npc/ooo
make lint
make DIV=legacy lint
make compare
verilator --lint-only --top-module ooo_cache_core --assert rtl/*.sv build/legacy_mdu.v
yosys -q -p 'read_verilog -sv rtl/*.sv build/legacy_mdu.v; hierarchy -check -top ooo_cache_core; proc; opt; check -assert'
make system
make OUT=build/p2/core DIV=compact ppa8
```

本次两核从空模型目录构建，主日志为 `build/p2/system.log`，运行目录 `build/p2/run-mwsw4_uq`。每个正例有两份 `.trace` 和 `.bus`，以及模型、对拍日志。含单独 REF 的 build/config/exports 日志。`inputs.json` 的 34 项全部复核一致。哈希对应本次实际产物，REF 的临时构建路径等可令不同构建二进制指纹变化，同轮模型、库和镜像需保持不变。下列摘录保留在仓内，本机 build、.agent 和 PROJECT_OVERVIEW 沿用原忽略规则。

## 实测摘录

```text
PASS cache bridge cases=11
[PASS] AXI delay=0
[PASS] AXI delay=3
[PASS] oracle shift_fwd.bin retired=8 transfers=2 terminal=EBREAK delay=0 old/ooo=69/73 written=8B
[PASS] oracle shift_fwd.bin retired=8 transfers=2 terminal=EBREAK delay=3 old/ooo=165/169 written=8B
[PASS] oracle bug3_div.bin retired=13 transfers=4 terminal=EBREAK delay=0 old/ooo=342/328 written=32B
[PASS] oracle bug3_div.bin retired=13 transfers=4 terminal=EBREAK delay=3 old/ooo=456/412 written=32B
[PASS] oracle lduse_fwd.bin retired=161 transfers=25 terminal=EBREAK delay=0 old/ooo=778/848 written=8B
[PASS] oracle lduse_fwd.bin retired=161 transfers=25 terminal=EBREAK delay=3 old/ooo=1945/2009 written=8B
[PASS] oracle cache_data.bin retired=29 transfers=10 terminal=EBREAK delay=0 old/ooo=197/195 written=32B
[PASS] oracle cache_data.bin retired=29 transfers=10 terminal=EBREAK delay=3 old/ooo=521/519 written=32B
[PASS] oracle cache_probe.bin retired=38 transfers=17 terminal=EBREAK delay=0 old/ooo=419/404 written=41B
[PASS] oracle cache_probe.bin retired=38 transfers=17 terminal=EBREAK delay=3 old/ooo=1193/1160 written=41B
[PASS] ooo fetch-zero pc=0x0 cause=1
[PASS] ooo fetch-sram pc=0xf000000 cause=1
[PASS] ooo read-clint pc=0x30000004 cause=5
[PASS] ooo read-high-alias pc=0x30000004 cause=5
[PASS] ooo read-end pc=0x30000004 cause=5
[PASS] ooo write-flash pc=0x30000004 cause=7
[PASS] ooo write-end pc=0x30000004 cause=7
[PASS] ooo write-high-alias pc=0x30000004 cause=7
[PASS] rejected wrong-model
[PASS] rejected wrong-ref
[PASS] rejected wrong-image
[PASS] rejected one-sided loss
[PASS] rejected lost-retire
[PASS] rejected lost-trap
[PASS] rejected wrong-cause
[PASS] rejected wrong-terminal
[PASS] rejected lost-store
[PASS] rejected wrong-result
[PASS] rejected extra-store
[PASS] rejected extra-AXI-write
[PASS] rejected old rresp
[PASS] rejected old bresp
[PASS] rejected old timeout
[PASS] rejected ooo rresp
[PASS] rejected ooo bresp
[PASS] rejected ooo timeout
[PASS] system and native NEMU file checks
```

负控要求明确匹配返回码和原因。错输入在调用前拒绝。漏事件与错误结果交由对拍器判定，包括两核同时发生同样错误的情况。

```text
[FAIL] oracle event 0 REF pc=0x30000000 x5 RTL=0x30000001 REF=0x30000000
[FAIL] oracle event 5 REF pc=0x30000014 memory=('S', 33554432, 1, 1) expected=('S', 251658240, 15, 0)
[FAIL] oracle event 8 REF pc=0x30000020 EBREAK
[FAIL] AXI RRESP
[FAIL] AXI BRESP
[FAIL] watchdog timeout
```

cache_probe 延迟 3，新核 AXI 的 W 握手和两核末尾四个事件。物理记录的周期是十进制，架构事件的周期是十六进制。

```text
604 W 0x80000000 0 0x12347788 0xf 1
616 W 0x80000004 0 0x5a22334400000000 0xf0 1
628 W 0x80000008 0 0x5a223344 0xf 1
640 W 0x8000000c 0 0x0 0xf0 1
652 W 0x80000010 0 0x0 0xf 1
664 W 0x80000014 0 0x0 0xf0 1
676 W 0x80000018 0 0x0 0xf 1
688 W 0x8000001c 0 0x0 0xf0 1
777 W 0xf000000 0 0x5a22334412347788 0xff 1
1014 W 0xf001fff 0 0x8800000000000000 0x80 1
old
41c R 30000090 730463 0 0 0 0 0
41d L 0 0 0 0 80000080 ff 0
4a8 R 30000098 8043e03 1c 0 0 0 0
4a9 T 3000009c 100073 0 0 0 0 3
ooo
43c R 30000090 730463 0 0 0 0 0
43f L 0 0 0 0 80000080 ff 0
487 R 30000098 8043e03 1c 0 0 0 0
488 T 3000009c 100073 0 0 0 0 3
```

P1 回归摘要在 `build/p2/compare.log`，每版 20 项 × 两种深度，四份 test 日志与 [P1 留档](../../ooo-p1/evidence/README.md) 同指纹。PPA 的 14 项输入核验通过。

```text
PASS execute=9610 mdu=3250 div/rem latency=64
ROB=4 negative control PASS (bad retirement rejected)
ROB=8 negative control PASS (bad retirement rejected)
PASS execute=9610 mdu=3250 div/rem latency=64
ROB=4 negative control PASS (bad retirement rejected)
ROB=8 negative control PASS (bad retirement rejected)
diff -u build/legacy/test4.log build/compact/test4.log
diff -u build/legacy/test8.log build/compact/test8.log
{"rob_depth": 8, "divider": "compact", "clock_MHz": 500, "cells": 28238, "area_um2": 53003.426, "setup_endpoint": "_54742_:D", "path_delay_ns": 3.831, "setup_slack_ns": -1.871, "internal_setup_MHz": 258.309, "min_reported_cap_slack": 0.004, "vectorless_total_W": 0.05388, "net_switch_W": 0.0, "lib_range_warnings": 10}
```

## 本次输入与关键产物 SHA-256

以下是根目录相对路径。

```text
1f39c9964be5cc00d9aa28e1e1b1cde4b72e651e77c3d6ed181788b27d0d94f7  nemu/.config
c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57  nemu/build/riscv64-nemu-interpreter
e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972  nemu/build/riscv64-nemu-interpreter-so
c4ae49f3d969ed40b76c7c2893450eb289dc6f581c4296013e0eae01169c80b6  nemu/configs/riscv64-ref_defconfig
50ea29771810d6ffa04e8197b67d125a230e226087030f9c16f951d2ab0ccf21  nemu/src/cpu/difftest/ref.c
f9f4b64fdadd56c84c2e68e813340bc97120f67285126a53cd599597a9329456  nemu/tests/m1_p9_ref.py
977cf5e0481799763e6c7afad1a1d79d893dd0b576f47d7ac55f6c060142fea9  npc/ooo/Makefile
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/compact/test8.log
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/img/bug3_div.bin
277d6d570838949ca5ebd6851d5cd863873a1c7a92162d57221fad4edc4de26f  npc/ooo/build/img/cache_data.bin
234d367fc8a9260497c7926d9d6bbf5b9d8d51602c6ae533a2f16caf6e7ff6c3  npc/ooo/build/img/cache_probe.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/img/lduse_fwd.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/img/shift_fwd.bin
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/legacy/test8.log
4400c1245ad5574736f535146d48ad66ded6d6fb51ca8f6c07d657c4ca07176d  npc/ooo/build/p2/compare.log
d5e4e17916e392eb4eac500065b54c2577bd9215e070173acb627398cde19d7e  npc/ooo/build/p2/core/ppa8/run-0rlgkt53/summary.json
dac90f4ee07a215ea1d66c3b599203b28120dc152c67dcb0dfe33b938903c421  npc/ooo/build/p2/old/Vp2_top
0454ecea511a05c61c654b0058e18fea21755acfe0fd4e2d9f1feebcab5768ac  npc/ooo/build/p2/old_soc.v
405b955cc6151dfbba750845b921ff48c9ba761d6c73c6875ddb13f539427a2c  npc/ooo/build/p2/ooo/Vp2_top
a7ed48ce981a88dc564c1a27338a77c3850f2db27dee460037b30f11a8e836c7  npc/ooo/build/p2/ooo_soc.v
3dcb189ff60e1419f1dabc0cc553947f2472561f61525e1cd794b7b80f9b5b0e  npc/ooo/build/p2/run-mwsw4_uq/inputs.json
838a54f4741de5846ff9ce1c268a7ba4ab3746454fe239ad5961b357c06af6fe  npc/ooo/build/p2/run-mwsw4_uq/ref/ref.config
1a3299b2abe817a5d4d9d4ae63bf7b18bb86c5ba2bee742a50a89b083669afdc  npc/ooo/build/p2/run-mwsw4_uq/ref/ref.so
e1435918acc5e95d9c97b3a6fb5ab8ec4f57beafd0e40c5647c0dd0bad2e1e2a  npc/ooo/build/p2/system.log
9b9e1e1a9daa33cf2bf4d2abd36f0150757fa2006ea7e4561679686969dd9015  npc/ooo/rtl/ooo_cache_core.sv
3bffabbc37b36c1bc7c8232852f5a905e6bac5779d5ccbb5bf4355e4b1aa9d8f  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
ba7647c2921260eeee2fbaf9ba23fdc13454569005e5bbe87fcea41e7fe7dafd  npc/ooo/sim/cache_tb.sv
d09ad4bc00ea250b9d8acda919be8f3cbceda89604fdc909db706c434ee9c0cf  npc/ooo/sim/tb.cpp
693e17112b032b2d246804143067d9fb2e0e9c14b3789c41a728486d3813bb80  npc/ooo/system/axi.h
51d8287440e86356b22a84454ffe187c96eb462518ae4d3722b15b91d6ead32f  npc/ooo/system/axi_test.cpp
6e8f978d57d13381ffb57c094ac2510f8b411ec6610033e3cd4d6d5d7bff682f  npc/ooo/system/cache_probe.S
7534bb44b26d8241857984ea9b2cacfbd0fb6904539e56f281c9484cd5e5624c  npc/ooo/system/oracle.py
3ce1b553228063341970165de0a32adc0fc0c7f0028f953f703baff92429629a  npc/ooo/system/p2_top.sv
d603c7de700fa9e3826e6970520f4d33e38953e23bc5717b326c6024fc4fb856  npc/ooo/system/run.py
b1bd69ab442f1c549fecfe567cf830ad38f47260a2c83d74c8c78316fb7b751d  npc/ooo/system/tb_system.cpp
e4faf7b122a461c3c74bd2e7b991842aea0477cfeb63d25b3c8ef38acba7d6be  npc/verif/tb_signatures.h
c00dc72b582594999159c911aa315d6b4bac661a74eefd0ffe01113b13da53ab  npc/verif/tests/bug3_div.S
24494d6d0cffc126967e433a5a2fc50a13394975e995faf1cc7398476821f209  npc/verif/tests/cache_data.S
c6e88dae0efbac8669c071317e3ff8959aba34a16cb89b0d4dfc06b18d69ba7e  npc/verif/tests/lduse_fwd.S
c9cdac1981f38fefe4d19ec01c5ed1710cbd8ff53de95626194d4e148763876c  npc/verif/tests/shift_fwd.S
0c5cef5f64b059252fab675cff3fb6043f5782bc2fb769d3bd958da46a1b4291  npc/vsrc/ysyx_22040750.v
```
