# OOO-P3 单核 A 复现与证据

2026-12-24 · [实测与范围](../README.md) · [构建和事件格式](../../../../../ooo/README.md#atomic) · [P2 对照](../../ooo-p2/evidence/README.md)

根仓 ooo@1666738436f57d6b48f632a0fd6684b88e01b556 加本单元修改。riscv-tests 位于 am-kernels/tests/riscv-tests，版本 d44511022b356a341a2430cfd65f894b77c35f36。仅使用 isa/rv64ua 和 isa/macros/scalar/test_macros.h，未使用或改写本机有改动的 env/p。原核、嵌套仓、NEMU 的默认配置和产物保留。Python 3.12.3、G++ 与 riscv64-linux-gnu-gcc 13.3.0、Icarus 12.0、Verilator 5.050、Yosys 0.33，yosys-sta@72495ad 的本地 iEDA 和 Nangate45 典型库。

## 复现

在现有工作区从根目录进入。各条退出 0。与 make 默认目录隔离，复跑时可以另选 BUILD。system 和 atomic 每次各自新建运行目录、隔离构建无设备 REF。后者同时执行 system 的检查，包含旧核的部分仅使用 P2 共同镜像。

```bash
cd npc/ooo
make BUILD=build/p3/check lint
make BUILD=build/p3/check DIV=legacy lint
verilator --lint-only --top-module ooo_cache_core --assert rtl/*.sv build/p3/check/legacy_mdu.v
yosys -q -p 'read_verilog -sv rtl/*.sv build/p3/check/legacy_mdu.v; hierarchy -check -top ooo_cache_core; proc; opt; check -assert'
make BUILD=build/p3/check JOBS=8 compare
make BUILD=build/p3/check JOBS=8 system
make BUILD=build/p3/check JOBS=8 atomic
make BUILD=build/p3/check OUT=build/p3/core DIV=compact ppa8
```

本轮保留 build/p3 中的 lint、compare、system、atomic 和 ppa 日志。system 的 check/p2/run-fyp_nqi3 核对 41 项输入，atomic 的 check/p3/run-_8ih1vsk 核对 86 项，core/ppa8/run-_72icxne 核对 16 项。已清理早期的试编译、临时轨迹和替换前的对拍及综合副本。build、.agent 和 PROJECT_OVERVIEW.md 仍为本地忽略资料。

## 正例、异常与负控摘录

P1 模块向量每版 9610 条执行、3250 条乘除，四份整核日志与 P2 同指纹。P2 的 10 行对拍摘要逐行等于留存版本，8 个异常和 18 个负控继续通过。下方摘录来自 atomic.log。新程序两档延迟的周期编号从 0 开始，前 10 拍复位。EBREAK 独立终止，不计入退休条数。

```text
PASS cache bridge cases=11
[PASS] AXI delay=0
[PASS] AXI delay=3
PASS atomic port cases=6
[PASS] ooo lr-2-high-alias pc=0x30000004 cause=5
[PASS] ooo sc-3-flash pc=0x30000004 cause=7
[PASS] ooo amo-3-misaligned-flash pc=0x30000008 cause=6
[PASS] atomic op/order/width/address combinations=264
[PASS] atomic atomic_probe.bin retired=1911 atomics=310 lr=38 sc_ok=26 sc_fail=20 amo=226 terminal=EBREAK delay=0 cycle=7931 written=1393B
[PASS] atomic op/order/width/address combinations=264
[PASS] atomic atomic_probe.bin retired=1911 atomics=310 lr=38 sc_ok=26 sc_fail=20 amo=226 terminal=EBREAK delay=3 cycle=16468 written=1393B
[PASS] atomic atomic_jobs.bin retired=488 atomics=130 lr=33 sc_ok=32 sc_fail=0 amo=65 terminal=EBREAK delay=0 cycle=1807 written=540B
[PASS] atomic atomic_jobs.bin retired=488 atomics=130 lr=33 sc_ok=32 sc_fail=0 amo=65 terminal=EBREAK delay=3 cycle=3669 written=540B
[PASS] rejected wrong-ua-width
[PASS] atomic ua_lrsc.bin retired=6208 atomics=2055 lr=1025 sc_ok=1025 sc_fail=3 amo=2 terminal=EBREAK delay=0 cycle=18768 written=4116B
[PASS] atomic ua_lrsc.bin retired=6208 atomics=2055 lr=1025 sc_ok=1025 sc_fail=3 amo=2 terminal=EBREAK delay=3 cycle=34586 written=4116B
[PASS] system and native NEMU file checks
```

延迟 3 时，atomic_probe 的 AMOSWAP.W 在十六进制周期 1e6–1ea 完成。掩码 f 选择低字，读出的高字 12345678 保持，旧低字符号扩展后返回 x5。

```text
1e6 L 0 0 0 0 80000000 f 0
1e7 l 0 0 0 1234567880000005 0 0 0
1e8 S 0 0 0 7ffffff3 80000000 f 0
1e9 s 0 0 0 0 0 0 0
1ea R 300000c4 874a2af 5 ffffffff80000005 0 0 0
```

以下为同档延迟的总线末次写入，周期为十进制，依次来自 atomic_probe、atomic_jobs、ua_lrsc。

```text
16461 W 0xf000100 0 0x600d 0xff 1
3517 W 0xf000100 0 0x2cb0 0xff 1
34579 W 0xf001ff8 0 0x600d 0xff 1
```

下列错误是对已通过的轨迹逐项注错后的预期结果，检查器须返回 1 且给出匹配的拒绝原因。另将 AMOADD.W 轨迹按 AMOADD.D 核对，必须拒绝。终检独立复核 36 份标准 AMO 轨迹的操作与宽度，以及两档 lrsc 的 LR/SC 数量。

```text
[FAIL] atomic event 28 REF pc=0x300000c4 memory sequence=Ll expected=LlSs
[FAIL] atomic event 28 REF pc=0x300000c4 memory sequence=LlSsSs expected=LlSs
[FAIL] atomic event 28 REF pc=0x300000c4 memory sequence=LlS expected=LlSs
[FAIL] atomic event 4 REF pc=0x30000064 memory sequence=Ss expected=-
[FAIL] atomic event 28 REF pc=0x300000c4 load response=0x80000004 expected=0x80000005
[FAIL] atomic event 28 REF pc=0x300000c4 store data=0x7ffffff2 expected=0x7ffffff3
[FAIL] atomic event 28 REF pc=0x300000c4 x5 RTL=0xffffffff80000004 REF=0xffffffff80000005
```

## 同配方核本体 PPA

仅比较相同配置的内部路径。500 MHz 未收敛。网络开关项为零，无波形估算不可当作程序的实际功耗。

```text
{"rob_depth": 8, "divider": "compact", "clock_MHz": 500, "cells": 30518, "area_um2": 55927.298, "setup_endpoint": "_59384_:D", "path_delay_ns": 3.912, "setup_slack_ns": -1.953, "internal_setup_MHz": 252.999, "min_reported_cap_slack": 0.002, "vectorless_total_W": 0.05557, "net_switch_W": 0.0, "lib_range_warnings": 10}
```

## 输入与关键产物 SHA-256

共 112 项，均为根目录相对路径，包含 atomic 的 86 项原始输入和额外的回归记录、日志、轨迹与产物。新建运行目录、编译路径和日志时间可改变产物指纹。只在同次构建内检查模型、镜像与 REF 身份。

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
1f39c9964be5cc00d9aa28e1e1b1cde4b72e651e77c3d6ed181788b27d0d94f7  nemu/.config
c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57  nemu/build/riscv64-nemu-interpreter
e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972  nemu/build/riscv64-nemu-interpreter-so
c4ae49f3d969ed40b76c7c2893450eb289dc6f581c4296013e0eae01169c80b6  nemu/configs/riscv64-ref_defconfig
50ea29771810d6ffa04e8197b67d125a230e226087030f9c16f951d2ab0ccf21  nemu/src/cpu/difftest/ref.c
248d2dfe7126bbfb469514420cbac8edda2e111a7363b897f335e0348eb80562  nemu/src/isa/riscv32/inst.c
a7e1eec4ad60ab7f1e061d13c765b5d28c300b94c0ed3b3a3a2f2121b3084bd2  nemu/src/memory/paddr.c
cff1579e796520979ee0ab577cd36b531189ad551e483e87c6cc2b8ad29a0ea2  nemu/src/memory/vaddr.c
f9f4b64fdadd56c84c2e68e813340bc97120f67285126a53cd599597a9329456  nemu/tests/m1_p9_ref.py
804e8123fe347167d6b5f66741ebe5e853d554cade7ecc3679bbe510ebb2e670  npc/ooo/Makefile
f521d54ea8c61e64d8d0f735495df22a8661923cffb8ab697836cb5d9b75452e  npc/ooo/build/p3/atomic.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/p3/check/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/p3/check/compact/test8.log
50f26c56bc7d74951025f15b8f7ab3dabefde73fef8c720ec5477736a46113de  npc/ooo/build/p3/check/img/atomic_jobs.bin
28346957563335fde106d691e994b249220f042cfd2f1cdf4214e36cf2cbe49c  npc/ooo/build/p3/check/img/atomic_probe.bin
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/p3/check/img/bug3_div.bin
277d6d570838949ca5ebd6851d5cd863873a1c7a92162d57221fad4edc4de26f  npc/ooo/build/p3/check/img/cache_data.bin
234d367fc8a9260497c7926d9d6bbf5b9d8d51602c6ae533a2f16caf6e7ff6c3  npc/ooo/build/p3/check/img/cache_probe.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/p3/check/img/lduse_fwd.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/p3/check/img/shift_fwd.bin
61161400daca5777ac3f019bf2c0f8d312d9d79c71fa4ca1c9738c50af4c53f3  npc/ooo/build/p3/check/img/ua_amoadd_d.bin
e6f53d2257574e0e8b1fb924d2aa81f6553f9d3576549c940c40bc6ac6628ec2  npc/ooo/build/p3/check/img/ua_amoadd_w.bin
27379de83220ddd28c330a85f641e3da14b55321c3006357a4e0b2cd592d4e02  npc/ooo/build/p3/check/img/ua_amoand_d.bin
20d5bc258864459167cdc8d701d723511c495a52e25a97cfca480df9c96ad5e2  npc/ooo/build/p3/check/img/ua_amoand_w.bin
dfa7395d86b94ceb04eb988498164afa16153aeff93ff606b5ee672413f6014f  npc/ooo/build/p3/check/img/ua_amomax_d.bin
bbbaa890653566524832e0d66f2b6c601156edc389218e5c8cd967e9b9fc2d7d  npc/ooo/build/p3/check/img/ua_amomax_w.bin
ef5404655c0dac8c9c22df4a1002bf8d4e1ace10bd4a6f566ed4204ca8e3f11e  npc/ooo/build/p3/check/img/ua_amomaxu_d.bin
b7d9ff0736b5aff439aabaa073ad18d218165d2b1efbec37239365459bb16ea2  npc/ooo/build/p3/check/img/ua_amomaxu_w.bin
f9d6d8dc4a05b454477944f04ca45643ccd39ebf3fa2b764e96d284db3028dc2  npc/ooo/build/p3/check/img/ua_amomin_d.bin
7228b88fb1b3e2e3d2c4d14d65fa1185d4786ac74a06d9b6371265e513c1efd5  npc/ooo/build/p3/check/img/ua_amomin_w.bin
2db254c42e0b42bb049b36dda2b94e4676102c4ad309e8d9655d6614a8775704  npc/ooo/build/p3/check/img/ua_amominu_d.bin
20c8eab52e18abcd513e8a98049cb9e9ebf074a5fee483e16bdc0c39de005c95  npc/ooo/build/p3/check/img/ua_amominu_w.bin
a5c9cefa08b0e4eb57ac44bcdc3194cda7a8a66b325cb04e7a2bf4f6383890ac  npc/ooo/build/p3/check/img/ua_amoor_d.bin
021cd09cc4afeff0efa6eb6ffc959c92ba6de067c9d15245d95827347f6e8617  npc/ooo/build/p3/check/img/ua_amoor_w.bin
2e1b4762d9a5ea344ebfd1bc51f830a6c29f7319f4f24600c4155139ecc2974d  npc/ooo/build/p3/check/img/ua_amoswap_d.bin
433daedd1c97a93335a825ab207dfba1bd265d6b0077ab9d3b91209869f3ea22  npc/ooo/build/p3/check/img/ua_amoswap_w.bin
f05f99646cd206835805ee65a56126d664aa19cfbd9c79ec2b21036044a872b8  npc/ooo/build/p3/check/img/ua_amoxor_d.bin
f83eb5eb5cc996b8f234e14d89fc6348962e1cf14a3506a7377d5882289256d2  npc/ooo/build/p3/check/img/ua_amoxor_w.bin
20bc0ff790e6bfdf1d2315935ec7ee8e542f1b340247a00b373bc1f48d10f0f7  npc/ooo/build/p3/check/img/ua_lrsc.bin
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/p3/check/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/p3/check/legacy/test8.log
6d44a9354a0e69ba69fb960734f73cd08f4b34b238f4fb610d6f5cda4bf20b62  npc/ooo/build/p3/check/p2/old/Vp2_top
0454ecea511a05c61c654b0058e18fea21755acfe0fd4e2d9f1feebcab5768ac  npc/ooo/build/p3/check/p2/old_soc.v
77cefb58a1f1f28a6d28936eceb82195ff1e2098e8745c742dbe8d7248afa7fe  npc/ooo/build/p3/check/p2/ooo/Vp2_top
a7ed48ce981a88dc564c1a27338a77c3850f2db27dee460037b30f11a8e836c7  npc/ooo/build/p3/check/p2/ooo_soc.v
209823c71a1ee91bbe4c7b3b9e6edf260f002d472159890f21c3d1c115f9f8e8  npc/ooo/build/p3/check/p2/run-fyp_nqi3/inputs.json
d38050d4b45c2401d93a739c225123a2a2401db868836bf645d28ba4683071a8  npc/ooo/build/p3/check/p3/run-_8ih1vsk/atomic_jobs-3.bus
e39140bf297801e42779786da851ec997e4683a51a72bc349ee949fcfd221d88  npc/ooo/build/p3/check/p3/run-_8ih1vsk/atomic_jobs-3.trace
5ad56200f3db26fd78028dc822e651a14ecd967fc955ff3803e0c79d58142045  npc/ooo/build/p3/check/p3/run-_8ih1vsk/atomic_probe-3.bus
72edbdb6c5acd8306d9f696b87dc64a9633f6028c2331f9faf2172fdfed7ec22  npc/ooo/build/p3/check/p3/run-_8ih1vsk/atomic_probe-3.trace
40a84d5fcf63b11c5498d36ce086f40af56c42c06fa017a4cd7c7afec3fa4635  npc/ooo/build/p3/check/p3/run-_8ih1vsk/inputs.json
838a54f4741de5846ff9ce1c268a7ba4ab3746454fe239ad5961b357c06af6fe  npc/ooo/build/p3/check/p3/run-_8ih1vsk/ref/ref.config
f2ac2ea98fd8adba9b3d627c02673a5c6e2ebf5fd872af90aa64d3dbc85ae331  npc/ooo/build/p3/check/p3/run-_8ih1vsk/ref/ref.so
d050b2cb744c8caeeedca5582399abf391b86a0ed6735f29fb7fbda00743fc70  npc/ooo/build/p3/check/p3/run-_8ih1vsk/ua_lrsc-3.bus
3ad4969406ce57162df4410cfadf35b25396e89426fbcc51924d2fe2fbf6d9c3  npc/ooo/build/p3/check/p3/run-_8ih1vsk/ua_lrsc-3.trace
423937f6d280a0b0e8e5111637c157b7256f888d8b35ecb67fcc37350d1f60df  npc/ooo/build/p3/compare.log
61908a20544f0b8fb63c50b1d9cc032dfe6f6a2052f0a99acf5c7caacacc7316  npc/ooo/build/p3/core/ppa8/run-_72icxne/summary.json
ddbcd9c32a5c1e75c4b25e0bb2e0063f2c8d425c4926ad3376669c9f1fe7b2b7  npc/ooo/build/p3/lint.log
3d8475dd2b0269e81875a10d6a6546ae00a8162d8c20a0560807d522b24b5b53  npc/ooo/build/p3/ppa.log
05de9a0c6f84a5aa4348d066d2fcfbec2492e3e53f8a4459de2755d376e0b658  npc/ooo/build/p3/system.log
d537c922a7e4758a9fdc41c0d5ba816d8d23557305be37f89ec0cc93bf353648  npc/ooo/ppa.py
3db2397e605da8a4ec372b05090b6f976c37935ac554383bc54cd188408818c2  npc/ooo/rtl/ooo_atomic.sv
f88ff727244311b52fde845e2c796a760d3103584aa1ff98c7816ba2845ffa07  npc/ooo/rtl/ooo_cache_core.sv
7dde88ffd74f97f8f3bfc2ddfa859777a663d626e1b1241b95bf5f7e767d5166  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
db55424392b32cb7e771d46d789ff39239f67bb740f15074dc9740da3b747803  npc/ooo/rtl/ooo_ram_map.sv
b6ac337b23c0ec4276cbeea2ef95ea358ad33a9eea620de35231a4f4d12ab129  npc/ooo/sim/atomic_tb.sv
ba7647c2921260eeee2fbaf9ba23fdc13454569005e5bbe87fcea41e7fe7dafd  npc/ooo/sim/cache_tb.sv
3e02d769b34ff5986d5d37b1cba9aec13e0cc7222daec9849eac3863968eabcd  npc/ooo/sim/exec_tb.sv
e96f69d037cd7d682c0ffff20734bc9203a20c4d5693a63f36a4d798be716df5  npc/ooo/sim/exec_vectors.py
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
80acce7e8395bb61c9716ecfddedea416a4b50a4172048aed7bdef262de505e2  npc/ooo/system/p2_top.sv
e2772d83830c0719d95a1487a3d2eba34b250b8e3bf8257069aa898efbb6afec  npc/ooo/system/riscv_test.h
6db3cebb4229de4c3c4f6e022104186eca5c98ab23640fbfe5a5cf9968d0c205  npc/ooo/system/run.py
8f139cfea3ff78b23418a7c96010d80ff3e3dec06dc78d3e8209d3f844bbcb1f  npc/ooo/system/tb_system.cpp
e4faf7b122a461c3c74bd2e7b991842aea0477cfeb63d25b3c8ef38acba7d6be  npc/verif/tb_signatures.h
c00dc72b582594999159c911aa315d6b4bac661a74eefd0ffe01113b13da53ab  npc/verif/tests/bug3_div.S
24494d6d0cffc126967e433a5a2fc50a13394975e995faf1cc7398476821f209  npc/verif/tests/cache_data.S
c6e88dae0efbac8669c071317e3ff8959aba34a16cb89b0d4dfc06b18d69ba7e  npc/verif/tests/lduse_fwd.S
c9cdac1981f38fefe4d19ec01c5ed1710cbd8ff53de95626194d4e148763876c  npc/verif/tests/shift_fwd.S
0c5cef5f64b059252fab675cff3fb6043f5782bc2fb769d3bd958da46a1b4291  npc/vsrc/ysyx_22040750.v
```
