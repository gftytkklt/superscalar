# SDRAM 末拍、宽拆桥和回归判定

2026-12-12，按[修复计划](../plan/README.md)复查[原静态反例](../../system_review_20261212/fabric/README.md)。**确认上半区突发末字会写坏下半区同位置数据。** 改为随命令寄存 rank 后，直连 32 位控制器和生成的 64 位 AXI4SDRAM 两层回归均通过。本记录只覆盖单笔在途的 SDRAM 路径，不改变 NCR、LPR、Linux M2 的状态。

## 复现与修复

以下位置相对 [npc/ysyxSoC](../../../../../ysyxSoC/) 或 [npc/verif/sdram](../../../../sdram/README.md)。实验使用原有 Verilator 5.050、Icarus Verilog 12，在临时目录编译，未运行会提交或重生成顶层的 Make 目标。

| 项目 | 改前与触发条件 | 本批改动及结果 |
|---|---|---|
| rank 错位 | `sdram_axi_pmem.v` 第 151、310 行附近，末拍接受沿清除请求状态，地址可退回空闲 AR。控制器已寄存 READ/WRITE 命令、bank 和列，rank 仍取实时 bit26。颗粒在反相时钟上升沿可能选错 rank | [sdram_axi_core.v](../../../../../ysyxSoC/perip/sdram/core_sdram_axi4/sdram_axi_core.v) 第 518、731 行起用 `rank_q` 与命令同步。两个 rank 同地址哨兵与 128 MiB 末行均能保持 |
| 两个 rank 的初始化与维护 | 原 [sdram.v](../../../../../ysyxSoC/perip/sdram/sdram.v) 只有单 rank 片选，控制器全局初始化、刷新、全部预充仅发一组命令 | 第 163 行起仅广播 LOAD MODE、REFRESH、PRECHARGE ALL，普通访问保持单选。TB 在颗粒时钟沿检查片选和管理命令计数 |
| R 端口方向 | [axi64to32.v](../../../../../ysyxSoC/perip/amba/axi64to32.v) 第 58 行和 [axi4_delayer.v](../../../../../ysyxSoC/perip/amba/axi4_delayer.v) 第 63 行将目标侧 RVALID、RDATA、RRESP、RID、RLAST 声明为输出。独立 Icarus TB 驱动这些信号时无法展开 | 两处各五根响应信号改为输入，RREADY 仍输出。桥独立测试、生成模块直通和开启延迟均通过 |
| 请求握手后的无效载荷 | 旧桥从实时 AWSIZE 推断后续 W 宽度，从实时 ARID 取 RID，重组时只取高半拍 RRESP。仅改方向后仍能复现 | 桥第 81、126、164 行附近，AW 握手后记住宽度至 B，未见 AW 时阻止 W 先行，保留 AW/W 同拍路径。RID 取返回通道，两半错误以 DECERR 优先于 SLVERR 合并 |
| TB 漏检 | 旧读任务每收一拍再空等一个上升沿，可能漏掉已握手的下一拍。B/C 数据重复，E 第一轮结果直接被覆盖，超时与错误也走 `$finish` | [控制器 TB](../../../../sdram/tb_sdram_ctrl.sv) 按上升沿逐拍采样，检查 RLAST、ID、响应码与无请求的响应。B/C 按字变化，E 两轮独立比对。G 起点修为 0xa00007fc，保留跨列并规避原来的跨 4 KiB 突发。H 测双 rank，I 测边界和背压。错误改为 `$fatal`，[脚本](../../../../sdram/run.sh) 同时核对返回码、错误标记、场景数和唯一成功标记 |

### 原控制器与旧脚本对照

在保留原工作树差异的隔离副本中，给旧 TB 末尾的 `if (errors == 0)` 前加 H。向 0xa0008000 和 0xa4008000 各写 8 个字，分别为 `0x11110000+i` 与 `0x22220000+i`，再从 0xa0008000 突发读 8 个字并与第一组比较。执行旧 `CCACHE_DISABLE=1 ./run.sh`，得到以下证据。旧脚本退出码仍为 0。保留该旧 TB 和脚本，仅换入控制器与颗粒修复后，同一复现通过。

```text
[TB] H MISMATCH beat 7 addr=a000801c exp=11110007 got=22220007
[TB] FAILURES: 1
```

### 宽拆桥独立实验

在 `npc/verif/sdram` 对[桥 TB](../../../../sdram/tb_axi64to32.sv)执行如下命令。改前同样方式指定原 `axi64to32.v`，Icarus 报 `out_rvalid Unable to assign to unresolved wires` 等错误。只改单个桥的五根端口方向后再跑，10 次检查报错，含重复的停顿周期，涉及低半拍、高半拍保持与交付、RID、低半拍错误丢失和 W 先到。完整修复后返回 0，输出 `[BRIDGE] ALL PASS`。

```bash
d=$(mktemp -d)
iverilog -g2012 -s tb_axi64to32 -o "$d/bridge" \
  ../../ysyxSoC/perip/amba/axi64to32.v tb_axi64to32.sv && vvp "$d/bridge"
```

### 常规正负测试

以下命令从 `npc/verif/sdram` 分别执行。新脚本分别编译 64 位宽拆桥和 32 位直连控制器，不修改原有 `obj_dir`。

| 命令 | 本轮结果 |
|---|---|
| `CCACHE_DISABLE=1 ./run.sh` | 退出 0。BRIDGE 和 TB 各一次 ALL PASS，A–I 完整。相邻周期均有读握手的次数为 7，LOAD MODE 为 1，REFRESH 为 10 |
| `CCACHE_DISABLE=1 ./run.sh +inject_e_first` | 退出 1。E 首轮第 1 号字在 0xa0005004，期待 55550001，实际 aaaafffe，FAILURES 为 1。缺少 TB 成功标记 |
| `CCACHE_DISABLE=1 ./run.sh +inject_timeout` | 退出 1。出现 GLOBAL TIMEOUT，缺少 TB 成功标记 |

### 生成模块串联实验

从原生成物抽出 AXI4SDRAM，串接 `axi4_delayer → axi64to32 → sdram_top_axi → sdram`。用[临时 TB 差异](combined_tb.patch)把修复后的直连 BFM 改为 64 位，**只写临时文件**。4×64 位 INCR 访问两个 rank 和最后 32 字节，握手后扰动 AW 地址和宽度、AR 地址和 ID，另测 0xa2000000 上的 64 位单拍 FIXED。直通与本地 R45 分支均返回 0，`AXI4SDRAM PASS`，LOAD MODE 各 1 次，REFRESH 分别 9 和 23 次。下列命令从工作区根目录执行。

```bash
set -euo pipefail
d=$(mktemp -d)
p=npc/ysyxSoC/perip
r=npc/verif/records/process/system_repairs_20261212/fabric
patch -o "$d/probe.sv" npc/verif/sdram/tb_sdram_ctrl.sv < "$r/combined_tb.patch"
sed -n '/^module AXI4SDRAM(/,/^endmodule/p' \
  "$p/../generated/ysyxSoCFull.v" > "$d/AXI4SDRAM.v"
for mode in bypass r45; do
  flags=()
  if [[ "$mode" == r45 ]]; then flags=(-DPERF_DELAY -DPERF_DELAY_R45); fi
  CCACHE_DISABLE=1 verilator --binary -j 2 -Wno-fatal --timescale 1ns/1ps -O2 \
    --top-module tb --Mdir "$d/$mode" "${flags[@]}" \
    "$p"/amba/{axi4_delayer,axi64to32}.v "$p"/sdram/sdram_top_axi.v \
    "$p"/sdram/core_sdram_axi4/sdram_axi{,_core,_pmem}.v "$p"/sdram/sdram.v \
    "$d/AXI4SDRAM.v" "$d/probe.sv" -o test
  "$d/$mode/test"
done
```

**回退对照**在直通配置下仅将上述文件列表中的 `sdram_axi_core.v` 换为改前工作树副本，保留新的颗粒广播、桥与 TB。返回 1。地址 0xa0008018 的低 32 位正确，高 32 位被 rank 1 最后一字覆盖，与 32 位直连实验指向同一个 0xa000801c。

```text
[TB] H-rank0 MISMATCH beat 3 addr=a0008018 exp=01234567fedcba9b got=89abcdeefedcba9b
```

## 容量、源文件及恢复边界

- [SoC.scala](../../../../../ysyxSoC/soc/SoC.scala) 第 44 行把起点 0xa0000000 的长度由 0x02000000 改为 0x08000000，与两个 64 MiB rank、链接脚本和现行核范围一致。已同步现有 `rocket-chip/src/main/scala/ysyxSoC/SoC.scala` 未跟踪副本，`cmp` 一致。保持原有 TransferSizes。没有重新生成 Chisel 或编辑 [ysyxSoCFull.v](../../../../../ysyxSoC/generated/ysyxSoCFull.v)，其 SHA-256 仍为 `56a7a98bb3ea31cc8b1eee0be23584021dd33ac3b5383c34aa97db5f6293fdba`。
- 现有生成物第 594、616 行附近对 SDRAM 端点只检查地址位 31、29、28。合法区间 [0xa0000000, 0xa8000000) 可选中，0xa8000000、0xe0000000 等仍可能别名。本次只校正声明与合法范围内的数据路径。越界错误策略、重生成后路由、CPU 逐出与重填、多 ID 并发、板级时序和性能校准不在上述实验覆盖内。
- [ysyxSoC.patch](ysyxSoC.patch) 为嵌套库本轮五个跟踪文件的纯增量，SHA-256 为 `c37962c79ed29c2b1aada91e17b815edb1519d481208d6322afaa24086111c70`。以改前工作树为基准，保留并排除原有 delayer R45、控制器注释和 rocket-chip 等差异。已分别在改前副本和 8bbca288 的干净文件副本检查并应用，前者逐文件与修复后工作树一致。当前嵌套库反向检查通过。根提交不自动包含此补丁、既有嵌套差异或未跟踪 Scala 副本。
- 在另一份**尚未修复的**嵌套树上，从工作区根目录运行下列检查和导入。已有修复的现场无需重复应用。正常生成流程会把 `soc/` 复制到 rocket-chip。若直接复用本地副本，需对照其独立差异同步同一行。干净库也需另备原有 R45 配置方可复现对应延迟实验。

```bash
patchfile="$PWD/npc/verif/records/process/system_repairs_20261212/fabric/ysyxSoC.patch"
git -C npc/ysyxSoC apply --check "$patchfile" && git -C npc/ysyxSoC apply "$patchfile"
```
