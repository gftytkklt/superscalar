# OOO-P3 · 特权与陷入复现和证据

2026-12-24 · [实测与限制](../README.md) · [接口](../../../../../../ooo/README.md#priv) · [单核 A 基线](../../evidence/README.md)

根仓 `ooo@73e8a1eb3141fda2aa9ac8f8d11d1752fb483724` 加本单元修改。使用本地 NEMU，riscv-tests@d4451102、yosys-sta@72495ad 和上个单元的工具链。无安装，无整机构建钩子。以下命令均退出 0。

## 复现

```bash
cd npc/ooo
make BUILD=build/priv/check lint
make BUILD=build/priv/check DIV=legacy lint
verilator --lint-only --top-module ooo_cache_core --assert rtl/*.sv build/priv/check/legacy_mdu.v
yosys -q -p 'read_verilog -sv rtl/*.sv build/priv/check/legacy_mdu.v; hierarchy -check -top ooo_cache_core; proc; opt; check -assert'
make BUILD=build/priv/check JOBS=8 compare
make BUILD=build/priv/check JOBS=8 priv
make BUILD=build/priv/check OUT=build/priv/core DIV=compact ppa8
```

本轮日志在 `build/priv/`。终检目录为 `check/priv/run-6fn2_zmt` 和 `core/ppa8/run-jk8b7h3q`。priv 单次构建独立 REF，核对 104 项输入。两种除法器各通过 9610 条执行、3250 条乘除向量。4 份整核日志与单核 A 基线逐字节一致。两档缓存延迟下每档执行 249 条普通程序指令、9214 条 A 测试程序指令（含 2535 条原子指令）和 772 条特权测试程序指令。特权程序每档共 28 次可恢复陷入、33 次返回。

## 程序摘要

```text
PASS cache bridge cases=11
[PASS] AXI delay=0
[PASS] AXI delay=3
PASS atomic port cases=6
PASS priv IRQ MTIP=2 SSIP=1 AMO=2 SC-fail=2 xRET=5
[PASS] atomic atomic_jobs.bin retired=488 atomics=130 lr=33 sc_ok=32 sc_fail=0 amo=65 terminal=EBREAK delay=0 cycle=1807 written=540B
[PASS] atomic atomic_jobs.bin retired=488 atomics=130 lr=33 sc_ok=32 sc_fail=0 amo=65 terminal=EBREAK delay=3 cycle=3669 written=540B
[PASS] priv m1_p5_priv.bin retired=280 traps=9 returns=11 terminal=EBREAK delay=0 cycle=1215 written=0B
[PASS] priv m1_p5_priv.bin retired=280 traps=9 returns=11 terminal=EBREAK delay=3 cycle=2415 written=0B
[PASS] priv m1_p5_tvm_tsr.bin retired=66 traps=2 returns=4 terminal=EBREAK delay=0 cycle=321 written=0B
[PASS] priv m1_p5_tvm_tsr.bin retired=66 traps=2 returns=4 terminal=EBREAK delay=3 cycle=657 written=0B
[PASS] priv m1_p6_atomic.bin retired=79 traps=2 returns=2 terminal=EBREAK delay=0 cycle=403 written=28B
[PASS] priv m1_p6_atomic.bin retired=79 traps=2 returns=2 terminal=EBREAK delay=3 cycle=926 written=28B
[PASS] priv priv_faults.bin retired=347 traps=15 returns=16 terminal=EBREAK delay=0 cycle=1750 written=8B
[PASS] priv priv_faults.bin retired=347 traps=15 returns=16 terminal=EBREAK delay=3 cycle=3701 written=8B
[PASS] system and native NEMU file checks
```

相对 `build/p3/check/p3/run-_8ih1vsk` 的同名文件，168 份 trace 中有 32 份只在末行 T 的周期加一。154 份 bus 中有 145 份完全相同，7 份末尾增加一次 Flash AR，2 份末尾增加一次 Flash R。无写通道差异。

## 原 CLINT 接通时的事件

以下摘自 `priv_faults-3.trace`，事件按原始顺序排列，数值均为十六进制。列依次为 cycle、kind、pc、insn、rd、data 或 tval、addr、mask 和 cause。R/T 另有来源特权级、是否委托给 S 及处理入口。注意 ba8 的 MRET 与 ba9 的 MTIP 相邻，c0b 才执行对应的 S 态指令。末尾仅有一次签名写请求与完成。

```text
100 T 30000044 0 0 0 0 0 8000000000000007 3 0 30000500
209 T 30000080 0 0 0 0 0 8000000000000005 3 0 30000500
308 T 300000c0 93b03 0 ffffffff80000000 0 0 5 3 0 30000500
3c0 T 30000100 93023 0 ffffffff80000000 0 0 7 3 0 30000500
478 T 30000140 93b2f 0 30000000 0 0 7 3 0 30000500
532 T 30000180 90b67 0 30000002 0 0 0 3 0 30000500
5ec T 300001c0 92b03 0 f000003 0 0 4 3 0 30000500
6a6 T 30000200 93023 0 f000004 0 0 6 3 0 30000500
762 T 30000240 ffffffff 0 ffffffff 0 0 2 3 0 30000500
81c T 30000280 100073 0 30000280 0 0 3 3 0 30000500
8dc T 300002c0 f142ab73 0 f142ab73 0 0 2 3 0 30000500
996 T 31000000 0 0 31000000 0 0 1 3 0 30000500
ba8 R 300003c0 30200073 0 0 0 0 0 3 0 0
ba9 T 30000400 0 0 0 0 0 8000000000000007 1 0 30000500
c0b R 30000400 1a8a93 15 d 0 0 0 1 0 0
ca9 T 30000440 10500073 0 10500073 0 0 2 1 0 30000500
d67 T 30000480 c0002b73 0 c0002b73 0 0 2 1 0 30000500
ddc S 0 0 0 600d f000100 ff 0
de8 s 0 0 0 0 0 0 0
e75 T 30000600 100073 0 30000600 0 0 3 1 0 30000500
```

## 负控

以下是要求检查器返回 1 的九项实测结果，省略运行目录前缀。每项还按错误原因核对。其余 26 个系统和原子负控见 priv.log。

```text
[FAIL] priv event 146 REF pc=0x30000184 cause=3 expected=2
[FAIL] priv event 6 REF pc=0x30000018 x5 RTL=0x8000000000141100 REF=0x8000000000141101
[FAIL] priv event 146 REF pc=0x30000184 delegation
[FAIL] priv priv-bad-exit.trace missing terminal EBREAK
[FAIL] priv event 146 REF pc=0x30000184 mode=0 expected=1
[FAIL] priv event 90 REF pc=0x30000124 PC=0x30000125
[FAIL] priv event 146 REF pc=0x30000184 target=0x30000279 expected=0x30000278
[FAIL] priv event 146 REF pc=0x30000184 tval=0x300022f2 expected=0x300022f3
[FAIL] priv event 63 REF pc=0x300000fc x6 RTL=0x82 REF=0x2
```

## 核本体映射

与上一单元相同的 8 项 ROB、紧凑除法器和 Nangate45 约束。计入特权逻辑。未达到 500 MHz。报告不含布线，功耗未使用活动波形。

```json
{
  "rob_depth": 8,
  "divider": "compact",
  "clock_MHz": 500,
  "cells": 37670,
  "area_um2": 68107.438,
  "setup_endpoint": "_70007_:D",
  "path_delay_ns": 3.752,
  "setup_slack_ns": -1.793,
  "internal_setup_MHz": 263.66,
  "min_reported_cap_slack": 0.0,
  "vectorless_total_W": 0.06747,
  "net_switch_W": 0.0,
  "lib_range_warnings": 10
}
```

## 输入与关键产物 SHA-256

共 155 项，含 104 项系统输入、17 项 PPA 输入及关键输出，重复路径合并。路径相对工作区根目录。构建目录、临时文件名和日志时间会影响复跑指纹。仅比对同一构建的身份。

```text
b09abb7eec47539dde829096ca973a33b2d293d38f0902133ad2aaa6fab892dc  am-kernels/tests/riscv-tests/isa/macros/scalar/test_macros.h
ba35dda1e284b0d1c80834d003365b45ce8e4fa19ef7db26f62370f0e5b7d596  am-kernels/tests/riscv-tests/isa/rv64ua/amoadd_d.S
25f0d241ec1d89b39cad0a4c78d7db4a86e5598d046a6b155e393dac2137231f  am-kernels/tests/riscv-tests/isa/rv64ua/amoadd_w.S
40c8ad65640369fe94b41cdfa430641b9c42da825cbf6fbaf0084e27148315f2  am-kernels/tests/riscv-tests/isa/rv64ua/amoand_d.S
0bc73fb08f0e963359d568a00fbc793b783d6067c03520705f9399940e954875  am-kernels/tests/riscv-tests/isa/rv64ua/amoand_w.S
973ddbc32d40e7bf6029aeba0899691117931e1aed2203282b8917c3cf4f9e6e  am-kernels/tests/riscv-tests/isa/rv64ua/amomax_d.S
770a6fdf9135bbf79c27e3bdf0141dfecc9e08e881e308f0cad4364e5f185571  am-kernels/tests/riscv-tests/isa/rv64ua/amomax_w.S
8d70bcba9941ab36b1af180a79a19ca116d5f1bea7fc34d1261c14fdcc009c04  am-kernels/tests/riscv-tests/isa/rv64ua/amomaxu_d.S
ead48db6e0ed84584acdd6be02a7eba74b409d912ddea42241054b67d5b49892  am-kernels/tests/riscv-tests/isa/rv64ua/amomaxu_w.S
731577103b4278e89adbef738e4520b6cecfc2a033a4ca04edf749440456e190  am-kernels/tests/riscv-tests/isa/rv64ua/amomin_d.S
1d9ea0b234bd1c23cfeabddf1c10a4ac54f7d567b543579a4d6cf1eee6561e7f  am-kernels/tests/riscv-tests/isa/rv64ua/amomin_w.S
1e48da76f3ccfeabbbe67944793967b100f5af0cb7f69d20489d70f0cb22e99e  am-kernels/tests/riscv-tests/isa/rv64ua/amominu_d.S
23448b84f2e372c308782e1e26603a88e0ec986fd355e62efa93886f66165906  am-kernels/tests/riscv-tests/isa/rv64ua/amominu_w.S
2d37deb377acd9541e2cb40681efdf3b1877e50b42bec39a0c6ff5f22fdcaf9f  am-kernels/tests/riscv-tests/isa/rv64ua/amoor_d.S
5d66b3f8cffefbf25726a3f7e06225a699ef5633b79b70ec8a7edb3f7c4d64a1  am-kernels/tests/riscv-tests/isa/rv64ua/amoor_w.S
cfae2c7eb6bd47d78e820b8dbaa4bd6c30eaa6bf12297aac510269876edf6cab  am-kernels/tests/riscv-tests/isa/rv64ua/amoswap_d.S
45e3f21b2e6968df51f8b67ad9136369305a17fd4224e560f0b8c8093961b9b6  am-kernels/tests/riscv-tests/isa/rv64ua/amoswap_w.S
a9bda19d1132752af93762a9d2ee4b220f4f1ed5bdb2234a6787839681db86b2  am-kernels/tests/riscv-tests/isa/rv64ua/amoxor_d.S
82981243b16e091a43f675c27b3de5eeb7beebe704b747a1f40d3e3bdceaa6ba  am-kernels/tests/riscv-tests/isa/rv64ua/amoxor_w.S
cd86aa7977fdbe717580b27e3e283db98a38c513255eddb917515d604ec7a0a9  am-kernels/tests/riscv-tests/isa/rv64ua/lrsc.S
c4ae49f3d969ed40b76c7c2893450eb289dc6f581c4296013e0eae01169c80b6  nemu/configs/riscv64-ref_defconfig
90d995296e2dc5babe5d10ff9877453bf8f5c1b191a31809c158da9ba9e28b78  nemu/src/cpu/cpu-exec.c
50ea29771810d6ffa04e8197b67d125a230e226087030f9c16f951d2ab0ccf21  nemu/src/cpu/difftest/ref.c
248d2dfe7126bbfb469514420cbac8edda2e111a7363b897f335e0348eb80562  nemu/src/isa/riscv32/inst.c
35746f3e3c222b3d9c3c9ecc6fed50a539cdcbbd013287e3d241ab8e6855be4f  nemu/src/isa/riscv32/local-include/reg.h
50a1a46017cb9d43ef894c146814221ebc54078171fe48c3d74ffb7c00b2c631  nemu/src/isa/riscv32/reg.c
7a7d36581e63f67897464b0405b8c1c55c06bf1881dd22185854b7c336408bb7  nemu/src/isa/riscv32/system/intr.c
a7e1eec4ad60ab7f1e061d13c765b5d28c300b94c0ed3b3a3a2f2121b3084bd2  nemu/src/memory/paddr.c
cff1579e796520979ee0ab577cd36b531189ad551e483e87c6cc2b8ad29a0ea2  nemu/src/memory/vaddr.c
4b41245bd692bfdd430250f2bcc3d14b4c823765c883675f883f70e124fe840f  nemu/tests/m1_p5_priv.S
d5280e2e7363548de0b979b581de66fd256aeb79a9b3d0275dc8bb56cba09b5c  nemu/tests/m1_p5_tvm_tsr.S
d7f3e2e17d568cf525c25f1b69c6d2d13d4a6f6438671b290b11000595cd04ca  nemu/tests/m1_p6_atomic.S
f9f4b64fdadd56c84c2e68e813340bc97120f67285126a53cd599597a9329456  nemu/tests/m1_p9_ref.py
e16b7fc399b6c426f5294db749fb55be1c0b06cdb3b27b0de7d8658a241ad1b8  npc/ooo/Makefile
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/priv/check/compact/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/priv/check/compact/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/priv/check/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/priv/check/compact/test8.log
50f26c56bc7d74951025f15b8f7ab3dabefde73fef8c720ec5477736a46113de  npc/ooo/build/priv/check/img/atomic_jobs.bin
28346957563335fde106d691e994b249220f042cfd2f1cdf4214e36cf2cbe49c  npc/ooo/build/priv/check/img/atomic_probe.bin
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/priv/check/img/bug3_div.bin
277d6d570838949ca5ebd6851d5cd863873a1c7a92162d57221fad4edc4de26f  npc/ooo/build/priv/check/img/cache_data.bin
234d367fc8a9260497c7926d9d6bbf5b9d8d51602c6ae533a2f16caf6e7ff6c3  npc/ooo/build/priv/check/img/cache_probe.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/priv/check/img/lduse_fwd.bin
035e801dfb8a4317db1c0cd32108cba8ee6831a7b93aefacc2bed43e501adc56  npc/ooo/build/priv/check/img/m1_p5_priv.bin
151e84dc4c143143d525e05565409fb52e10ac48b22835dfd3e19f9e487ae438  npc/ooo/build/priv/check/img/m1_p5_tvm_tsr.bin
98b7c95a47fdd89b6c91ab3a20899cb75971565479b7ddbe2b19981e22a8e764  npc/ooo/build/priv/check/img/m1_p6_atomic.bin
be99841edd32b04651ab15c6e7758b08dcbc21a1847d140dd647d9cfbc215d41  npc/ooo/build/priv/check/img/priv_faults.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/priv/check/img/shift_fwd.bin
61161400daca5777ac3f019bf2c0f8d312d9d79c71fa4ca1c9738c50af4c53f3  npc/ooo/build/priv/check/img/ua_amoadd_d.bin
e6f53d2257574e0e8b1fb924d2aa81f6553f9d3576549c940c40bc6ac6628ec2  npc/ooo/build/priv/check/img/ua_amoadd_w.bin
27379de83220ddd28c330a85f641e3da14b55321c3006357a4e0b2cd592d4e02  npc/ooo/build/priv/check/img/ua_amoand_d.bin
20d5bc258864459167cdc8d701d723511c495a52e25a97cfca480df9c96ad5e2  npc/ooo/build/priv/check/img/ua_amoand_w.bin
dfa7395d86b94ceb04eb988498164afa16153aeff93ff606b5ee672413f6014f  npc/ooo/build/priv/check/img/ua_amomax_d.bin
bbbaa890653566524832e0d66f2b6c601156edc389218e5c8cd967e9b9fc2d7d  npc/ooo/build/priv/check/img/ua_amomax_w.bin
ef5404655c0dac8c9c22df4a1002bf8d4e1ace10bd4a6f566ed4204ca8e3f11e  npc/ooo/build/priv/check/img/ua_amomaxu_d.bin
b7d9ff0736b5aff439aabaa073ad18d218165d2b1efbec37239365459bb16ea2  npc/ooo/build/priv/check/img/ua_amomaxu_w.bin
f9d6d8dc4a05b454477944f04ca45643ccd39ebf3fa2b764e96d284db3028dc2  npc/ooo/build/priv/check/img/ua_amomin_d.bin
7228b88fb1b3e2e3d2c4d14d65fa1185d4786ac74a06d9b6371265e513c1efd5  npc/ooo/build/priv/check/img/ua_amomin_w.bin
2db254c42e0b42bb049b36dda2b94e4676102c4ad309e8d9655d6614a8775704  npc/ooo/build/priv/check/img/ua_amominu_d.bin
20c8eab52e18abcd513e8a98049cb9e9ebf074a5fee483e16bdc0c39de005c95  npc/ooo/build/priv/check/img/ua_amominu_w.bin
a5c9cefa08b0e4eb57ac44bcdc3194cda7a8a66b325cb04e7a2bf4f6383890ac  npc/ooo/build/priv/check/img/ua_amoor_d.bin
021cd09cc4afeff0efa6eb6ffc959c92ba6de067c9d15245d95827347f6e8617  npc/ooo/build/priv/check/img/ua_amoor_w.bin
2e1b4762d9a5ea344ebfd1bc51f830a6c29f7319f4f24600c4155139ecc2974d  npc/ooo/build/priv/check/img/ua_amoswap_d.bin
433daedd1c97a93335a825ab207dfba1bd265d6b0077ab9d3b91209869f3ea22  npc/ooo/build/priv/check/img/ua_amoswap_w.bin
f05f99646cd206835805ee65a56126d664aa19cfbd9c79ec2b21036044a872b8  npc/ooo/build/priv/check/img/ua_amoxor_d.bin
f83eb5eb5cc996b8f234e14d89fc6348962e1cf14a3506a7377d5882289256d2  npc/ooo/build/priv/check/img/ua_amoxor_w.bin
20bc0ff790e6bfdf1d2315935ec7ee8e542f1b340247a00b373bc1f48d10f0f7  npc/ooo/build/priv/check/img/ua_lrsc.bin
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/priv/check/legacy/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/priv/check/legacy/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/priv/check/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/priv/check/legacy/test8.log
d1ec48dfd372ad2e030e82d5793fcdecfb038ce671f6f0db3923bc00f4f87bf0  npc/ooo/build/priv/check/legacy_mdu.v
9c6086d6f066940426034aec0a4dafa1b06699f2072f232cbdcfb0bde18d587e  npc/ooo/build/priv/check/p2/old/Vp2_top
0454ecea511a05c61c654b0058e18fea21755acfe0fd4e2d9f1feebcab5768ac  npc/ooo/build/priv/check/p2/old_soc.v
222c8f72e3b1efdc6a8b9bf5ba0667858a62bf7a5f8765717d23f344391f0eb5  npc/ooo/build/priv/check/p2/ooo/Vp2_top
933fc51bc4fe76a4eb44405a2f69493f1e3fd7535034d62fc27b4dafdc24ecb8  npc/ooo/build/priv/check/p2/ooo_soc.v
bfe55318fbd32bbeb4fea0ff6acdcf637178773d39d9f502a530152be59971a2  npc/ooo/build/priv/check/priv/priv_irq.bin
e4698ba4312460470924b5baf5804f09495ef6453c2cb8d86d451e9f71c8c22b  npc/ooo/build/priv/check/priv/run-6fn2_zmt/inputs.json
3d232f6b4e3a727367f14ec41464f0c1421803818ab431ee378694b21ec59add  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p5_priv-0.trace
d9dc621fb3c693e39ccb4588dfd19f6cb1b2f776d2f09b2e8b84c3adeac83abe  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p5_priv-3.trace
53f923fa4c2c4fd5684d1679fb9defeea2487b462054b26278c6a8b3a340ae33  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p5_tvm_tsr-0.trace
d73d7e81a276de295572f93b2d94d5449667dd75cab791523bef0ee0b6be91e0  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p5_tvm_tsr-3.trace
b91562fcb2921ff572fb5ca95110651072584c0fee08424e7707c871a1daf74e  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p6_atomic-0.trace
e11b5949d68deb8fec060232079537fb8c7f1a60ea84da63ed0a705c73ee7dfa  npc/ooo/build/priv/check/priv/run-6fn2_zmt/m1_p6_atomic-3.trace
74b9621a589c6d6b0325e3201526fbff1eb8ac2e041d01970063a6f5b41ff9c0  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-cause.log
f15ef76776d1cc17c48ba097dc59d72193cd3917dcc2b0a91bcff170212d5be7  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-csr.log
a0b5d16adec5db2b817b03a52a926ecb55682db605f4235326af64d0d5d999b3  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-delegation.log
a41584b0d155b15ed08e34eca314ef8672e4e4118ac85652f51ad35407e3d20b  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-exit.log
2e90c0fbaf0e527ee1ac6f5f562a2af9bae847717484f9380dff24cb16dd8d50  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-mode.log
f54a2744a3329c8157dcc997b2449915adee8f39efb70ef4347edb4d5cbe02c5  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-return.log
365740392748013a47a9af3e5a5cbffbff60e567e1b3b651191c6066edb0a167  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-target.log
c3379d06c64fc7774a544fa85c27cedbd4b0ad46583e8b51412a875d48558785  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-bad-tval.log
8a7ec3cdd6e029badbfc6ed834fe4fe6d7b4fcccfdd4e45e13462e08f00c3ddc  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-mtip.check
aa9ec2a699d8acf3adfc76c206ba01aa157c1d7cb08ac672daf2a186cbbc2f98  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv-mtip.trace
8555fc4bbd53421093f08bb2626a6cb0bd84be0143b86778e8ab5d9bf93f9101  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv_faults-0.bus
6709bb1229599df3f4364c5ca862120ee1a94d55d9a33008626b5b5f3c0905e6  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv_faults-0.trace
5c6ac8860d6e461a4627cce475f80de7c00e7929637fe2d8f631f09d52bf3156  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv_faults-3.bus
420bc558c49ad5c04856a076f77261f81976bc18ef4a2fdb09ab0d1d26c57c4e  npc/ooo/build/priv/check/priv/run-6fn2_zmt/priv_faults-3.trace
838a54f4741de5846ff9ce1c268a7ba4ab3746454fe239ad5961b357c06af6fe  npc/ooo/build/priv/check/priv/run-6fn2_zmt/ref/ref.config
73a41e0ae5a0be4b079a0d187782a80b0329b0651cc421e7e99031ace5dfcdfd  npc/ooo/build/priv/check/priv/run-6fn2_zmt/ref/ref.so
fd90778cacbed54da113f81d195e897833d3b205856e80e6ba344aba100f1761  npc/ooo/build/priv/compare.log
18c01ed2b0b354b6cd3cea12e53967347dc69a8ac70f1d0679ab3ed93a55ae57  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/abc.sdc
00ef7117a70a26b26b0b1a484a1e27297a622212c2587f1c40b61e94c9e8b71b  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/ooo_core.pwr
f7378f6840ddead73ce211ae0801dc1329e910721bf42821efd0db69ab9f0ab6  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/ooo_core.rpt
b205d38ce2798d2926acefdb370b05263fdf7dfd0a084f586a15a3daed4e20a7  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/stat.txt
46b24598baf422b5808fbfef0cf1c0fa0e13d9b2a075286b42c18426e0d77e57  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/summary.json
31e80f7cf152681fa4f7d98ec38058ec1d215ad93a2ec9eb9f954a425c036107  npc/ooo/build/priv/core/ppa8/run-jk8b7h3q/synth.ys
26d76e94627cc3ecd6fae17ab8f51eed67785077bf0a47c58ebc19eef5fad91d  npc/ooo/build/priv/lint.log
92f52c91b8289ebb1095b8c00a1862129114772b1b7e580b39377807a8727288  npc/ooo/build/priv/ppa.log
2a2cb2706461ed0c77903e86d7cffdb3d860a81b698d51c439bbd8e0b9c2bf35  npc/ooo/build/priv/priv.log
d537c922a7e4758a9fdc41c0d5ba816d8d23557305be37f89ec0cc93bf353648  npc/ooo/ppa.py
3db2397e605da8a4ec372b05090b6f976c37935ac554383bc54cd188408818c2  npc/ooo/rtl/ooo_atomic.sv
5de672f0378570c663deb6603882cec3a55dd873494142242e6753e6500b0390  npc/ooo/rtl/ooo_cache_core.sv
95ded5b3e108977f969da8d6b35ecb6c0bcb3b3fb88c075d4f430b115cb55eec  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
167a0682019f2b9481779547421136ad292dd566f3afa493e2344f383aaa15a1  npc/ooo/rtl/ooo_priv.sv
db55424392b32cb7e771d46d789ff39239f67bb740f15074dc9740da3b747803  npc/ooo/rtl/ooo_ram_map.sv
dbd50c105ed8fb68dd40580fbc70e15359c98ecb4e10ecb37a6ab1a8a4171e85  npc/ooo/sim/atomic_tb.sv
c4fddfd8cb5cbab26a2c3e46a41797af8ba0c32c6f9e0a58d1c1a06cd4458914  npc/ooo/sim/cache_tb.sv
3e02d769b34ff5986d5d37b1cba9aec13e0cc7222daec9849eac3863968eabcd  npc/ooo/sim/exec_tb.sv
e96f69d037cd7d682c0ffff20734bc9203a20c4d5693a63f36a4d798be716df5  npc/ooo/sim/exec_vectors.py
63075e06020387ee3408897e45b17f7ad54185dd26c93d45afaf19911987da3e  npc/ooo/sim/priv_irq.S
3c7de10e9d3429e203834072f8d9049297219c094925c7dd733da1ddc3d3dfab  npc/ooo/sim/priv_irq_tb.sv
c7cd694d41f482ecc19225bfae414aa3bdc6e4f3c8df3cd0e210f959528fa13b  npc/ooo/sim/reference.h
d09ad4bc00ea250b9d8acda919be8f3cbceda89604fdc909db706c434ee9c0cf  npc/ooo/sim/tb.cpp
8db837a8f10da7d4144111a5e7069565b53f181f55ae947f4b66868a7c62cf4a  npc/ooo/system/atomic_cases.py
ea5b85a059ebc2ba07da17a62c62ab6c98149dfa055dd72a8d063fdda600af24  npc/ooo/system/atomic_jobs.c
1c415e8490f0c23e67f759797467bdfb7197e00b91b9c7409c2b636ae10ecb29  npc/ooo/system/atomic_oracle.py
d26195e86a2d8bde1ffcf279bfee2c14988b816b57d7f66d29eecbd3dbb3a7f7  npc/ooo/system/atomic_probe.S
693e17112b032b2d246804143067d9fb2e0e9c14b3789c41a728486d3813bb80  npc/ooo/system/axi.h
51d8287440e86356b22a84454ffe187c96eb462518ae4d3722b15b91d6ead32f  npc/ooo/system/axi_test.cpp
6e8f978d57d13381ffb57c094ac2510f8b411ec6610033e3cd4d6d5d7bff682f  npc/ooo/system/cache_probe.S
7534bb44b26d8241857984ea9b2cacfbd0fb6904539e56f281c9484cd5e5624c  npc/ooo/system/oracle.py
429eda4f41da7f83451ebff92cf5212fa352b4d2b6be2da36eedd988c0d5f4a0  npc/ooo/system/p2_top.sv
3339791ad53c19604e0538a6f508442fb7661388688d68279395e16d1a0a97a4  npc/ooo/system/priv_cases.py
60ae65018f76b85cb3c294b3d9eced169da09439503c23c3b326bf3ef43a80b0  npc/ooo/system/priv_faults.S
1bce3f8fdbc27e7a9acc66eff6abaab8f0f0ce4dc9b9bed9f951e230f9ad0f2a  npc/ooo/system/priv_oracle.py
e2772d83830c0719d95a1487a3d2eba34b250b8e3bf8257069aa898efbb6afec  npc/ooo/system/riscv_test.h
291a6351580fbcd3b0c55b8d2880edb209e9406b084e5cb44b76fe4e60949bd3  npc/ooo/system/run.py
e985890c4f9f8bc2fabc82bd22d6f472e49d04e63a850e85665f38cfd02bcb8b  npc/ooo/system/tb_system.cpp
e4faf7b122a461c3c74bd2e7b991842aea0477cfeb63d25b3c8ef38acba7d6be  npc/verif/tb_signatures.h
c00dc72b582594999159c911aa315d6b4bac661a74eefd0ffe01113b13da53ab  npc/verif/tests/bug3_div.S
24494d6d0cffc126967e433a5a2fc50a13394975e995faf1cc7398476821f209  npc/verif/tests/cache_data.S
c6e88dae0efbac8669c071317e3ff8959aba34a16cb89b0d4dfc06b18d69ba7e  npc/verif/tests/lduse_fwd.S
c9cdac1981f38fefe4d19ec01c5ed1710cbd8ff53de95626194d4e148763876c  npc/verif/tests/shift_fwd.S
0c5cef5f64b059252fab675cff3fb6043f5782bc2fb769d3bd958da46a1b4291  npc/vsrc/ysyx_22040750.v
99bdaf0e96a3a2f3fbb8014e0cd2c13f8973a4e26c92bd45f587bb444f1ca9e3  yosys-sta/bin/iEDA
2efd0b32eb580e4e60e72fc0575bb3bc69aac907c91d908442e4ae6d7fe55895  yosys-sta/pdk/nangate45/lib/Nangate45_typ.lib
9e6b02f172d2d3b5f04cfb6d5ab0d185b35390aa32a006be6109b59da7ca4659  yosys-sta/scripts/common.tcl
373f5a6f604274ceb522890d23a185251d409d4cfc6913c1a3502bce96134b99  yosys-sta/scripts/default.sdc
c816ed4213a11a356495d3d4b70f2e2ca6f049a442d8307909e1c5919d8e21bc  yosys-sta/scripts/pdk/nangate45.tcl
883a09356da46b6d4a18975a453dcaec0aaa07c30faeb86f06f4d05604436a94  yosys-sta/scripts/sta.tcl
```
