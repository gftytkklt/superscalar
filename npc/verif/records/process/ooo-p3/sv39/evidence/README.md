# OOO-P3 · Sv39 复现与证据

2026-12-24 · [实测与限制](../README.md) · [接口](../../../../../../ooo/README.md#sv39) · [特权单元基线](../../priv/evidence/README.md)

根仓 `ooo@a772c82dacb6dc634bd74c09a0d0f0c3e047bb06` 加第三单元工作树。使用本地工具链、工作区 NEMU、riscv-tests@d4451102 与 yosys-sta@72495ad。无安装，未使用整机自动提交钩子。

## 复现命令

以下命令退出 0。最后一次系统运行目录为 `build/sv39/check/sv39/run-l9iq0z2j`，综合目录为 `build/sv39/core/ppa8/run-uwtuh3mt`。两者每次都会新建独立目录。日志在 `build/sv39/`。

```bash
cd npc/ooo
make BUILD=build/sv39/check lint
make BUILD=build/sv39/check DIV=legacy lint
verilator --lint-only --top-module ooo_cache_core --assert rtl/*.sv build/sv39/check/legacy_mdu.v
yosys -q -p 'read_verilog -sv rtl/*.sv build/sv39/check/legacy_mdu.v; hierarchy -check -top ooo_cache_core; proc; opt; check -assert'
make BUILD=build/sv39/check JOBS=8 compare
make BUILD=build/sv39/check JOBS=8 sv39
make BUILD=build/sv39/check OUT=build/sv39/core DIV=compact ppa8
```

单测入口为 `make BUILD=build/sv39/check ptw-unit` 及 `make BUILD=build/sv39/check sv39-unit`。复位修复前的遍历器指纹为 `cdc0db0cde238970b42756b6d62b3e52d5ad1bb9d0347c23bde02823b908d33c`。同一份测试中，READ 时 request=1、write=0，UPDATE 时 request=1、write=1，均在复位采样边沿泄漏请求，vvp 返回 1。修复后两次都采到 request=write=0，下拍无残留结果。

## 终检摘录

系统回归包含 45 个预期拒绝项。新增 10 项在下方逐项列出。前六项对篡改轨迹要求检查子进程返回 1 且失败原因为预期字段，后四项由定向检查器在进程内抛出指定原因的 ValueError。程序结果按每次运行计。

```text
PASS cache bridge cases=11
[PASS] AXI delay=0
[PASS] AXI delay=3
PASS atomic port cases=6
PASS priv IRQ MTIP=2 SSIP=1 AMO=2 SC-fail=2 xRET=5
PASS Sv39 PTW reset=2 access-errors=6 SC=2
PASS Sv39 IRQ MTIP=3 fetch-PTE=11 AMO=2 A/D-writes=3 xRET=4
[PASS] sv39 sv39.bin retired=367 traps=10 returns=12 pte_reads=360 ad_writes=13 terminal=EBREAK delay=0 cycle=5901 written=680B
[PASS] sv39 sv39.bin retired=367 traps=10 returns=12 pte_reads=360 ad_writes=13 terminal=EBREAK delay=3 cycle=12990 written=680B
[PASS] rejected sv39 pte-read
[PASS] rejected sv39 ad-write
[PASS] rejected sv39 failed-sc
[PASS] rejected sv39 pte-addr
[PASS] sv39 sv39_alias.bin retired=367 traps=10 returns=12 pte_reads=360 ad_writes=13 terminal=EBREAK delay=0 cycle=5901 written=680B
[PASS] sv39 sv39_alias.bin retired=367 traps=10 returns=12 pte_reads=360 ad_writes=13 terminal=EBREAK delay=3 cycle=12990 written=680B
[PASS] rejected sv39 alias-result
[PASS] rejected sv39 alias-store
[PASS] sv39 sv39_faults.bin retired=852 traps=39 returns=40 pte_reads=498 terminal=EBREAK delay=0 cycle=7992 written=200B
[PASS] sv39 sv39_faults.bin retired=852 traps=39 returns=40 pte_reads=498 terminal=EBREAK delay=3 cycle=15585 written=200B
[PASS] rejected sv39 fault-tval
[PASS] rejected sv39 fault-cause
[PASS] rejected sv39 sfence
[PASS] rejected sv39 satp
[PASS] system and native NEMU file checks
```

## 关键轨迹

下列事件取自延迟 3 拍的原始文件，字段见[轨迹格式](../../../../../../ooo/README.md#sv39)。第一段来自 sv39-3.trace。第一条 S 态 LD 观察到本次取指刚更新的根 PTE。失败 SC 只置 A，未发出显式写。最后是修改页表、同步和新旧物理页的两次读。

```text
a18 W 0 0 0 4f 80000000 ff 0
a19 w 0 0 0 0 0 0 0
a1d P 0 0 0 0 80000010 ff 0
a1e p 0 0 0 20000007 0 0 0
a20 W 0 0 0 20000047 80000010 ff 0
a21 w 0 0 0 0 0 0 0
a22 L 0 0 0 0 80000000 ff 0
a23 l 0 0 0 4f 0 0 0
a24 R 3000017c 43303 6 4f 0 0 0 1 0 0
d47 P 0 0 0 0 80002008 ff 0
d8e p 0 0 0 20004007 0 0 0
d90 W 0 0 0 20004047 80002008 ff 0
d91 w 0 0 0 0 0 0 0
d93 R 300001c8 1809b2af 5 1 0 0 0 1 0 0
293d S 0 0 0 20004807 80002000 ff 0
29eb s 0 0 0 0 0 0 0
29ec R 30000368 54b023 0 0 0 0 0 1 0 0
29ee P 0 0 0 0 80000000 ff 0
2a9b p 0 0 0 4f 0 0 0
2aa0 R 3000036c 12090073 0 0 0 0 0 1 0 0
2af7 W 0 0 0 20004847 80002000 ff 0
2af8 w 0 0 0 0 0 0 0
2af9 L 0 0 0 0 80012000 ff 0
2ba6 l 0 0 0 2a 0 0 0
2ba7 R 30000370 93283 5 2a 0 0 0 1 0 0
2ba9 P 0 0 0 0 80000000 ff 0
2bf0 p 0 0 0 4f 0 0 0
2bf5 R 30000374 2a00f93 1f 2a 0 0 0 1 0 0
2bf7 P 0 0 0 0 80000000 ff 0
2bf8 p 0 0 0 4f 0 0 0
2bfd R 30000378 2bf29e63 0 0 0 0 0 1 0 0
2bff P 0 0 0 0 80000000 ff 0
2c00 p 0 0 0 4f 0 0 0
2c05 P 0 0 0 0 80000008 ff 0
2c06 p 0 0 0 20000401 0 0 0
2c08 P 0 0 0 0 80001008 ff 0
2c09 p 0 0 0 20000801 0 0 0
2c0b P 0 0 0 0 80002008 ff 0
2c52 p 0 0 0 200040c7 0 0 0
2c54 L 0 0 0 0 80010000 ff 0
2c9b l 0 0 0 b 0 0 0
2c9c R 3000037c 9b283 5 b 0 0 0 1 0 0
```

以下分别截取同址和别名版的成功 SC。最后一级页表读相差 8 字节，命中同一物理字。两份镜像逐字节只差偏移 0x221 的最高位，即 SC 的 rs1 低位。

```text
168c P 0 0 0 0 80002000 ff 0
16d3 p 0 0 0 200040c7 0 0 0
16d5 S 0 0 0 9 80010000 ff 0
171d s 0 0 0 0 0 0 0
171e R 30000220 1879332f 6 0 0 0 0 1 0 0
```

```text
168c P 0 0 0 0 80002008 ff 0
16d3 p 0 0 0 200040c7 0 0 0
16d5 S 0 0 0 9 80010000 ff 0
171d s 0 0 0 0 0 0 0
171e R 30000220 1879b32f 6 0 0 0 0 1 0 0
```

另在新进程用相同 REF 直接跑别名镜像，确认参考模型的行为差异。把 run 目录替换为本次结果即可复现。这个检查只用于解释配对试验。

```bash
PYTHONPATH=system python3 -B - <<'PYTHON'
from pathlib import Path
from oracle import Ref
root = Path('build/sv39/check')
ref = Ref((root/'sv39/run-l9iq0z2j/ref/ref.so').resolve(), (root/'img/sv39_alias.bin').read_bytes())
for i in range(500):
    pc, x = ref.state()
    if pc == 0x30000700:
        print(f'EBREAK pc={pc:#x} steps={i} a0={x[10]} signature={ref.read(0xf000100,8).hex()}')
        assert x[10] == 1 and ref.read(0xf000100,8) == bytes(8)
        break
    ref.lib.difftest_exec(1)
    if pc == 0x30000220:
        print(f'SC pc={pc:#x} LR.va={x[18]:#x} SC.va={x[19]:#x} result={ref.state()[1][6]}')
        assert ref.state()[1][6] == 1
else:
    raise ValueError('timeout')
PYTHON
```

```text
SC pc=0x30000220 LR.va=0x40200000 SC.va=0x40201000 result=1
EBREAK pc=0x30000700 steps=142 a0=1 signature=0000000000000000
init difftest at port 0
```

以下来自 sv39_faults-3.trace。摘录部分异常、取指映射切换的每条退休指令和最终签名。完整预期表见[定向检查器](../../../../../../ooo/system/sv39_faults.py)。

```text
bd4 T 30000300 93b03 0 40000000 0 0 5 1 0 30000e00
dde T 30000340 93023 0 40000000 0 0 7 1 0 30000e00
f10 T 40001000 0 0 40001000 0 0 1 1 0 30000e00
108e T 300003c0 93b03 0 40001000 0 0 5 1 0 30000e00
2b13 T 30000a00 93b03 0 c0000000 0 0 5 1 0 30000e00
2c96 T 30000a40 93023 0 c0000000 0 0 7 1 0 30000e00
2e19 T 30000a80 93023 0 c0200000 0 0 7 1 0 30000e00
2f96 T c0400000 0 0 c0400000 0 0 1 1 0 30000e00
3546 T 30000c00 93b03 0 4000000000 0 0 d 1 0 30000e00
3637 T 30000c40 93023 0 ffffff8000000000 0 0 f 1 0 30000e00
3722 T ffffff8000000000 0 0 ffffff8000000000 0 0 c 1 0 30000e00
39b5 R 4000e000 6533823 0 0 0 0 0 1 0 0
3a09 R 4000e004 12048073 0 0 0 0 0 1 0 0
3a17 R 4000e008 12300593 b 123 0 0 0 1 0 0
3a25 R 4000e00c 18039073 0 0 0 0 0 1 0 0
3b05 R 4000e010 45600613 c 456 0 0 0 1 0 0
3b9f R 4000e014 8067 0 0 0 0 0 1 0 0
3c76 S 0 0 0 600d f000100 ff 0
3ce1 T 30000f00 100073 0 30000f00 0 0 3 1 0 30000e00
```

## 核本体映射

同一典型库、8 项 ROB、紧凑除法器和 500 MHz 约束。数值取自 summary.json，省略 sha256 对象。负余量表示未收敛。功耗采用无波形估计，网络开关功率为零。

```json
{
  "rob_depth": 8,
  "divider": "compact",
  "clock_MHz": 500,
  "cells": 39290,
  "area_um2": 70442.652,
  "setup_endpoint": "_72717_:D",
  "path_delay_ns": 3.773,
  "setup_slack_ns": -1.813,
  "internal_setup_MHz": 262.254,
  "min_reported_cap_slack": 0.002,
  "vectorless_total_W": 0.0699,
  "net_switch_W": 0.0,
  "lib_range_warnings": 10
}
```

## 输入与关键产物 SHA-256

实测核对 118 项系统输入、18 项 PPA 输入及关键产物，合并同路径后共 179 项。路径相对工作区根目录。随机目录、时间戳和构建路径会影响产物哈希，以下指纹只标识本次构建。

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
8923e23705784b4f382d1dce713a774b889f3a283aff7d31475e0e2c932d2515  npc/ooo/Makefile
3fbb0652103d63bbf319243f60d2da6ca2e7eda2ce8e55203e52ba5ab95a707c  npc/ooo/build/sv39/alias-ref.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/sv39/check/compact/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/sv39/check/compact/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/sv39/check/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/sv39/check/compact/test8.log
50f26c56bc7d74951025f15b8f7ab3dabefde73fef8c720ec5477736a46113de  npc/ooo/build/sv39/check/img/atomic_jobs.bin
28346957563335fde106d691e994b249220f042cfd2f1cdf4214e36cf2cbe49c  npc/ooo/build/sv39/check/img/atomic_probe.bin
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/sv39/check/img/bug3_div.bin
277d6d570838949ca5ebd6851d5cd863873a1c7a92162d57221fad4edc4de26f  npc/ooo/build/sv39/check/img/cache_data.bin
234d367fc8a9260497c7926d9d6bbf5b9d8d51602c6ae533a2f16caf6e7ff6c3  npc/ooo/build/sv39/check/img/cache_probe.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/sv39/check/img/lduse_fwd.bin
035e801dfb8a4317db1c0cd32108cba8ee6831a7b93aefacc2bed43e501adc56  npc/ooo/build/sv39/check/img/m1_p5_priv.bin
151e84dc4c143143d525e05565409fb52e10ac48b22835dfd3e19f9e487ae438  npc/ooo/build/sv39/check/img/m1_p5_tvm_tsr.bin
98b7c95a47fdd89b6c91ab3a20899cb75971565479b7ddbe2b19981e22a8e764  npc/ooo/build/sv39/check/img/m1_p6_atomic.bin
be99841edd32b04651ab15c6e7758b08dcbc21a1847d140dd647d9cfbc215d41  npc/ooo/build/sv39/check/img/priv_faults.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/sv39/check/img/shift_fwd.bin
2573c6a85ffc66a1aa3584301c5f7eca8bc9d0b19e98186c12a98d63110b96cf  npc/ooo/build/sv39/check/img/sv39.bin
a236d127cfe80ee883b6b03f90911619f790ee0fa0a0c355efd232d602ec6766  npc/ooo/build/sv39/check/img/sv39_alias.bin
ba3b95a77abd464cecef800df15c00886381993e19223e7dbd414db56c602ac8  npc/ooo/build/sv39/check/img/sv39_faults.bin
61161400daca5777ac3f019bf2c0f8d312d9d79c71fa4ca1c9738c50af4c53f3  npc/ooo/build/sv39/check/img/ua_amoadd_d.bin
e6f53d2257574e0e8b1fb924d2aa81f6553f9d3576549c940c40bc6ac6628ec2  npc/ooo/build/sv39/check/img/ua_amoadd_w.bin
27379de83220ddd28c330a85f641e3da14b55321c3006357a4e0b2cd592d4e02  npc/ooo/build/sv39/check/img/ua_amoand_d.bin
20d5bc258864459167cdc8d701d723511c495a52e25a97cfca480df9c96ad5e2  npc/ooo/build/sv39/check/img/ua_amoand_w.bin
dfa7395d86b94ceb04eb988498164afa16153aeff93ff606b5ee672413f6014f  npc/ooo/build/sv39/check/img/ua_amomax_d.bin
bbbaa890653566524832e0d66f2b6c601156edc389218e5c8cd967e9b9fc2d7d  npc/ooo/build/sv39/check/img/ua_amomax_w.bin
ef5404655c0dac8c9c22df4a1002bf8d4e1ace10bd4a6f566ed4204ca8e3f11e  npc/ooo/build/sv39/check/img/ua_amomaxu_d.bin
b7d9ff0736b5aff439aabaa073ad18d218165d2b1efbec37239365459bb16ea2  npc/ooo/build/sv39/check/img/ua_amomaxu_w.bin
f9d6d8dc4a05b454477944f04ca45643ccd39ebf3fa2b764e96d284db3028dc2  npc/ooo/build/sv39/check/img/ua_amomin_d.bin
7228b88fb1b3e2e3d2c4d14d65fa1185d4786ac74a06d9b6371265e513c1efd5  npc/ooo/build/sv39/check/img/ua_amomin_w.bin
2db254c42e0b42bb049b36dda2b94e4676102c4ad309e8d9655d6614a8775704  npc/ooo/build/sv39/check/img/ua_amominu_d.bin
20c8eab52e18abcd513e8a98049cb9e9ebf074a5fee483e16bdc0c39de005c95  npc/ooo/build/sv39/check/img/ua_amominu_w.bin
a5c9cefa08b0e4eb57ac44bcdc3194cda7a8a66b325cb04e7a2bf4f6383890ac  npc/ooo/build/sv39/check/img/ua_amoor_d.bin
021cd09cc4afeff0efa6eb6ffc959c92ba6de067c9d15245d95827347f6e8617  npc/ooo/build/sv39/check/img/ua_amoor_w.bin
2e1b4762d9a5ea344ebfd1bc51f830a6c29f7319f4f24600c4155139ecc2974d  npc/ooo/build/sv39/check/img/ua_amoswap_d.bin
433daedd1c97a93335a825ab207dfba1bd265d6b0077ab9d3b91209869f3ea22  npc/ooo/build/sv39/check/img/ua_amoswap_w.bin
f05f99646cd206835805ee65a56126d664aa19cfbd9c79ec2b21036044a872b8  npc/ooo/build/sv39/check/img/ua_amoxor_d.bin
f83eb5eb5cc996b8f234e14d89fc6348962e1cf14a3506a7377d5882289256d2  npc/ooo/build/sv39/check/img/ua_amoxor_w.bin
20bc0ff790e6bfdf1d2315935ec7ee8e542f1b340247a00b373bc1f48d10f0f7  npc/ooo/build/sv39/check/img/ua_lrsc.bin
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/sv39/check/legacy/inject4.log
7f3e95fec3e579210a5b2e1d7089a49c398ba0fec403cc3f44b76d8af7700e59  npc/ooo/build/sv39/check/legacy/inject8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/sv39/check/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/sv39/check/legacy/test8.log
d1ec48dfd372ad2e030e82d5793fcdecfb038ce671f6f0db3923bc00f4f87bf0  npc/ooo/build/sv39/check/legacy_mdu.v
5572330395395518d06af4e2a28e83f4f7ece1a056bdce7fda2166138be75da2  npc/ooo/build/sv39/check/p2/old/Vp2_top
0454ecea511a05c61c654b0058e18fea21755acfe0fd4e2d9f1feebcab5768ac  npc/ooo/build/sv39/check/p2/old_soc.v
e82af4ba22a6d7c3018e027f06dc07b63d6a2903879671e6834d9cbf6c34ecde  npc/ooo/build/sv39/check/p2/ooo/Vp2_top
933fc51bc4fe76a4eb44405a2f69493f1e3fd7535034d62fc27b4dafdc24ecb8  npc/ooo/build/sv39/check/p2/ooo_soc.v
bfe55318fbd32bbeb4fea0ff6acdcf637178773d39d9f502a530152be59971a2  npc/ooo/build/sv39/check/priv/priv_irq.bin
d7ccb1657ac61f0f854afa25c74b94b8f8f78f6797f278b18682ec05befc2469  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/inputs.json
838a54f4741de5846ff9ce1c268a7ba4ab3746454fe239ad5961b357c06af6fe  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/ref/ref.config
2ecf395d3674cb2b94feef06dc858e169c29b69e52e70f8267dcef963339f50b  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/ref/ref.so
90c1cff05461179e29c6ef3caf679b40bf6eb86a4345220305fa73a34a979e70  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-0.bus
02a02c19d3c8bd0f37cd3e6a899dbfa7ec56d6c9ca5fe6a019e494b8f2eeb0d9  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-0.trace
b6f1038a8ca17faef955f3005d7c43d7b591506d34d48d2f83a8a84837b9b8b3  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-3.bus
2068844f3720f7ad796d21d775c058419e59d6fbb38fa5ddf35286f3cc41fc14  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-3.trace
e885dc44c2822c367eb46ab7bfe8941ae6766a89eebb07ab07bfa2c56ae85603  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-ad-write.log
0443e9ce0862d549d066dda4710810a06de7dcde65d57925b3e8efad4cd74d1f  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-ad-write.trace
5cbd8949db932b7e362226f051d56bfdfc38b39ddf7778227a1b4c8aab8fb54b  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-alias-result.log
fbc9293e2021fed454826265c00a5a4f8c6cb464c93d9452872e4d8b7848e94e  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-alias-result.trace
d21367763de51a95625adbd97bd0bb4172e62fd1b8f322874a1c5913e0539197  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-alias-store.log
8d7f466727345a73929fb0071dbba2175b40a5146c03fc8a1e8fba9ccd4d5386  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-alias-store.trace
8e3f2bf9db07a0b156fd2281cebea90ccd1b4f5511d09f2314efed946602db95  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-failed-sc.log
40b38fb0f54fef0de6f0106020d182a584cb84e26d9faa82e7b2e0024cc0abb3  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-failed-sc.trace
e1d5b7b1e4b49d4f06deb3f8648878060d302271b2ae89aeefab826a8688467e  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-fault-cause.trace
8bd45690e4effaf3c5dba34e24aa67c7d425b0eef082a81f9cf94951eb18cd7a  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-fault-tval.trace
6841fa2cf5457f56adb38fd951021a8f7f227736b220246c64497ffa584be509  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-pte-addr.log
b2b15238429e833fa2ae18d00ec9d0949f37d3a52c529bfe9c311601eb798b96  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-pte-addr.trace
ccf6ca4f24a9158901d46ec0df62fb022487caa4472fb3f27efa6e91532fa31d  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-pte-read.log
0bd882c0298caec6c2037842d92f5b2726f6041cc6fedcb1dbf2135f37b49170  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-pte-read.trace
5d829030eea68a7bdbf199a52fe9cf5dcacbc3469ca3a52291be74ee4819611e  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-satp.trace
de5ceabce006ea521996f6e41707e6fa5cb1dc184fe73211491aadf9d47ad911  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39-bad-sfence.trace
89b87e18e568385c4da6f901aef0b2d19ea6b4dc4afe02a095abf4048509f583  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_alias-0.bus
ee194388e783ae252ad9975839f3712f01516b61a0d990aa613924d8a1fc41c1  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_alias-0.trace
79eb4ef22cdc8e4e34cf5a564402ecda0da9b51cfba85e41ce7511df48e72488  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_alias-3.bus
8b61560c2b3b38367c3efaf8b8e237562c9dc6de53bf44a63d6c60afdf11f785  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_alias-3.trace
9c9c842da0b3db69acbacc2162b98686e35a38646e595696010458cd34f4ced2  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_faults-0.bus
c03d772acc3497d8245e763eed22f9f09b5727809a74f1b71d993b072facd47e  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_faults-0.trace
254cd33038f054d89cbde51e595f850d6d7e438e197caf6c76dec18039019a5a  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_faults-3.bus
33eba2c8778c698d39754f5891024462c8496d691954096b25320388f21e11c2  npc/ooo/build/sv39/check/sv39/run-l9iq0z2j/sv39_faults-3.trace
baf62b189c1cbed871f40ef356062da0dce0fc76f64acd51dee727c8601acb2a  npc/ooo/build/sv39/check/sv39/sv39_irq.bin
10bf9b3a257c70c5b169b7bf501dde4ee0188860a9a22c497268517d33f85323  npc/ooo/build/sv39/compare.log
18c01ed2b0b354b6cd3cea12e53967347dc69a8ac70f1d0679ab3ed93a55ae57  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/abc.sdc
cd04318cdea1912bac6c605769d2e16d79418cbb1f8f162d30bab3103c9adc1d  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/ooo_core.cap
c085abf3c367662f87aa8c08bd516b08ac4be9cf1d73dda551459906d7e3c551  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/ooo_core.pwr
233c9d8263b40ea028181df759578140fca9f8d022acc72f0083bfbb93ff66f7  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/ooo_core.rpt
b65e3437a77ba55d3e3b945c8c1f00a729e5174e7f8aa7831b316df1274d9a4c  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/stat.txt
0faaf0f105e96fd8b524a5bf11bbeb44ce8d45ac2dfb5d79e004b37479224d64  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/summary.json
6dc78f8569780ba4c61339a5c142535dcd077195de85526b0b8c815d42b0b28f  npc/ooo/build/sv39/core/ppa8/run-uwtuh3mt/synth.ys
832054d611d2a7a325c21e16eaa38dbca3e13f4c423c2011b8f99ca88938b9d9  npc/ooo/build/sv39/lint.log
85e8bc38ac42c6aceb49151565d93e263990c19a0d8abb970108128e2a47a663  npc/ooo/build/sv39/ppa.log
48f51f5d7ac574b743d6ffc7b7b54f77ae8544f29e3c094fd11851c7f9e43613  npc/ooo/build/sv39/sv39.log
d537c922a7e4758a9fdc41c0d5ba816d8d23557305be37f89ec0cc93bf353648  npc/ooo/ppa.py
e4bf4d1d0e1d6c54a7d0b6671b90356a859d0ae61211e05d9a9af858abd982be  npc/ooo/rtl/ooo_atomic.sv
052a98922c60469b56f2288240689252eb124c7e8428333b47416c8c1180b31e  npc/ooo/rtl/ooo_cache_core.sv
dd09130e1506321c70071813b3e849b1fd75e46fff0cc91b3a591d2c0a82640f  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
817a3b2d1071cbdfe9b19ec950d0359253b2b44bb73c8dbd0d779667b3ea6b2b  npc/ooo/rtl/ooo_priv.sv
e30049ff2d71a598778ffe75be50d174ca7a1885550eec3345452bc30b218e7f  npc/ooo/rtl/ooo_ram_map.sv
c797fc2ac74ea4c94c84a0cb0171db3f84f08e73e358c5acdfd1d84fc7dae5dc  npc/ooo/rtl/ooo_sv39.sv
dbd50c105ed8fb68dd40580fbc70e15359c98ecb4e10ecb37a6ab1a8a4171e85  npc/ooo/sim/atomic_tb.sv
c4fddfd8cb5cbab26a2c3e46a41797af8ba0c32c6f9e0a58d1c1a06cd4458914  npc/ooo/sim/cache_tb.sv
3e02d769b34ff5986d5d37b1cba9aec13e0cc7222daec9849eac3863968eabcd  npc/ooo/sim/exec_tb.sv
e96f69d037cd7d682c0ffff20734bc9203a20c4d5693a63f36a4d798be716df5  npc/ooo/sim/exec_vectors.py
63075e06020387ee3408897e45b17f7ad54185dd26c93d45afaf19911987da3e  npc/ooo/sim/priv_irq.S
3c7de10e9d3429e203834072f8d9049297219c094925c7dd733da1ddc3d3dfab  npc/ooo/sim/priv_irq_tb.sv
c7cd694d41f482ecc19225bfae414aa3bdc6e4f3c8df3cd0e210f959528fa13b  npc/ooo/sim/reference.h
493106106abce1a8eebd55cd43992452132229ddd20ac55a664944f03c668600  npc/ooo/sim/sv39_irq.S
6e09e843e70328087849532fdc95ac2460c16a9aa8c69342a82ca80d1a0330f3  npc/ooo/sim/sv39_irq_tb.sv
a4a40c351d5080330af319acab98e335cf30584e031bd38b199faae47759aa26  npc/ooo/sim/sv39_ptw_tb.sv
d09ad4bc00ea250b9d8acda919be8f3cbceda89604fdc909db706c434ee9c0cf  npc/ooo/sim/tb.cpp
8db837a8f10da7d4144111a5e7069565b53f181f55ae947f4b66868a7c62cf4a  npc/ooo/system/atomic_cases.py
ea5b85a059ebc2ba07da17a62c62ab6c98149dfa055dd72a8d063fdda600af24  npc/ooo/system/atomic_jobs.c
1c415e8490f0c23e67f759797467bdfb7197e00b91b9c7409c2b636ae10ecb29  npc/ooo/system/atomic_oracle.py
d26195e86a2d8bde1ffcf279bfee2c14988b816b57d7f66d29eecbd3dbb3a7f7  npc/ooo/system/atomic_probe.S
693e17112b032b2d246804143067d9fb2e0e9c14b3789c41a728486d3813bb80  npc/ooo/system/axi.h
51d8287440e86356b22a84454ffe187c96eb462518ae4d3722b15b91d6ead32f  npc/ooo/system/axi_test.cpp
6e8f978d57d13381ffb57c094ac2510f8b411ec6610033e3cd4d6d5d7bff682f  npc/ooo/system/cache_probe.S
7534bb44b26d8241857984ea9b2cacfbd0fb6904539e56f281c9484cd5e5624c  npc/ooo/system/oracle.py
b4974d2a0788d9a4306da68ca5dde8f0d1e66a4980bbb983b2462c5c41cadd8a  npc/ooo/system/p2_top.sv
3339791ad53c19604e0538a6f508442fb7661388688d68279395e16d1a0a97a4  npc/ooo/system/priv_cases.py
60ae65018f76b85cb3c294b3d9eced169da09439503c23c3b326bf3ef43a80b0  npc/ooo/system/priv_faults.S
0271a9afa3939f1b0302746d069bf22d7b9575ad68ebb60dc940fcec263ba84f  npc/ooo/system/priv_oracle.py
e2772d83830c0719d95a1487a3d2eba34b250b8e3bf8257069aa898efbb6afec  npc/ooo/system/riscv_test.h
ae98d91189ffea8149434153047eeb137391c12711392441b4f3773085ed881d  npc/ooo/system/run.py
9c68ad70ca52399374504a041d3aca25ff09fddd2f16ec65ff4f8fc7793be6c3  npc/ooo/system/sv39.S
d25b657ba9f8c2b485bce85fb8cf5cbacd6d23de8559a0882a9ee44a04134468  npc/ooo/system/sv39_cases.py
73eedcb21bb00947bcd86473d72c143cb72cee1ca9efb84dcc16c3f3bf738972  npc/ooo/system/sv39_faults.S
da2545245425faadb428c839c6c7069bbd14f80371e3d707f2e52a9da7c4868f  npc/ooo/system/sv39_faults.py
5ac486291c6a6342286b5fae62a07a9c549b384744586e3728ee0e1f5ece1ec0  npc/ooo/system/sv39_oracle.py
654355c1e1f39dccba8a299ebe995a35c7b1c0f892df4fed1108101e0392bec4  npc/ooo/system/tb_system.cpp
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
