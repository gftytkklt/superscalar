# OOO-P1 复现与证据摘录

2026-12-24 · [结果与解释](../README.md) · [构建入口](../../../../../ooo/Makefile)

工作区根目录执行。工具为 GNU g++ 和 riscv64-linux-gnu-gcc 13.3.0、Python 3.12.3、Icarus Verilog 12.0、Verilator 5.050（3d2421f3b）、Yosys 0.33（2584903a060）。iEDA 报告版本 aa25008b3778a76ae1975c839d4cc459f7f7b3b7。主仓起点 c2a5154bc23927d6e47ddedac0e5dbec8bdae22a，yosys-sta 为 72495ad5619a9d5053c3a2748db1b295d5df3fb4。库与 iEDA 可执行文件是本机资产。

```bash
make -C npc/ooo lint
make -C npc/ooo DIV=legacy lint
make -C npc/ooo compare
make -C npc/ooo -j2 DIV=compact ppa
make -C npc/ooo -j2 DIV=legacy ppa
```

本轮这些命令均返回 0。生成物在 npc/ooo/build/，按原忽略规则留在本地。每次综合都会生成独立目录，复跑时以新打印的目录为准。额外的 Verilator -Wall 检查提示裁剪源文件名与模块名不同、移位扩展最高位及乘除模块部分指令位未使用。

## 整核与模块

两种除法器的模块检查摘要相同。每一深度两版的测试日志逐字相同，以下各取一份。负控是单独进程，预期返回 1。

```text
PASS execute=9610 mdu=3250 div/rem latency=64

ROB 4
  peak=4 complete(DIV,RAW,WAW)=69,70,6 retire(DIV,WAW)=70,72
[PASS] window cycles=1212 retired=120 transfers=0 trap=3
[PASS] redirect cycles=142 retired=6 transfers=0 trap=3
[PASS] flush_mdu cycles=143 retired=7 transfers=0 trap=3
[PASS] control cycles=90 retired=12 transfers=0 trap=3
[PASS] bad_target cycles=72 retired=3 transfers=0 trap=0
[PASS] illegal cycles=71 retired=3 transfers=0 trap=2
[PASS] reserved_m cycles=71 retired=3 transfers=0 trap=2
[PASS] reserved_load cycles=72 retired=3 transfers=0 trap=2
[PASS] fence_i cycles=71 retired=3 transfers=0 trap=2
[PASS] misaligned_ld cycles=72 retired=3 transfers=0 trap=4
[PASS] misaligned_sd cycles=72 retired=3 transfers=0 trap=6
[PASS] ld_error cycles=75 retired=3 transfers=1 trap=5
[PASS] sd_error cycles=75 retired=3 transfers=1 trap=7
[PASS] ecall cycles=71 retired=3 transfers=0 trap=11
[PASS] random cycles=28330 retired=4139 transfers=1039 trap=3
[PASS] random_nowait cycles=25127 retired=4139 transfers=1039 trap=3
[PASS] random_stress cycles=28763 retired=4139 transfers=1039 trap=3
[PASS] shift_fwd cycles=19 retired=8 transfers=2 trap=3 signature=ok
[PASS] bug3_div cycles=291 retired=13 transfers=4 trap=3 signature=ok
[PASS] lduse_fwd cycles=270 retired=161 transfers=25 trap=3 signature=ok

ROB 8
  peak=8 complete(DIV,RAW,WAW)=69,70,6 retire(DIV,WAW)=70,72
[PASS] window cycles=1135 retired=120 transfers=0 trap=3
[PASS] redirect cycles=142 retired=6 transfers=0 trap=3
[PASS] flush_mdu cycles=143 retired=7 transfers=0 trap=3
[PASS] control cycles=90 retired=12 transfers=0 trap=3
[PASS] bad_target cycles=72 retired=3 transfers=0 trap=0
[PASS] illegal cycles=71 retired=3 transfers=0 trap=2
[PASS] reserved_m cycles=71 retired=3 transfers=0 trap=2
[PASS] reserved_load cycles=72 retired=3 transfers=0 trap=2
[PASS] fence_i cycles=71 retired=3 transfers=0 trap=2
[PASS] misaligned_ld cycles=72 retired=3 transfers=0 trap=4
[PASS] misaligned_sd cycles=72 retired=3 transfers=0 trap=6
[PASS] ld_error cycles=75 retired=3 transfers=1 trap=5
[PASS] sd_error cycles=75 retired=3 transfers=1 trap=7
[PASS] ecall cycles=71 retired=3 transfers=0 trap=11
[PASS] random cycles=27768 retired=4139 transfers=1039 trap=3
[PASS] random_nowait cycles=24629 retired=4139 transfers=1039 trap=3
[PASS] random_stress cycles=28265 retired=4139 transfers=1039 trap=3
[PASS] shift_fwd cycles=19 retired=8 transfers=2 trap=3 signature=ok
[PASS] bug3_div cycles=292 retired=13 transfers=4 trap=3 signature=ok
[PASS] lduse_fwd cycles=270 retired=161 transfers=25 trap=3 signature=ok

--inject
x1 expected=0000000000000064 actual=0000000000000065
window cycle=3 expected pc=30000000 insn=06400093
[FAIL] retire_data
```

## 综合与时序

逐档摘取 stat.txt、ooo_core.rpt、ooo_core.cap 与 ooo_core.pwr。首条最大路径的起止寄存器经同目录 ooo_core.netlist.v 反查。每个 summary.json 还包含合成脚本和有关输入的 SHA-256。

### legacy/ppa4/run-e4x3r8qi

```text
Number of cells:              25600
NOR4_X2                        38
Chip area for module '\ooo_core': 44648.366000
| Endpoint  | Clock Group | Delay Type | Path Delay | Path Required | CPPR  | Slack  | Freq(MHz) |
| _48280_:D | core_clock  | max        | 4.331r     | 1.965         | 0.000 | -2.366 | 229.032   |
_48201_ \mdu.div.abs_dividend_1_
_48280_ \mdu.div.abs_dividend_80_
| Net / Pin  | MaxCapacitance | Capacitance   | CapacitanceSlack | LibCellPort | Note |
| _39964_:ZN | 0.016r/0.016f  | 0.013r/0.012f | 0.003r/0.004f    | NOR3_X1/ZN  |      |
Net Switch Power   ==    0.000e+00 (0.000%)
Cell Internal Power   ==    3.273e-02 (97.535%)
Cell Leakage Power   ==    8.270e-04 (2.465%)
Total Power   ==  3.356e-02 W
input slew is not exist 273
val outside table ranges 10
```

### compact/ppa4/run-4f90qrq8

```text
Number of cells:              24733
NOR4_X2                        34
Chip area for module '\ooo_core': 43114.078000
| Endpoint  | Clock Group | Delay Type | Path Delay | Path Required | CPPR  | Slack  | Freq(MHz) |
| _49035_:D | core_clock  | max        | 4.028f     | 1.959         | 0.000 | -2.069 | 245.732   |
_46731_ \mdu.mul.booth_1_
_49035_ \value[1]_62_
| Net / Pin  | MaxCapacitance | Capacitance   | CapacitanceSlack | LibCellPort | Note |
| _29987_:ZN | 0.016r/0.016f  | 0.013r/0.012f | 0.003r/0.004f    | NOR3_X1/ZN  |      |
Net Switch Power   ==    0.000e+00 (0.000%)
Cell Internal Power   ==    3.318e-02 (97.663%)
Cell Leakage Power   ==    7.940e-04 (2.337%)
Total Power   ==  3.398e-02 W
input slew is not exist 287
val outside table ranges 10
```

### legacy/ppa8/run-qhgiwbgb

```text
Number of cells:              29204
NOR4_X2                        52
Chip area for module '\ooo_core': 54457.914000
| Endpoint  | Clock Group | Delay Type | Path Delay | Path Required | CPPR  | Slack  | Freq(MHz) |
| _56187_:D | core_clock  | max        | 4.303r     | 1.965         | 0.000 | -2.339 | 230.484   |
_56102_ \mdu.div.abs_dividend_1_
_56187_ \mdu.div.abs_dividend_86_
| Net / Pin  | MaxCapacitance | Capacitance   | CapacitanceSlack | LibCellPort | Note |
| _38851_:ZN | 0.016r/0.016f  | 0.016r/0.014f | 0.000r/0.002f    | NOR3_X1/ZN  |      |
Net Switch Power   ==    0.000e+00 (0.000%)
Cell Internal Power   ==    4.927e-02 (98.039%)
Cell Leakage Power   ==    9.857e-04 (1.961%)
Total Power   ==  5.026e-02 W
input slew is not exist 376
val outside table ranges 10
```

### compact/ppa8/run-k0ol9lv4

```text
Number of cells:              28334
NOR4_X2                        47
Chip area for module '\ooo_core': 53346.832000
| Endpoint  | Clock Group | Delay Type | Path Delay | Path Required | CPPR  | Slack  | Freq(MHz) |
| _53078_:D | core_clock  | max        | 3.759r     | 1.969         | 0.000 | -1.790 | 263.832   |
_55098_ \mdu.mul.booth_0_
_53078_ \value[0]_63_
| Net / Pin  | MaxCapacitance | Capacitance   | CapacitanceSlack | LibCellPort | Note |
| _45041_:ZN | 0.016r/0.016f  | 0.013r/0.012f | 0.003r/0.004f    | NOR3_X1/ZN  |      |
Net Switch Power   ==    0.000e+00 (0.000%)
Cell Internal Power   ==    5.046e-02 (98.102%)
Cell Leakage Power   ==    9.764e-04 (1.898%)
Total Power   ==  5.144e-02 W
input slew is not exist 383
val outside table ranges 10
```

## SHA-256

按工作区根目录相对路径列出。先复跑上面的构建，再将下列代码块内容交给 sha256sum -c 检查。

```text
9d52e397754d4470846bcd912b6b57dad852e58e7d0de5ea6edcac4cd245a40c  npc/ooo/Makefile
d537c922a7e4758a9fdc41c0d5ba816d8d23557305be37f89ec0cc93bf353648  npc/ooo/ppa.py
880f083012e99cd0fb28f1264983f433c77eeb52c62e0b48b0c5936b37ad03ce  npc/ooo/rtl/ooo_core.sv
e069a4a618b5b6bd6700d9768dbe2793addece2e4c575b2d087c3c478f4c7654  npc/ooo/rtl/ooo_div.sv
7f39bf57065e95953715d0a16aee21e0c9d34b778dd187767c2daa00810c7f43  npc/ooo/rtl/ooo_execute.sv
76a20f621df250d3fc1fe25c3521aa144715d18b1b39a34b447c2cc76b458918  npc/ooo/rtl/ooo_mdu.sv
3e02d769b34ff5986d5d37b1cba9aec13e0cc7222daec9849eac3863968eabcd  npc/ooo/sim/exec_tb.sv
e96f69d037cd7d682c0ffff20734bc9203a20c4d5693a63f36a4d798be716df5  npc/ooo/sim/exec_vectors.py
c7cd694d41f482ecc19225bfae414aa3bdc6e4f3c8df3cd0e210f959528fa13b  npc/ooo/sim/reference.h
798e447de1aafc96a704ebf9855a509a0618d24b1f402f8984783aeb8a71ce5c  npc/ooo/sim/tb.cpp
0c5cef5f64b059252fab675cff3fb6043f5782bc2fb769d3bd958da46a1b4291  npc/vsrc/ysyx_22040750.v
e4faf7b122a461c3c74bd2e7b991842aea0477cfeb63d25b3c8ef38acba7d6be  npc/verif/tb_signatures.h
c9cdac1981f38fefe4d19ec01c5ed1710cbd8ff53de95626194d4e148763876c  npc/verif/tests/shift_fwd.S
c00dc72b582594999159c911aa315d6b4bac661a74eefd0ffe01113b13da53ab  npc/verif/tests/bug3_div.S
c6e88dae0efbac8669c071317e3ff8959aba34a16cb89b0d4dfc06b18d69ba7e  npc/verif/tests/lduse_fwd.S
d1ec48dfd372ad2e030e82d5793fcdecfb038ce671f6f0db3923bc00f4f87bf0  npc/ooo/build/legacy_mdu.v
7c863efcec885645034d3df397d3e29bd541e1275b8a4b48ba0357ac18f833f1  npc/ooo/build/img/bug3_div.bin
7cf3736fe26d200143b7839eb4a49bf21862c024f677130eb6daf2e5ce4d255b  npc/ooo/build/img/lduse_fwd.bin
e919c19bbef08aeacc9222780ec460ac2cf29ce1f48849438303dc2c4f2259c2  npc/ooo/build/img/shift_fwd.bin
8040dca49d1e9337dd32eedaad9b66c72ea075caec9c4ad3a53657ab70f4432d  npc/ooo/build/compact/unit/ex.vec
69323211a2b7d245c04d0763460cde15935a18086ca5ac6a037fd384c8e1bd0d  npc/ooo/build/compact/unit/m.vec
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/compact/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/compact/test8.log
91b0e8bf55ad2ad72393dd9ea171e4e474aa40988538d0b9fc0195a318ef4520  npc/ooo/build/legacy/test4.log
ba863a5290fa4531ad45c9455b41b4d0287a49c5dcd4d041de53111cd229e1e8  npc/ooo/build/legacy/test8.log
99bdaf0e96a3a2f3fbb8014e0cd2c13f8973a4e26c92bd45f587bb444f1ca9e3  yosys-sta/bin/iEDA
2efd0b32eb580e4e60e72fc0575bb3bc69aac907c91d908442e4ae6d7fe55895  yosys-sta/pdk/nangate45/lib/Nangate45_typ.lib
883a09356da46b6d4a18975a453dcaec0aaa07c30faeb86f06f4d05604436a94  yosys-sta/scripts/sta.tcl
373f5a6f604274ceb522890d23a185251d409d4cfc6913c1a3502bce96134b99  yosys-sta/scripts/default.sdc
9e6b02f172d2d3b5f04cfb6d5ab0d185b35390aa32a006be6109b59da7ca4659  yosys-sta/scripts/common.tcl
c816ed4213a11a356495d3d4b70f2e2ca6f049a442d8307909e1c5919d8e21bc  yosys-sta/scripts/pdk/nangate45.tcl
```
