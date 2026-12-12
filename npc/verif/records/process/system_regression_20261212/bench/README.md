# MicroBench 系统回归

2026-12-12。按[补测计划](../plan/README.md)实际执行 21 次完整的 `mainargs=test`。每次十项均打印 `* Passed.`，以程序内 `validate()` 检查，均见唯一 `MicroBench PASS` 和 DUT GOOD。共用 11 个输入，存在重复运行，不能算作 210 个不同场景。未运行 train、ref、huge。

- 当前正式 RTL 的 15 组 DIFF=1 均见端口 0、同址 REF GOOD、DUT GOOD，退出码 0。另有 2 组关闭 DIFF，1 组只改临时副本的 Z 诊断，3 组旧 NPC 对照。
- 核心回归为 qsort、queen、bf、fib、sieve、15pz、dinic、lzip、ssort、md5。明确拒绝 Ignored、缺例、重名、超时、坏终态和中止。逐组复核 EBREAK 与 final 窗口、三项计数守恒和 AXI 突发。延迟模型再用 [AMAT 工具](../../../../perf/amat_report.py) 校验。直通配置的延迟等式不适用。
- [检查器](check_bench.py) 按已知格式移除插进 UART 字符间的探针记录，保留原日志。将 XIP 的 bf 改成 fib、追加 ABORT、改返回码、改端口、计数检查改 FAIL、首例替换为 Ignored，六个内存负样本均拒绝。旧模型仅取应用结果和对照数据，不沿用现行模型合格结论。

## 新旧模型对照

两侧均用当前 NEMU REF `e43d0863`、同一个镜像、DIFF=1、PERF=1、PERF_R45=1、WITH_SDL=0、WITH_TRACE=0。每组十项全部执行，表中周期取 `PERF[final]`。WB 指该窗口有效写回事件。XIP 在 flash 执行、堆在 PSRAM。PSRAM 布局把程序搬入 PSRAM。SDRAM 堆布局从 flash 执行，堆在 SDRAM。

| 布局与镜像 SHA-256 前缀 | 旧 NPC a9a2f8b7 周期 | 新 NPC 187dbad5 周期 | 两侧 WB | 新版 DUT 与 REF 退出 PC |
|---|---:|---:|---:|---|
| XIP，65fa6592 | 21,687,668 | 21,687,668 | 1,270,327 | 0x30004f40 |
| SDRAM 堆，44cb7560 | 24,681,758 | 24,681,758 | 1,272,912 | 0x30004f40 |
| PSRAM，8a7fdc0e | 27,815,668 | 27,815,669 | 1,314,902 | 0x80004f30 |

旧版三次均出现初始化端口非零且宿主报告 PC 比 REF 低 4。三次应用结果正确，按现行宿主要求都不合格。新版修正。PSRAM 新增一拍，取指交付增一，`discarded=1`，WB 和气泡数不变，符合启动时 FENCE.I 撤销旧取指的观测。未按此单例推断普遍性能成本。SDRAM 堆两版均为 AXI 15,580 个 R 拍、3,956 个 B，突发与延迟检查无误。

## 直通与历史诊断

| 直通布局，DIFF=1 | final 周期 | WB | 判据 |
|---|---:|---:|---|
| XIP | 8,808,287 | 1,748,834 | 同址 GOOD |
| PSRAM | 10,288,986 | 1,790,924 | 同址 GOOD |
| X，SDRAM 堆正常缓存 | 6,404,264 | 1,751,942 | R 拍 15,580，B 3,903，突发长度正确 |
| Z，SDRAM 堆临时单拍 | 6,581,811 | 1,755,722 | R 拍 22,311，B 21,382，与 SDRAM 读写数逐项相等 |

沿用[原 X/Z 的用法](../../B3_STAGE8_PD_DEBUG.md)。X 使用现行 RTL。Z 仅在隔离副本将 D-cache `mmio_flag` 的 SDRAM 子条件替换成常量假，保留 I-cache、对拍分类、总线与颗粒模型。临时核 SHA-256 前缀 `78530785`，正式核仍为 `176c6639`。X/Z 采用相同的 `44cb7560`，二者的 bf 和 15pz 均通过。此轮没有改变工作区 RTL 或生成物。

## 历史周期能否复现

**可以。** 延迟比 3.5 下用当前核与 REF 复现两项[历史指标](../../RTL_STD_MODELS_FINAL.md)。旧 AM 取 `1c546b5`，microbench 取现有 am-kernels 工作树，根为 `22791cf`。锁定工作区的源码枚举顺序和编译时路径后，历史 SDRAM 堆镜像与 9 月 23 日现场 bin 逐字节一致。XIP 的程序从历史 AM 重建，未找到当时 XIP 镜像作逐字节比对。

| 用例（当前核 r=3.5） | 镜像前缀 | DIFF | final 周期 | WB |
|---|---|---|---:|---:|
| r35-mapped-historic-xip | 1c24bcf3 | 开 | **18,318,000** | **1,352,016** |
| r35-archive，SDRAM 堆 | c073286c | 开 | **15,329,912** | **1,354,816** |
| r35-mapped-current-xip | 29c1aaaf | 开 | 17,342,491 | 1,360,584 |
| r35-mapped-current-sdram-heap | 8163c522 | 开 | 14,328,696 | 1,364,062 |
| r35-historic-xip | a1452cf2 | 开 | 18,241,540 | 1,351,831 |
| r35-current-xip | d9310a4f | 开 | 17,369,331 | 1,356,547 |
| r35-current-sdram-heap | 1b2684e4 | 开 | 14,311,150 | 1,364,415 |
| r35-xip | 65fa6592 | 开 | 17,994,404 | 1,355,092 |
| r35-sdram-heap | 44cb7560 | 开 | 14,900,047 | 1,359,310 |
| perf-xip | 65fa6592 | 关 | 17,994,404 | 1,355,092 |
| perf-checkout-xip | 047e1b0e | 关 | 17,432,509 | 1,346,983 |

- `mapped` 和 `archive` 固定原工作区枚举顺序并恢复 `__FILE__` 前缀。`current` 和 `historic` 分别使用这次修复时的 AM、9 月 AM。对照第 1 与第 5 行，AM 和链接顺序相同，路径前缀不同，周期相差 76,460。断言文本嵌入绝对路径，改变只读段大小和后续地址。
- 默认副本的 `find` 顺序与原树不同，`main` 地址从 `0x30000948` 变为 `0x30003f30`。`checkout-xip` 只固定应用源文件顺序。其他无 current/historic/checkout 的新镜像用临时目录顺序。关闭对拍的两项按原 `make perf` 同等编译组合在隔离树中直接执行，未调用自动提交钩子。
- 路径、链接顺序、AM 代码及延迟比会影响统计，UART 轮询也会改变指令数。跨镜像周期差异不能直接计作 RTL 收益或退化。上述数字仅覆盖本次输入。

## 可复测入口

在工作区根目录执行。已实跑 [build_images.py](build_images.py) 再生成 11 个不同输入，分别与执行时镜像比对，字节全部一致。该脚本把原 `find` 列表固定在副本，使用 `-ffile-prefix-map` 复原运行时路径，不向原 AM 或 am-kernels 的 build 写入。实测 riscv64-linux-gnu-gcc 13.3.0、Verilator 5.050。旧模型和原始日志为本机保留资产。仅重测当前默认三组可直接执行第一段。

```bash
set -eu
r="$PWD/npc/verif/records/process/system_regression_20261212/bench"
w=$(mktemp -d)
ref="$PWD/nemu/build/riscv64-nemu-interpreter-so"
python3 -B "$r/build_images.py" "$w/img"
run_micro() {
  local name=$1 model=$2 image=$3 rc=0
  shift 3
  SIM_END=400000000 timeout 900 "$model" "$w/img/$image.bin" "$@" >"$w/$name.log" 2>&1 || rc=$?
  echo "$rc" >"$w/$name.rc"
  python3 -B "$r/check_bench.py" --directory "$w" "$name"
}
for image in xip sdram-heap psram; do
  run_micro "r45-new-$image" "$PWD/npc/build/ysyxSoCFull" "$image" "$ref"
done
```

其余对照可在同一 Bash 会话继续运行。临时构建模型 SHA-256 前缀随绝对路径等因素可能变化。现场直通为 `9a8b58d9`，Z 为 `32242b71`，3.5 开对拍为 `6231a610`、关闭为 `f11971d8`。

```bash
set -eu
export CCACHE_DIR="$w/ccache"
for kind in direct z r35 perf; do
  top="$w/$kind"
  mkdir "$top"
  tar --exclude=build --exclude=.git -cf - npc/{Makefile,.npc_config,vsrc,csrc,verif/perf} \
    npc/ysyxSoC/{perip,generated} | tar -C "$top" -xf -
  delay=0
  diff=1
  case "$kind" in
    z)
      python3 - "$top/npc/vsrc/ysyx_22040750.v" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
start = s.index('    assign mmio_flag = (I_cpu_rd_req || I_cpu_wr_req) &&')
needle = "(I_cpu_addr[31:27] == 5'h14)"
cut = s.index(needle, start)
p.write_text(s[:cut] + "(1'b0)" + s[cut + len(needle):])
PY
      ;;
    r35) delay=1 ;;
    perf) delay=1; diff=0 ;;
  esac
  make -C "$top/npc" WITH_TRACE=0 WITH_SDL=0 PERF="$delay" DIFF="$diff" \
    VERILATOR="verilator -j 3" build/ysyxSoCFull
done
for image in xip sdram-heap psram; do
  run_micro "direct-$image" "$w/direct/npc/build/ysyxSoCFull" "$image" "$ref"
  run_micro "r45-old-$image" "$r/../../system_repairs_20261212/backups/ysyxSoCFull" "$image" "$ref"
done
run_micro z-sdram-heap "$w/z/npc/build/ysyxSoCFull" sdram-heap "$ref"
for image in xip checkout-xip; do
  run_micro "perf-$image" "$w/perf/npc/build/ysyxSoCFull" "$image"
done
for image in xip sdram-heap archive current-xip current-sdram-heap historic-xip \
    mapped-historic-xip mapped-current-xip mapped-current-sdram-heap; do
  run_micro "r35-$image" "$w/r35/npc/build/ysyxSoCFull" "$image" "$ref"
done
python3 -B "$r/check_bench.py" --directory "$w"
```

本目录保留各组 `.log`、`.rc`、`results.json`、`models.sha256`、`rebuild.log`。有原始记录时直接执行 `python3 -B "$r/check_bench.py"` 可重新分析全部 21 份运行记录。日志 SHA-256 记录在结果 JSON 中。临时目录与控制台输出中的路径是当次环境信息。
