# OOO-P3 · 平台与固件复现及证据

2026-12-24 · [本单元实测](../README.md) · [平台接口](../../../../../../ooo/README.md#platform) · [Sv39 基线](../../sv39/evidence/README.md)

根仓 `ooo@05c19bedfef11955c3a23d67ee357baa6fbf1ed0` 加第四单元工作树。使用本机现有交叉工具链、dtc、fdtget、Verilator、Icarus、Yosys 和 iEDA。riscv-tests@d4451102，yosys-sta@72495ad。未改外部源码，未执行整机自动提交钩子。

## 复现

下列命令退出 0。构建目录位于 npc/ooo，平台记录为 `build/platform/check/platform/run-z9ue5siz`，系统回归为 `build/platform/check/sv39/run-26cxrk8t`，核本体报告为 `build/platform/core/ppa8/run-n6gug7jm`。复跑生成新的独立目录。平台启动需要只读的本地 P8 产物，默认目录为 `npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware`，可用 FW_DIR 指定同一版本。原固件与仿真产物未纳入 Git。

```bash
cd npc/ooo
make BUILD=build/platform/check lint
make BUILD=build/platform/check DIV=legacy lint
for cfg in 0 1; do
  verilator --lint-only --top-module ooo_cache_core --assert -GPLATFORM=$cfg rtl/*.sv build/platform/check/legacy_mdu.v
  yosys -q -p "read_verilog -sv rtl/*.sv build/platform/check/legacy_mdu.v; hierarchy -check -top ooo_cache_core -chparam PLATFORM $cfg; proc; opt; check -assert"
done
make BUILD=build/platform/check JOBS=8 sv39
make BUILD=build/platform/check JOBS=8 compare
make BUILD=build/platform/check JOBS=8 platform
make BUILD=build/platform/check OUT=build/platform/core DIV=compact PLATFORM=1 ppa8
```

[运行器](../../../../../../ooo/platform/run.py)在两档延迟下分别启动新进程执行三个程序。每个固件进程限制 2 亿拍，每个边界程序限制 10 万拍。初试固件上限为 2,000 万拍，已输出版本标识但未完成初始化，保留原镜像与 RTL 并放宽仿真上限后通过。正式运行与先前独立运行的 6 份 trace、6 份 bus、6 份 events 和 6 份 uart 逐字节一致。

[镜像检查器](../../../../../../ooo/platform/images.py)使用 P8 manifest.json 记录的 FW_JUMP bin 和 ELF 指纹，另核对 ELF 各 LOAD 的文件部分、BSS 边界、入口及 DTB。bin 大小 532,832 字节，RX 段 0x80000000 起 325,568 字节，RW 段 0x80080000 起文件 8,544 字节、内存 24,544 字节。与 0x80200000 的探针无重叠。DTB 从 0x82200000 开始，含 32 KiB 扩展空间。

## 实跑摘录

```text
[PASS] UART/RAM delay=0
[PASS] UART/RAM delay=3
[PASS] image negatives 13
bounds-0 [PASS] cycle=4176 fence.i=1 uart_reads=0 uart_writes=0 tx=0 signature=600d
bounds-3 [PASS] cycle=8835 fence.i=1 uart_reads=0 uart_writes=0 tx=0 signature=600d
translated-0 [PASS] cycle=1221 fence.i=1 uart_reads=1 uart_writes=1 tx=0 signature=600d
translated-3 [PASS] cycle=2133 fence.i=1 uart_reads=1 uart_writes=1 tx=0 signature=600d
firmware-0 [PASS] cycle=48333703 fence.i=3 uart_reads=2367 uart_writes=2371 tx=2363 signature=600d
firmware-3 [PASS] cycle=86965392 fence.i=3 uart_reads=2367 uart_writes=2371 tx=2363 signature=600d
[PASS] trace and console negatives 11
delay=0 [PASS] bounds retired=824 traps=43 returns=43 transfers=30 time/mtime=[877, 882, 905, 912] terminal=EBREAK
delay=0 [PASS] translated retired=196 traps=12 returns=13 pte_reads=36 terminal=EBREAK
delay=0 [PASS] OpenSBI CSR probes=34 S-entry=48277698 FENCE.I=11->22 deadline=48329324 MTIP=48329324 STIP=48330538 resume=0x802000d0 RX=K TX=2363B
delay=3 [PASS] bounds retired=824 traps=43 returns=43 transfers=30 time/mtime=[2104, 2109, 2180, 2187] terminal=EBREAK
delay=3 [PASS] translated retired=196 traps=12 returns=13 pte_reads=36 terminal=EBREAK
delay=3 [PASS] OpenSBI CSR probes=34 S-entry=86902358 FENCE.I=11->22 deadline=86957416 MTIP=86957416 STIP=86959542 resume=0x802000d0 RX=K TX=2363B
```

## 固件、取指与中断

`.trace` 为 CPU 事件，十六进制。启动桩至固件入口记录所有事件，固件初始化只保留陷入、FENCE.I、MRET。进入 S 后保留全部事件，含固件陷入处理。下列来自 firmware-3.trace。M 态 CSR 探测另由[检查器](../../../../../../ooo/platform/verify.py)逐项核对。每个 `.bus` 为全程 AXI 握手。

```text
5d R 30000014 28067 0 0 0 0 0 3 0 0
a7 R 80000000 50433 8 0 0 0 0 3 0 0
10850 R 800005a8 100f 0 0 0 0 0 3 0 0
259d85 R 800005a8 100f 0 0 0 0 0 3 0 0
52e060c R 8001b740 30200073 0 0 0 0 0 3 0 0
52e0656 R 80200000 10017073 0 0 0 0 0 1 0 0
52e07c5 R 80200280 b00513 a b 0 0 0 1 0 0
52e081c S 0 0 0 1600513 80200280 f 0
52e1981 R 80200064 100f 0 0 0 0 0 1 0 0
52e19cb R 80200068 218000ef 1 8020006c 0 0 0 1 0 0
52e1a15 R 80200280 1600513 a 16 0 0 0 1 0 0
52e1a23 R 8020007c c0102473 8 52e1a18 0 0 0 1 0 0
52e1ac5 T 802000a8 73 0 0 0 0 9 1 0 80000440
52e3995 S 0 0 0 52edd68 2004000 ff 0
52e404d R 800005a0 30200073 0 0 0 0 0 3 0 0
52edd72 T 802000d0 0 0 0 0 0 8000000000000007 1 0 80000440
52ee5bf R 800005a0 30200073 0 0 0 0 0 3 0 0
52ee5c0 T 802000d0 0 0 0 0 0 8000000000000005 1 1 80200200
52ee6b6 T 80200240 73 0 0 0 0 9 1 0 80000440
52ef32e S 0 0 0 ffffffffffffffff 2004000 ff 0
52ef684 R 800005a0 30200073 0 0 0 0 0 3 0 0
52ef692 R 80200258 10200073 0 0 0 0 0 1 0 0
52efb0d R 80200130 b4503 a 4b 0 0 0 1 0 0
52efc36 S 0 0 0 600d f000100 ff 0
52efc90 T 80200300 100073 0 80200300 0 0 3 1 1 80200200
```

同次运行的 firmware-3.events 末十行。列为 cycle、pc、a0、a1、satp、mtime、mtimecmp、MTIP、同步开始、同步完成、主 RAM 0x80200280 的指令字。复位占前十拍。按每拍比较 time、mtime 和 MTIP 电平，事件文件仅在入口、同步、比较值变化与陷入时采样。

```text
52e0656 80200000 0 82200000 0 52e064c ffffffffffffffff 0 0 0 b00513
52e08a9 80200064 b 82200000 0 52e089f ffffffffffffffff 0 1 0 b00513
52e1980 80200064 b 82200000 0 52e1976 ffffffffffffffff 0 0 1 1600513
52e1ac5 802000a8 52edd68 82200000 0 52e1abb ffffffffffffffff 0 0 0 1600513
52e3998 80036cfc 52edd68 2004000 0 52e398e 52edd68 0 0 0 1600513
52edd72 802000d0 0 0 0 52edd68 52edd68 1 0 0 1600513
52ee5c0 802000d0 0 0 0 52ee5b6 52edd68 1 0 0 1600513
52ee6b6 80200240 ffffffffffffffff 0 0 52ee6ac 52edd68 1 0 0 1600513
52ef331 80036cfc ffffffffffffffff 2004000 0 52ef327 ffffffffffffffff 0 0 0 1600513
52efc90 80200300 0 0 0 52efc86 ffffffffffffffff 0 0 0 1600513
```

## 反例与回归

- 旧门控复现。在生成的 soc.v 独立副本中只把 `.I_pc_ready(cpu_pc_ready)` 改成 `.I_pc_ready(cpu_pc_ready && cpu_pc != 0)`，保持其余代码不变。使用 `make BUILD=build/platform/check BOARD=build/platform/gated JOBS=8 platform-model` 编译此副本。执行 `build/platform/gated/obj/Vp2_top build/platform/gated/blocked 0 build/platform/check/platform/translated.bin --translated` 返回 1，报 watchdog timeout。末次退休为 0x3000010c 的 SFENCE.VMA，之后只有 0x80000000 的 PTE 读与 0xcf 响应。旧门控副本 SHA-256 为 `d802ef10044d1f8f911868f5c4a49bb9a8a854a6735470375d0988edf08984e4`，失败轨迹为 `6590160eec93754b0c18a7ef5594529c41ab80a02d4dcab560d027350b85a667`。修复后同位置的 FENCE.I 在 0x165 拍启动，0x204 拍完成，0x205 拍退休。
- 镜像负控覆盖固件或 ELF 摘要不符、BSS 重叠、LOAD 内容不符、截断 DTB、UART/计时器/时基/RAM 属性错误、探针与 DTB 重叠、Flash 越界、空探针和无效复位指令。失败原因见 `image-negatives/results.json`。
- 检查器负控覆盖物理写地址、PTE 地址、同步指令、STIP、重取指令、RX、交接参数、脏行写回、MTIP、TX 和固件标识。每次要求抛出指定原因，见 `rejected.json`。
- 与 `build/sv39/check/sv39/run-l9iq0z2j` 递归按相对路径比较，201 个 .trace 和 169 个 .bus 全部一致。下列为回归与核本体 PPA 摘录。时序依据为 500 MHz、Nangate45 典型库、布局前内部路径，功耗为无波形估值。

```text
PASS cache bridge cases=11
[PASS] AXI delay=0
[PASS] AXI delay=3
PASS atomic port cases=6
PASS priv IRQ MTIP=2 SSIP=1 AMO=2 SC-fail=2 xRET=5
PASS Sv39 PTW reset=2 access-errors=6 SC=2
PASS Sv39 IRQ MTIP=3 fetch-PTE=11 AMO=2 A/D-writes=3 xRET=4
[PASS] system and native NEMU file checks
PASS execute=9610 mdu=3250 div/rem latency=64
ROB=4 negative control PASS (bad retirement rejected)
ROB=8 negative control PASS (bad retirement rejected)
PASS execute=9610 mdu=3250 div/rem latency=64
ROB=4 negative control PASS (bad retirement rejected)
ROB=8 negative control PASS (bad retirement rejected)
*.trace 201 201 201 differences []
*.bus 169 169 169 differences []
sv39 120 mismatch []
ppa 18 mismatch []
{"rob_depth": 8, "divider": "compact", "platform": true, "clock_MHz": 500, "cells": 39420, "area_um2": 70728.602, "setup_endpoint": "_73231_:D", "path_delay_ns": 3.864, "setup_slack_ns": -1.905, "internal_setup_MHz": 256.102, "min_reported_cap_slack": 0.002, "vectorless_total_W": 0.06799, "net_switch_W": 0.0, "lib_range_warnings": 10}
```

## 输入与关键产物 SHA-256

实测核对 120 项系统回归输入、18 项综合输入、48 项平台输入和 15 项检查脚本。含关键产物按路径合并共 222 项。以下路径相对工作区根目录，随机目录名、构建路径和时间戳会影响复跑产物的指纹。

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
679f41bc1fa75629938fc058e6a1851a339d3289d8a01f7cf08d27e647d1bfc2  nemu/src/isa/riscv32/system/mmu.c
a7e1eec4ad60ab7f1e061d13c765b5d28c300b94c0ed3b3a3a2f2121b3084bd2  nemu/src/memory/paddr.c
cff1579e796520979ee0ab577cd36b531189ad551e483e87c6cc2b8ad29a0ea2  nemu/src/memory/vaddr.c
4b41245bd692bfdd430250f2bcc3d14b4c823765c883675f883f70e124fe840f  nemu/tests/m1_p5_priv.S
d5280e2e7363548de0b979b581de66fd256aeb79a9b3d0275dc8bb56cba09b5c  nemu/tests/m1_p5_tvm_tsr.S
d7f3e2e17d568cf525c25f1b69c6d2d13d4a6f6438671b290b11000595cd04ca  nemu/tests/m1_p6_atomic.S
f9f4b64fdadd56c84c2e68e813340bc97120f67285126a53cd599597a9329456  nemu/tests/m1_p9_ref.py
904ed48470c0212ae3520dc162c409f233856694c09d50ae52832b306d0b0af0  npc/ooo/Makefile
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/platform/check/compact/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/platform/check/compact/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/platform/check/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/platform/check/compact/test8.log
50f26c56bc7d74951025f15b8f7ab3dabefde73fef8c720ec5477736a46113de  npc/ooo/build/platform/check/img/atomic_jobs.bin
28346957563335fde106d691e994b249220f042cfd2f1cdf4214e36cf2cbe49c  npc/ooo/build/platform/check/img/atomic_probe.bin
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/platform/check/img/bug3_div.bin
277d6d570838949ca5ebd6851d5cd863873a1c7a92162d57221fad4edc4de26f  npc/ooo/build/platform/check/img/cache_data.bin
234d367fc8a9260497c7926d9d6bbf5b9d8d51602c6ae533a2f16caf6e7ff6c3  npc/ooo/build/platform/check/img/cache_probe.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/platform/check/img/lduse_fwd.bin
035e801dfb8a4317db1c0cd32108cba8ee6831a7b93aefacc2bed43e501adc56  npc/ooo/build/platform/check/img/m1_p5_priv.bin
151e84dc4c143143d525e05565409fb52e10ac48b22835dfd3e19f9e487ae438  npc/ooo/build/platform/check/img/m1_p5_tvm_tsr.bin
98b7c95a47fdd89b6c91ab3a20899cb75971565479b7ddbe2b19981e22a8e764  npc/ooo/build/platform/check/img/m1_p6_atomic.bin
be99841edd32b04651ab15c6e7758b08dcbc21a1847d140dd647d9cfbc215d41  npc/ooo/build/platform/check/img/priv_faults.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/platform/check/img/shift_fwd.bin
2573c6a85ffc66a1aa3584301c5f7eca8bc9d0b19e98186c12a98d63110b96cf  npc/ooo/build/platform/check/img/sv39.bin
a236d127cfe80ee883b6b03f90911619f790ee0fa0a0c355efd232d602ec6766  npc/ooo/build/platform/check/img/sv39_alias.bin
ba3b95a77abd464cecef800df15c00886381993e19223e7dbd414db56c602ac8  npc/ooo/build/platform/check/img/sv39_faults.bin
61161400daca5777ac3f019bf2c0f8d312d9d79c71fa4ca1c9738c50af4c53f3  npc/ooo/build/platform/check/img/ua_amoadd_d.bin
e6f53d2257574e0e8b1fb924d2aa81f6553f9d3576549c940c40bc6ac6628ec2  npc/ooo/build/platform/check/img/ua_amoadd_w.bin
27379de83220ddd28c330a85f641e3da14b55321c3006357a4e0b2cd592d4e02  npc/ooo/build/platform/check/img/ua_amoand_d.bin
20d5bc258864459167cdc8d701d723511c495a52e25a97cfca480df9c96ad5e2  npc/ooo/build/platform/check/img/ua_amoand_w.bin
dfa7395d86b94ceb04eb988498164afa16153aeff93ff606b5ee672413f6014f  npc/ooo/build/platform/check/img/ua_amomax_d.bin
bbbaa890653566524832e0d66f2b6c601156edc389218e5c8cd967e9b9fc2d7d  npc/ooo/build/platform/check/img/ua_amomax_w.bin
ef5404655c0dac8c9c22df4a1002bf8d4e1ace10bd4a6f566ed4204ca8e3f11e  npc/ooo/build/platform/check/img/ua_amomaxu_d.bin
b7d9ff0736b5aff439aabaa073ad18d218165d2b1efbec37239365459bb16ea2  npc/ooo/build/platform/check/img/ua_amomaxu_w.bin
f9d6d8dc4a05b454477944f04ca45643ccd39ebf3fa2b764e96d284db3028dc2  npc/ooo/build/platform/check/img/ua_amomin_d.bin
7228b88fb1b3e2e3d2c4d14d65fa1185d4786ac74a06d9b6371265e513c1efd5  npc/ooo/build/platform/check/img/ua_amomin_w.bin
2db254c42e0b42bb049b36dda2b94e4676102c4ad309e8d9655d6614a8775704  npc/ooo/build/platform/check/img/ua_amominu_d.bin
20c8eab52e18abcd513e8a98049cb9e9ebf074a5fee483e16bdc0c39de005c95  npc/ooo/build/platform/check/img/ua_amominu_w.bin
a5c9cefa08b0e4eb57ac44bcdc3194cda7a8a66b325cb04e7a2bf4f6383890ac  npc/ooo/build/platform/check/img/ua_amoor_d.bin
021cd09cc4afeff0efa6eb6ffc959c92ba6de067c9d15245d95827347f6e8617  npc/ooo/build/platform/check/img/ua_amoor_w.bin
2e1b4762d9a5ea344ebfd1bc51f830a6c29f7319f4f24600c4155139ecc2974d  npc/ooo/build/platform/check/img/ua_amoswap_d.bin
433daedd1c97a93335a825ab207dfba1bd265d6b0077ab9d3b91209869f3ea22  npc/ooo/build/platform/check/img/ua_amoswap_w.bin
f05f99646cd206835805ee65a56126d664aa19cfbd9c79ec2b21036044a872b8  npc/ooo/build/platform/check/img/ua_amoxor_d.bin
f83eb5eb5cc996b8f234e14d89fc6348962e1cf14a3506a7377d5882289256d2  npc/ooo/build/platform/check/img/ua_amoxor_w.bin
20bc0ff790e6bfdf1d2315935ec7ee8e542f1b340247a00b373bc1f48d10f0f7  npc/ooo/build/platform/check/img/ua_lrsc.bin
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/platform/check/legacy/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/platform/check/legacy/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/platform/check/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/platform/check/legacy/test8.log
d1ec48dfd372ad2e030e82d5793fcdecfb038ce671f6f0db3923bc00f4f87bf0  npc/ooo/build/platform/check/legacy_mdu.v
7fa6e8a362ffba42f791d1d0e34963a5e65546f89ad7458617638c12856e7a5e  npc/ooo/build/platform/check/p2/axi_test
069b54377db8a13f9c92a07f39c2600564e14d84c429ac8f1dceebc1baf8faa1  npc/ooo/build/platform/check/p2/old/Vp2_top
0454ecea511a05c61c654b0058e18fea21755acfe0fd4e2d9f1feebcab5768ac  npc/ooo/build/platform/check/p2/old_soc.v
ff476b0be7db615ebb476cee7ccc890f6f23be4030339a0b1e8274edd59fcd56  npc/ooo/build/platform/check/p2/ooo/Vp2_top
933fc51bc4fe76a4eb44405a2f69493f1e3fd7535034d62fc27b4dafdc24ecb8  npc/ooo/build/platform/check/p2/ooo_soc.v
0d5f4ca65c20754a44a0165c5b8f86569619178eb06c54f5b3bf61bd3c49955b  npc/ooo/build/platform/check/platform/boot.bin
e4fbd6521471ab0ac6486ff8da57e72f6334de32092a909ceae3c2e90f7f2e50  npc/ooo/build/platform/check/platform/bounds.bin
2c2bb6e482f0e720953145d242b29471a1b53d3dc5d18f55d13df6103824f6fb  npc/ooo/build/platform/check/platform/obj/Vp2_top
62acd2a45a8f413c96a403ff5189275ab8151edb9fc3b7551841e936cb354b0f  npc/ooo/build/platform/check/platform/ooo.dtb
22a0f626e680fc6bf31182cdb6a75404649129c4292fbd70db7e87941a370df9  npc/ooo/build/platform/check/platform/probe.bin
ebce96fb834b467b9455e9b7454596862645046787375db233fe6a2019eea087  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-0.bus
94e62e76c08c72ee96998f31b73428dbfe0d78c578f5ff48c5db550f07e02e67  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-0.events
632f2258dff5801c21461f0f78442e6ae9eb9cef66a77fef6a5a7e7ae482bcf8  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-0.log
5d222418cc7c6ef0c241f58833f15b44d715d99940fd44ff7a97a819e1f406b3  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-0.trace
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-0.uart
77c9a88664f80316dcdb5823ae244519a15e27d721478ef881c461585fa4e102  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-3.bus
8cdd862ceca1fa85bf2df4ed780c990988c4870d593f91fd89fc03fee7ec8f4f  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-3.events
b8c4b39ce8910b2d3b6fd1755287d7621ae8819fcaf94b57f8abef27cdcfbecf  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-3.log
f368ccd871a39af91d54d93926c59f6bb24b1faa80aa55f96f36747b90376672  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-3.trace
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  npc/ooo/build/platform/check/platform/run-z9ue5siz/bounds-3.uart
023842f0be95d30aa1c98df7cdbdcb3b14387f3860e32d6cd7511e7ae9d12da6  npc/ooo/build/platform/check/platform/run-z9ue5siz/checks.json
ec63ac0538b56c7cbe139f58bd3ad38709690adcea24edc3e8d65c641c40156c  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-0.bus
3a975ada69fdd0c300722e4ed8824a47718e6ad7b105abecc5b88814237d89ec  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-0.events
1121f56378a6335425dc5c251d5de29f4e17b7c49e382b9dd8461dfe5f5bbb5c  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-0.log
88d0bc182c504cb71ca67edac6c38a286939675c1b6ad0eaddc5a20e0bd9f408  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-0.trace
d8c162c8b3e38ab77792367caf72d293ce01f0fa4003e2d00bbdf1c98a314ea6  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-0.uart
bed7157953449af28251bc0d831cbf853f5e2cedae9f34042b154e7104348ca8  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-3.bus
e5d56be489f2f33fdbf004a1efe6b102aa0fe1f3098845c4677d392a21dd8563  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-3.events
b3008d76299bd97a5d53613a3caf6a6a84f3027828dc1f6887523931e50f081c  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-3.log
98e90e9ba566e607f5e418ad1f968381515907468838e58e207772fbb5fe8e5b  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-3.trace
d8c162c8b3e38ab77792367caf72d293ce01f0fa4003e2d00bbdf1c98a314ea6  npc/ooo/build/platform/check/platform/run-z9ue5siz/firmware-3.uart
d06d3b80c69686077fe9556f19592316e8be923df749557c6f842fa453f15092  npc/ooo/build/platform/check/platform/run-z9ue5siz/image-negatives/results.json
24491d183add49a63874c451db07a326b558326422fd9e7fb0de540056fbf3c9  npc/ooo/build/platform/check/platform/run-z9ue5siz/inputs.json
fc7841065b517bf311da067049dc1463768524d91ec07ac35c4cb9e58adafa92  npc/ooo/build/platform/check/platform/run-z9ue5siz/layout.json
d200a159d35cf77e3668f3f71d9e167e46f4c10fae2d7fe1aa916d932e3d8c05  npc/ooo/build/platform/check/platform/run-z9ue5siz/rejected.json
62c89520b5f339a6034046864b74965d58132444eadca2447565bfa6d8e2b360  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-0.bus
921bb0c31d3ef297b8b0d8bab1b7f20d9357d455998ac61b4e38ae81ebcafd3b  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-0.events
7a7d808c076aacdda1e370746dc4670d8e8a2023345f521bd634d55328bf671b  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-0.log
045f9564682808d7d84fedc5ff2448613285be8a0c0d683168fd0307098e8d08  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-0.trace
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-0.uart
7be074e8e9ef7d00cb7ad5b3093b1a35a786f5ae87af8282892641b1e45081d4  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-3.bus
64cc4f5b53e0022da4141fa356525d20b74bf502dff3a75601ec332b4e203c54  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-3.events
44a5edb7a2415631a2caa2c7d9afa06ce70d01eaa76a28acd4bbe0edbbab5048  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-3.log
6c5e26828034e1ccc12f5e870201fd77e85446ac49b62f75df02b220d4eff1e1  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-3.trace
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  npc/ooo/build/platform/check/platform/run-z9ue5siz/translated-3.uart
0165fe488eb33e55b55c6fbc1fe552de7535f5710028e07988ee893b91adaf9b  npc/ooo/build/platform/check/platform/run-z9ue5siz/verified.log
9f5bcd71ce61fb69d32b6449da8fc9b1e6d2008494067cae7821d8c8a1f40006  npc/ooo/build/platform/check/platform/soc.v
08af2ef75fa61f2592c6dec72cbcf4e7d9fd46e2014d423e50d82f3ae676b9d1  npc/ooo/build/platform/check/platform/translated.bin
15be80e364a33bc55805e7aa9ac91e9b744f1cfe74e45389c2dc9e4ca53e5344  npc/ooo/build/platform/check/platform/uart_test
bfe55318fbd32bbeb4fea0ff6acdcf637178773d39d9f502a530152be59971a2  npc/ooo/build/platform/check/priv/priv_irq.bin
ba83f545b545f13abf2a12d93808024bb3da7c934bc36d70d41941c78e955ea2  npc/ooo/build/platform/check/sv39/run-26cxrk8t/inputs.json
838a54f4741de5846ff9ce1c268a7ba4ab3746454fe239ad5961b357c06af6fe  npc/ooo/build/platform/check/sv39/run-26cxrk8t/ref/ref.config
a03b52904b6b74821c2724d79f308ec4892e1866cc54c8c4d5439809d456ae6c  npc/ooo/build/platform/check/sv39/run-26cxrk8t/ref/ref.so
90c1cff05461179e29c6ef3caf679b40bf6eb86a4345220305fa73a34a979e70  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39-0.bus
02a02c19d3c8bd0f37cd3e6a899dbfa7ec56d6c9ca5fe6a019e494b8f2eeb0d9  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39-0.trace
b6f1038a8ca17faef955f3005d7c43d7b591506d34d48d2f83a8a84837b9b8b3  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39-3.bus
2068844f3720f7ad796d21d775c058419e59d6fbb38fa5ddf35286f3cc41fc14  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39-3.trace
89b87e18e568385c4da6f901aef0b2d19ea6b4dc4afe02a095abf4048509f583  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_alias-0.bus
ee194388e783ae252ad9975839f3712f01516b61a0d990aa613924d8a1fc41c1  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_alias-0.trace
79eb4ef22cdc8e4e34cf5a564402ecda0da9b51cfba85e41ce7511df48e72488  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_alias-3.bus
8b61560c2b3b38367c3efaf8b8e237562c9dc6de53bf44a63d6c60afdf11f785  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_alias-3.trace
9c9c842da0b3db69acbacc2162b98686e35a38646e595696010458cd34f4ced2  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_faults-0.bus
c03d772acc3497d8245e763eed22f9f09b5727809a74f1b71d993b072facd47e  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_faults-0.trace
254cd33038f054d89cbde51e595f850d6d7e438e197caf6c76dec18039019a5a  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_faults-3.bus
33eba2c8778c698d39754f5891024462c8496d691954096b25320388f21e11c2  npc/ooo/build/platform/check/sv39/run-26cxrk8t/sv39_faults-3.trace
baf62b189c1cbed871f40ef356062da0dce0fc76f64acd51dee727c8601acb2a  npc/ooo/build/platform/check/sv39/sv39_irq.bin
a450babf74ce1cfc15276c091059fde0af22f7299996d5413ccef5a22566d597  npc/ooo/build/platform/compare.log
18c01ed2b0b354b6cd3cea12e53967347dc69a8ac70f1d0679ab3ed93a55ae57  npc/ooo/build/platform/core/ppa8/run-n6gug7jm/abc.sdc
7f35ae9f04e107cab8a1c77fb4e2119aaa3db018bf3c950a26e283371425fb13  npc/ooo/build/platform/core/ppa8/run-n6gug7jm/summary.json
12e1786a1ae379414e225ee2b44736be6f837a041c4f7b73b1c7d483fa33137d  npc/ooo/build/platform/core/ppa8/run-n6gug7jm/synth.ys
48eddee664c41a54ea9009145e9b5720853a391c6047bd0da5d3eb21f75ae8ed  npc/ooo/build/platform/equivalence.log
dce5758cc855d22d336f62eea58c7c06bbd12813e97165eb0dd46385352db8ef  npc/ooo/build/platform/final.log
b83fca02f5568be90ce14f35f9d98a1f2e3f09716f38d10536c15499a75895a8  npc/ooo/build/platform/lint.log
a7070b9f016b5f1ba0b3fec3004d304f93fc2d193f037adfc25f27fe38f0be89  npc/ooo/build/platform/ppa.log
51fc3ceb9f0322bb4de84250938a1b3ca9895e0eb038873b1678354d0d50f747  npc/ooo/build/platform/sv39.log
67f6714942d54834ce19a5b102341f67a95ea6555c50725226ab7b91cf71e105  npc/ooo/platform/boot.S
5126ea54c146079f1a932a4b26f3a94d063761b19fbedf0eb7985ff12cec9f7d  npc/ooo/platform/bounds.S
ed39f16be4508274e5de588ee484590b65b93cd3b8622a4b98b8a5d2a84a01b8  npc/ooo/platform/bounds.py
b3273f2b08ae0889ddcdba25e1b297f38e5a9f0275542438d5acd1b290a9b948  npc/ooo/platform/images.py
984a092ba342c9e56b0b03b2acb42202ea016b3691ab7fc68bd8dfe4b95d1a94  npc/ooo/platform/model.cpp
ee57d444ddfecaa42dc65cc64f251176c71e80c10afcbc9c7cbf9d44c015d7d3  npc/ooo/platform/ooo.dts.S
22fcf079f5c5e0a70be39045abf3920d5f2ace6ce2d8023d0a36b28b81b252c1  npc/ooo/platform/probe.S
6f498ccbc4a864fbb8cd0687b667cc4832eefacd0ae6cdc7fb3c00f0b8cc918c  npc/ooo/platform/run.py
61a198448b17900af199f27fe4d035be49d8de20b3b8c8d200c001494d689d3f  npc/ooo/platform/soc.py
5b7cd7ff4b820fd4e9066ff69d7f28071214c0cf48941b3c4b7c5cadf3239990  npc/ooo/platform/translated.S
7f1f6024f3ebb4bfcacf379bdf6efc111931cfd7c9feec6e6f88e0d332819893  npc/ooo/platform/translated.py
596d7d05a7a6fd3dfb32d9008834619571d90a31be80447c6d181a04956ad607  npc/ooo/platform/uart.h
3168da4b3130532ba28e02ea0732ddfe6b6fc8824e78927e0b185c6524da60b7  npc/ooo/platform/uart_test.cpp
c3fdc8bbf82cce7b2ac0f8bfb487273d49b2541e71a26b75c348f11d4afe1d2f  npc/ooo/platform/verify.py
ef3cc5814426144959a213fba6976678a4952517b2692c06b7e7e0188a6338f2  npc/ooo/ppa.py
f19d98743edbb79ccd3f2902b6a6f087e3bd88dc34d2ade0f1ba6e77d8f3f1c0  npc/ooo/rtl/ooo_atomic.sv
2e4d05a25a2e50f1d1a2a67bde37d438a4d566f1aa4b9596a052d012ba9f013c  npc/ooo/rtl/ooo_cache_core.sv
544de6aa7c4f51288d8a793abca401c69207306f5728c79a775272be2c63dd64  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
01be0cb18bf6f89aaf7ac3498590c684bc5851fe71dd180e98e2ea699ecaa0ba  npc/ooo/rtl/ooo_priv.sv
1fce360d9a4fd8d0a4d1416e4b00a83115486f21005940b6bac0a1f2258ac079  npc/ooo/rtl/ooo_ram_map.sv
c8ba8c68d0a3506a4dc66e79ec312f5455ba253ee42b822f6a052ff3615fcc54  npc/ooo/rtl/ooo_sv39.sv
9323c7fff651af539083b9f84344de0b5de86d112cf36439acd8cf01ccc42bca  npc/ooo/sim/atomic_tb.sv
c4fddfd8cb5cbab26a2c3e46a41797af8ba0c32c6f9e0a58d1c1a06cd4458914  npc/ooo/sim/cache_tb.sv
3e02d769b34ff5986d5d37b1cba9aec13e0cc7222daec9849eac3863968eabcd  npc/ooo/sim/exec_tb.sv
e96f69d037cd7d682c0ffff20734bc9203a20c4d5693a63f36a4d798be716df5  npc/ooo/sim/exec_vectors.py
63075e06020387ee3408897e45b17f7ad54185dd26c93d45afaf19911987da3e  npc/ooo/sim/priv_irq.S
07ecfb7552fbb7f58c66ebe71d31dc6a9afde569c651ed2808f347f8a1618d05  npc/ooo/sim/priv_irq_tb.sv
c7cd694d41f482ecc19225bfae414aa3bdc6e4f3c8df3cd0e210f959528fa13b  npc/ooo/sim/reference.h
493106106abce1a8eebd55cd43992452132229ddd20ac55a664944f03c668600  npc/ooo/sim/sv39_irq.S
002dd25d45db89dd6dae8b920633fc7e12f97e6389d0a057f6c1a505cf242c5d  npc/ooo/sim/sv39_irq_tb.sv
c00e2f238c7a3c1194022450870a86c07795611009d1609b3446e726e98285ee  npc/ooo/sim/sv39_ptw_tb.sv
d09ad4bc00ea250b9d8acda919be8f3cbceda89604fdc909db706c434ee9c0cf  npc/ooo/sim/tb.cpp
8db837a8f10da7d4144111a5e7069565b53f181f55ae947f4b66868a7c62cf4a  npc/ooo/system/atomic_cases.py
ea5b85a059ebc2ba07da17a62c62ab6c98149dfa055dd72a8d063fdda600af24  npc/ooo/system/atomic_jobs.c
1c415e8490f0c23e67f759797467bdfb7197e00b91b9c7409c2b636ae10ecb29  npc/ooo/system/atomic_oracle.py
d26195e86a2d8bde1ffcf279bfee2c14988b816b57d7f66d29eecbd3dbb3a7f7  npc/ooo/system/atomic_probe.S
2ed2363ebb14700511ca54e78694601a8756ea11f53dc46ce23b4df244bab45f  npc/ooo/system/axi.h
51d8287440e86356b22a84454ffe187c96eb462518ae4d3722b15b91d6ead32f  npc/ooo/system/axi_test.cpp
6e8f978d57d13381ffb57c094ac2510f8b411ec6610033e3cd4d6d5d7bff682f  npc/ooo/system/cache_probe.S
76c96d0f87653f30eee223f2106c8620db9493e1feca20c3e95231cb44914d3b  npc/ooo/system/observe.h
7534bb44b26d8241857984ea9b2cacfbd0fb6904539e56f281c9484cd5e5624c  npc/ooo/system/oracle.py
2ade58561dcf931a6c76fec22f7e20d7037db6e117c0a87ed86bdee49dfb2525  npc/ooo/system/p2_top.sv
3339791ad53c19604e0538a6f508442fb7661388688d68279395e16d1a0a97a4  npc/ooo/system/priv_cases.py
60ae65018f76b85cb3c294b3d9eced169da09439503c23c3b326bf3ef43a80b0  npc/ooo/system/priv_faults.S
0271a9afa3939f1b0302746d069bf22d7b9575ad68ebb60dc940fcec263ba84f  npc/ooo/system/priv_oracle.py
e2772d83830c0719d95a1487a3d2eba34b250b8e3bf8257069aa898efbb6afec  npc/ooo/system/riscv_test.h
b423cd9887394e3e287da58ef0587829e3066d7cf87e322994d4a22af9aa0dd2  npc/ooo/system/run.py
9c68ad70ca52399374504a041d3aca25ff09fddd2f16ec65ff4f8fc7793be6c3  npc/ooo/system/sv39.S
d25b657ba9f8c2b485bce85fb8cf5cbacd6d23de8559a0882a9ee44a04134468  npc/ooo/system/sv39_cases.py
73eedcb21bb00947bcd86473d72c143cb72cee1ca9efb84dcc16c3f3bf738972  npc/ooo/system/sv39_faults.S
da2545245425faadb428c839c6c7069bbd14f80371e3d707f2e52a9da7c4868f  npc/ooo/system/sv39_faults.py
5ac486291c6a6342286b5fae62a07a9c549b384744586e3728ee0e1f5ece1ec0  npc/ooo/system/sv39_oracle.py
e97fe6665fa09b9c133ad86d275bf35a66a153b23ae0964cc1f69741600b4777  npc/ooo/system/tb_system.cpp
b519f20634cb103e3712f827eb1933d6b618de874faf493c3fdb1b97ccc71f68  npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.bin
a1b28fe4b0903e54031f836ac21bcbec52c9b4f8c3edda79700120bbd2942b36  npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.elf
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
