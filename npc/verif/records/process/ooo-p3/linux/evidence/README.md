# OOO-P3 · 单 hart Linux 复现与证据

2026-12-24 · [本单元结论](../README.md) · [启动器](../../../../../../ooo/platform/linux_run.py) · [固件基线](../../platform/evidence/README.md)

根仓 `ooo@c648f038031200817861a8f916d589f58f8fad31` 加本单元工作树。以下从 `npc/ooo` 运行。目录均相对该位置。使用本机的 Verilator 5.050、Icarus、GNU RISC-V 交叉工具链、dtc、fdtget、Yosys 0.33、iEDA 与原 P8 文件。没有安装、下载、替换默认 REF 或触发旧整机的 Git 钩子。

## 运行与定位

```bash
make BUILD=build/linux/final JOBS=8 linux
make BUILD=build/linux/recheck JOBS=8 sv39
make BUILD=build/linux/recheck JOBS=8 compare
make BUILD=build/linux/recheck JOBS=8 platform
make BUILD=build/linux/unit linux-unit
make BUILD=build/linux/recheck lint
make BUILD=build/linux/recheck DIV=legacy lint
for cfg in 0 1; do
  verilator --lint-only --top-module ooo_cache_core --assert -GPLATFORM=$cfg rtl/*.sv build/linux/recheck/legacy_mdu.v
  yosys -q -p "read_verilog -sv rtl/*.sv build/linux/recheck/legacy_mdu.v; hierarchy -check -top ooo_cache_core -chparam PLATFORM $cfg; proc; opt; check -assert"
done
verilator --lint-only --top-module ooo_cache_core --assert -GPLATFORM=1 -DOOO_EXTERNAL_TIME rtl/*.sv build/linux/recheck/legacy_mdu.v
yosys -q -p "read_verilog -sv -DOOO_EXTERNAL_TIME rtl/*.sv build/linux/recheck/legacy_mdu.v; hierarchy -check -top ooo_cache_core -chparam PLATFORM 1; proc; opt; check -assert"
```

- `build/linux/final/platform/linux-wb5ykn6g` 保存本次运行。复跑会生成新目录。`inputs.json` 包含启动命令、模型和输入指纹。限制为 40 亿拍、宿主 7,200 秒、连续 100 万拍无退休，另记录固定 Image 中时钟处理函数的返回值。输入管道每 1,024 拍按剩余容量接收，模型只把实际完成总线读取的外部字节写入 rx.uart。
- 本次启动时 Makefile 的指纹为 `4de76aab1bd1be716dd5400241397eb699aebee0cba0489486146f17490101f4`。随后给 linux-unit 增加独立 time-unit 并重跑单测。运行中的模型、启动器和所有客体输入均未更换。启动时的源文件清单见 source.sha256。
- `build/linux/recheck/sv39/run-uhxx84do` 保存同版 REF、两核轨迹和总线记录。`build/linux/recheck/platform/run-s4a8lw2v` 保存探针和固件事件。各目录的 inputs.json 记录详细指纹。比较基线分别为 `build/platform/check/sv39/run-26cxrk8t` 和 `build/platform/check/platform/run-z9ue5siz`。

## 时基定位

在旧配置下两次加载同一 P8 Image。旧版 `linux-o35x_ne3` 和补充 tick 返回值采样的 `linux-7n2ps6a1` 在开中断前后的关键事件一致。两次见证后终止，模型 SIGTERM，宿主均拒绝。下方 T 行按十六进制记录陷入的 PC，普通进度行的 pc 列是最近退休地址。

```text
kernel cycle=48277698 pc=0x80200000 retired=13971947 user=0 traps=34 mt=0 st=0 sret=0 updates=0 mtime=48277688 cmp=18446744073709551615 tx=2350 rx=0
compare cycle=110328049 pc=0x80036cf8 retired=18147843 user=0 traps=43 mt=0 st=0 sret=0 updates=1 mtime=110328039 cmp=110327292 tx=4065 rx=0
693ee42 T ffffffff8016c3c8 0 0 0 0 0 8000000000000005 1 1 ffffffff80001b48
69489d9 T ffffffff8016c3c8 0 0 0 0 0 8000000000000005 1 1 ffffffff80001b48
6952525 T ffffffff8016c3c8 0 0 0 0 0 8000000000000005 1 1 ffffffff80001b48
running cycle=190000000 pc=0x800058fc retired=23401495 user=0 traps=6052 mt=2003 st=2003 sret=2002 updates=2003 mtime=189999990 cmp=189961064 tx=4065 rx=0
```

原版内核 `../verif/build/linux-kernel/nemu-p8/vmlinux` 用 `riscv64-linux-gnu-objdump -d --start-address=0xffffffff8016c3bc --stop-address=0xffffffff8016c3d0` 检查开中断位置。0xffffffff8016c3c4 是 csrsi sstatus,2，0xffffffff8016c3c8 是 jal kmem_cache_init_late。另用 `--disassemble=tick_handle_periodic` 核对周期增量 0x3d0900 ns，0xffffffff8003f4e4 的 beqz 检查 clockevents_program_event 返回值。

按批准的新配置，复位 10 拍后每拍检查 `mtime == (cycle - 10) / 500` 和 `mtip == (mtime >= mtimecmp)`。RTL 在同一上升沿另查计数器和预分频余数。

```text
kernel cycle=48277698 pc=0x80200000 retired=13971947 user=0 traps=34 mt=0 st=0 sret=0 updates=0 mtime=96555 cmp=18446744073709551615 tx=2350 rx=0
2e683ce T 80200098 0 0 80200098 0 0 c 1 1 ffffffff80000098
sv39 cycle=48661477 pc=0xffffffff80000098 retired=14063229 user=0 traps=35 mt=0 st=0 sret=0 updates=0 mtime=97322 cmp=18446744073709551615 tx=2350 rx=0
compare cycle=110328044 pc=0x80036cf8 retired=18147843 user=0 traps=43 mt=0 st=0 sret=0 updates=1 mtime=220656 cmp=224645 tx=4065 rx=0
mtip cycle=112322510 pc=0xffffffff8010fa50 retired=18274686 user=0 traps=44 mt=1 st=0 sret=0 updates=1 mtime=224645 cmp=224645 tx=4338 rx=0
stip cycle=112367645 pc=0xffffffff8002b030 retired=18277871 user=0 traps=45 mt=1 st=1 sret=0 updates=1 mtime=224735 cmp=224645 tx=4380 rx=0
compare cycle=112403644 pc=0x80036cf8 retired=18280013 user=0 traps=46 mt=1 st=1 sret=0 updates=2 mtime=224807 cmp=228797 tx=4380 rx=0
```

## 前序回归与检查器

| 测试 | 本轮结果 |
|---|---|
| compare | 两种除法器各 9,610 条执行向量、3,250 条乘除向量。共 80 次整核检查和 4 次错误写回负控，两档 ROB 新旧周期一致 |
| sv39 | 10 次原核、新核与 REF 对照，42 次 A 程序，85 个预期异常，8 次特权、6 次翻译、45 个负控。缓存、AXI、原子端口、陷入、PTW、中断注入通过。201 份 trace 和 169 份 bus 与第四单元逐字节一致 |
| platform | 两档各一次 bounds、translated、firmware。终止拍分别为 4,176 / 8,835，1,221 / 2,133，48,333,703 / 86,965,392。13 个镜像和 11 个轨迹与控制台负控。六组各四种原始文件均与第四单元一致 |
| linux-unit | cycle 和 time 两种配置跨 500 与 1,000 拍、64 位值及复位读回。UART/RAM 两档延迟，14 个镜像负控，4 次串口回放、14 个串口负控 |
| 宿主补查 | 私有临时目录中用短 Python 子进程测试非零退出、空输出、超时。用合成事件检查缺 U 态、RX 不同及 7 个进度字段停滞，12 项均拒绝。临时输入已清理 |
| 结构 | 两档除法器 lint、缓存桥默认和平台两档、外部 time 版本 lint 和 Yosys check -assert 均通过 |

## 核内时序复现

`make BUILD=build/linux/sta OUT=build/linux/sta PLATFORM=1 DIV=compact ppa8` 创建独立 500 MHz 约束的综合目录，本次为 `build/linux/sta/ppa8/run-qmxjxnic`。使用同一 [ppa.py](../../../../../../ooo/ppa.py)、工艺、驱动、负载和 RTL。外部时间版本仅在 synth.ys 的 read_verilog -sv 后添加 `-DOOO_EXTERNAL_TIME`。每种配置先做一次综合，同一网表分别给 iEDA 2 ns 和 4 ns 约束。以下在新目录中复现额外的检查，按实际报告位置设置 base。

```bash
base="$PWD/build/linux/sta/ppa8/run-qmxjxnic"
work=$(mktemp -d "$PWD/build/linux/sta/verify-XXXXXXXX")
flow=$(realpath ../../yosys-sta)
mkdir "$work/linux"
cp "$base/abc.sdc" "$work/linux/"
sed 's/read_verilog -sv /read_verilog -sv -DOOO_EXTERNAL_TIME /' "$base/synth.ys" > "$work/linux/synth.ys"
(cd "$work/linux" && TMPDIR="$PWD" yosys -s synth.ys > yosys.log 2>&1)
for pair in "$base:250" "$work/linux:500" "$work/linux:250"; do
  src=${pair%:*}
  mhz=${pair##*:}
  dest=$(mktemp -d "$work/sta-$mhz-XXXXXXXX")
  cp "$src/ooo_core.netlist.v" "$dest/"
  (cd "$dest" && CLK_PORT_NAME=clk CLK_FREQ_MHZ="$mhz" GLOG_logtostderr=1 TMPDIR="$PWD" \
    "$flow/bin/iEDA" -script "$flow/scripts/sta.tcl" "$flow/scripts/default.sdc" \
    "$dest/ooo_core.netlist.v" ooo_core nangate45 > sta.log 2>&1)
  head -6 "$dest/ooo_core.rpt"
done
```

默认平台网表在两个频点同为 `5e998365bd1cbeb1cfcfa7d703197d6220e3467400dcff09ad76183ccc2237b3`，外部 time 网表在两个频点同为 `88e438f34527a64e14a97b4ec70d4a0fd2ec24cf79907fa5dbd6c8fac27d8c8d`。四份报告只用于核内建立路径估算。不据此推断外部路径、功耗、整机频率或硅片实测结果。

<a id="uart"></a>
## 交互原始输出与退出

运行器退出 0，result.json 为 PASS。下面是客体输出末段，展示时将 CRLF 换成 LF，并去掉各行末尾空格。原始收发文件另列指纹。

```text
Run /init as init process


BusyBox v1.36.1 (2026-09-27 22:06:47 CST) built-in shell (ash)

/ # cat /proc/uptime && echo OOO_T0
1.84 0.05
OOO_T0
/ # ls / && echo OOO_LS
bin   dev   proc  sys   tmp   init
OOO_LS
/ # cat /init && echo OOO_INIT
#!/bin/sh
set -e

PATH=/bin
PS1="/ # "
export PATH PS1

mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev

exec /bin/sh </dev/console >/dev/console 2>&1
OOO_INIT
/ # cat /proc/uptime && echo OOO_T1
2.09 0.17
OOO_T1
/ #
```

以下三行来自 progress.log。复核 170 个带周期的样本，mtime 与分频公式全部一致。按单字节重放 tx.uart 产生的命令与 sent.uart、rx.uart 完全相同。

```text
userspace cycle=951248306 pc=0x10184 retired=64564722 user=1 traps=1305 mt=419 st=419 sret=422 updates=420 mtime=1902496 cmp=1904128 tx=5154 rx=0
first_rx cycle=1024124335 pc=0xffffffff8010bfec retired=68244236 user=137728 traps=1663 mt=456 st=456 sret=704 updates=457 mtime=2048248 cmp=2052127 tx=5228 rx=1
host_stop cycle=1168173056 pc=0xffffffff800f7a3c retired=76223075 user=288937 traps=2304 mt=528 st=528 sret=1202 updates=529 mtime=2336346 cmp=2340127 tx=5649 rx=111
```

## SHA-256

命令行按 ASCII 文本计算，不含末尾 NUL。

`console=ttyS0,115200 earlycon` · `a95b1307a54ff14c420651936d44d9b7600bec204c2f03c4ad5e20c2e8a464d5`

以下文件名相对根仓库。构建和 P8 资产仍按原忽略策略留在本机。

```text
a5ba0420c14996e2c18fbbd5d51432f7ef62c3ceb708e944b9a9dfdb629e81ed  npc/ooo/Makefile
bd223ece95eeffce08df9b53fef34f75ad33633e548f0a32975fba0eec788087  npc/ooo/build/linux/boot.log
0d5f4ca65c20754a44a0165c5b8f86569619178eb06c54f5b3bf61bd3c49955b  npc/ooo/build/linux/final/platform/boot.bin
db881e07db1383195c67056f3bdbac23c71e8d0939ee3e6a1f6dd7df89125d17  npc/ooo/build/linux/final/platform/linux-obj/Vp2_top
3cf1cb004bb1bed4a6338e5e1f5b71c34cbd6286336c3617ea34fb84f930f2a0  npc/ooo/build/linux/final/platform/linux-soc.v
4de76aab1bd1be716dd5400241397eb699aebee0cba0489486146f17490101f4  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/Makefile.at-boot
68a1b57e9b26e108cb30fca45c686b9c2bd04ab4b9cb84c91f7265f584998f32  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/inputs.json
9d1a1f37fbdf0fec16bafc88a31932f445464673680bbfb879036c2b6fb016db  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/progress.log
b029cc62fc88d8f4dc5b1942d8ba7ed7f74bb1c52047dbdbe94dd6a832e44a10  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/result.json
af67c503ce3cefdb470e101433547eb57d5268baa59597a85169d150bc8e8d2a  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/rx.uart
af67c503ce3cefdb470e101433547eb57d5268baa59597a85169d150bc8e8d2a  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/sent.uart
e7f784bf1a2651285eeb064cee73957c9b72561269ecbed721d2f24e66bbc8a9  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/source.sha256
f75d4fd802defd75e18653f752f5d986a09e79e127c6c3031c006f66789beb15  npc/ooo/build/linux/final/platform/linux-wb5ykn6g/tx.uart
62acd2a45a8f413c96a403ff5189275ab8151edb9fc3b7551841e936cb354b0f  npc/ooo/build/linux/final/platform/ooo.dtb
625829b09e20649e243b1ef0485b2926b52d9f7639afde8a7f22b39249e66835  npc/ooo/build/linux/platform/linux-o35x_ne3/inputs.json
0e1044b860a500a7616608b5c04910dd480e80e42b43c546d96257ac5a9449ef  npc/ooo/build/linux/platform/linux-o35x_ne3/progress.log
e1fa2f84dc4b1d08a259d9513d934f9895fd34e53797580899f418dad7384831  npc/ooo/build/linux/platform/linux-o35x_ne3/result.json
f4b2e85938c6ef6d10e6effee4a7bb3d7a171c747dec03db0cf9909f967714a8  npc/ooo/build/linux/platform/linux-o35x_ne3/source.sha256
e275f6cc8f1f6235d5da06b3f2fb43937c7c78c0f787a12a8e81f4aa6d7cf3a6  npc/ooo/build/linux/platform/linux-o35x_ne3/tx.uart
d4214e81b4b48f9e45699abb88b0733e23c3345e38966233e133b72207445f7c  npc/ooo/build/linux/recheck/compare.log
ed398ed245e56d103cb58ff198954a3dfc06449703d78e3ccfc33adacf324842  npc/ooo/build/linux/recheck/lint.log
5b3167ca037e2f6fe97a0332103f23d08e57c0d4bf8928d2beed447dfa0386de  npc/ooo/build/linux/recheck/platform/run-s4a8lw2v/inputs.json
0165fe488eb33e55b55c6fbc1fe552de7535f5710028e07988ee893b91adaf9b  npc/ooo/build/linux/recheck/platform/run-s4a8lw2v/verified.log
58deffc22e2155f84010173dd0c30d2306d012698c60e7f32677cb7640a81a20  npc/ooo/build/linux/recheck/platform.log
2a13f40f76821181aae3e381b55d3bdc93b2b1b3c0686767feb73c75891932e5  npc/ooo/build/linux/recheck/sv39/run-uhxx84do/inputs.json
3ae9c5cb9adcc7ae5a5c7832822f766bf4346169e547d6daa0961364dbf1e291  npc/ooo/build/linux/recheck/sv39.log
71c4f25fa4ea05cc53d0e98a667a9dd96054d6a58b266047f9d2744517afe038  npc/ooo/build/linux/sta/external_time/at250/ooo_core.rpt
2997e4377db351f07a43d355cb10fc369c7a0b3cadd9f5e359f015d8c9eac5ff  npc/ooo/build/linux/sta/external_time/at250/timing.json
0b6ded85f2e006295dc65a59765ce0b8b2a4a4411ec6839a6add07f176bb9e3c  npc/ooo/build/linux/sta/external_time/ooo_core.rpt
ca474852f108fc621b21d88018b8d54709e8846d2c62287bbfb389fba070fa2b  npc/ooo/build/linux/sta/external_time/timing.json
25979a0bda610e833368ac51e07ea257ff688e4409e91d8cd36b149aceffd07e  npc/ooo/build/linux/sta/ppa8/run-qmxjxnic/at250/ooo_core.rpt
287f304613bd4335baf85c68c5faafd7ff05ffa56472d604f9a6d0c2ef54d7a6  npc/ooo/build/linux/sta/ppa8/run-qmxjxnic/at250/timing.json
7e7f4ce5f257c376ec5963cf030bfb994145ac6f44971b7147a67b30a93bd229  npc/ooo/build/linux/sta/ppa8/run-qmxjxnic/ooo_core.rpt
e22510b35c0c31cd25e694afa901c9855faf6aeb5027453ca527ef256fa4f27e  npc/ooo/build/linux/sta/ppa8/run-qmxjxnic/summary.json
3ea3137a1cfa7f45cc97ffec04cd811986bc06126796f1c7e6bce9d432f9df49  npc/ooo/build/linux/tick/platform/linux-7n2ps6a1/inputs.json
b47c963d4128c70a97508784eb21afca07aab30bc698f127dcdb2ea6317a788b  npc/ooo/build/linux/tick/platform/linux-7n2ps6a1/progress.log
e1fa2f84dc4b1d08a259d9513d934f9895fd34e53797580899f418dad7384831  npc/ooo/build/linux/tick/platform/linux-7n2ps6a1/result.json
712848411b79a5dba387f51929396d39719d55ca6b59ba2f8486a7fab291f607  npc/ooo/build/linux/tick/platform/linux-7n2ps6a1/source.sha256
e275f6cc8f1f6235d5da06b3f2fb43937c7c78c0f787a12a8e81f4aa6d7cf3a6  npc/ooo/build/linux/tick/platform/linux-7n2ps6a1/tx.uart
56d48d7d9cbf2f3797ae360f5683100d57c0cfc12a4a350b3a51061061345d83  npc/ooo/build/linux/unit.log
a6278132f8da196047d199946767fb5bc774ff7350bf9a6277c9149fd0c42447  npc/ooo/platform/linux.cpp
d2bfb7dc43730e0f1af9eedc24f57b2f7647c27e399feacf94c9735c3e98a840  npc/ooo/platform/linux_console.py
1e0e12838b76830d32c8318d57b5bb0082d392edb94d50ef1b876bcf5dcf2f0f  npc/ooo/platform/linux_console_test.py
cf18eb62ca4f462c649608df386a99ce7f13e826c317e290da39db1bb04d337d  npc/ooo/platform/linux_images.py
30ae94fe67551d7ffb692df5268b607e28f7a72b1da82d130bc5f46a23c26acf  npc/ooo/platform/linux_images_test.py
6a9c842fb370de404a15c10186531cf10289d5a4812552d9d2529919d2f5cc86  npc/ooo/platform/linux_run.py
92ae838f62a9a4b08410f000ec7d4574fd638f3212c13c5282c95e88e5f5d445  npc/ooo/platform/soc.py
41cef755f45da6e7eed3c1b2d7794d09d9bd345ef4d07c1457deaa8a28a3aa53  npc/ooo/platform/uart.h
98a47b7abdf32df015d8800a7e2a7882f5fec0c5ce239c4e6e0e0fcac115806b  npc/ooo/platform/uart_test.cpp
a1aff9cc9f18e52ffba725c5ff5bc4984316f7d0a8101e12115dcfc4750ad2df  npc/ooo/rtl/ooo_cache_core.sv
6639e3b05c725661542541ccb52d954608b9c05cd1ffb550f1a8ec138aec079b  npc/ooo/rtl/ooo_core.sv
300623a9bd01d784e10a302244a1a0002d863961e5b504881066e26e2254d8f4  npc/ooo/rtl/ooo_priv.sv
5d10b9d42616d3357309b23dfa60a802ab946db5b04db0ffe6fb59d4a16d6e14  npc/ooo/sim/time_tb.sv
14c4609cd4f379feb415d98dcd9607a0e9e68f873cda51169ca121f0aee940f6  npc/ooo/system/axi.h
21e55b16a8f340a38dd6c5ec5fce6ed7cccee690abc43703f575d6356634025a  npc/ooo/system/p2_top.sv
d40672ca1d2dc414900d4bcfd909a4493156d7b06d12cd542d2d988458c30af6  npc/verif/build/linux-boot/nemu-p8/kernel.config
1535a3b4fcb7708de45c6659a123b46e45ce60f2d6ac9598f63aedd48b6dd3bf  npc/verif/build/linux-boot/nemu-p8/manifest.json
b519f20634cb103e3712f827eb1933d6b618de874faf493c3fdb1b97ccc71f68  npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.bin
a1b28fe4b0903e54031f836ac21bcbec52c9b4f8c3edda79700120bbd2942b36  npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.elf
4c25518e56a7253f909b7c9ab5f2a60a0e9c5083c8358f176a676e8cd736fdc3  npc/verif/build/linux-boot/nemu-p8/opensbi.config
155bfdd4bcc7c3ad33d67f7fe3f5003e1cb62069123a5f10dc5397990cc8cdea  npc/verif/build/linux-initramfs/nemu-p8/initramfs.cpio.gz
e67cc2a0dd004bd63bc1fc7ce780acd08845a7a01d47fc4c2130dc7f3bc35ec0  npc/verif/build/linux-kernel/nemu-p8/arch/riscv/boot/Image
89d21868568d16082113601d1b6d0df481ba4698997ad1eea7d128e7d38c2053  npc/verif/build/linux-kernel/nemu-p8/vmlinux
6580318c13f4750b98e191e69e2aa352412ca9b2cd2966306bce3cd5e26066c1  npc/verif/linux/initramfs/init
```
