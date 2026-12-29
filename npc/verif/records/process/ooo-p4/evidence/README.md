# OOO-P4 · 单宽评审复现与证据

2026-12-29 · [结论和待裁决项](../README.md) · [计量器](../../../../../ooo/system/ipc.py) · [原三方检查器](../../../../../ooo/system/oracle.py)

根仓 `ooo@d63346e376635444ad3b33b859348704b26fe7f0` 加本单元 Makefile 和脚本。未改 RTL、原 SoC 选源、默认 NEMU 或时基。以下命令从仓库根目录开始。使用已有 Verilator 5.050、Python 3.12.3、P2 裸核模型及隔离 REF 构建依赖。输出由 `BUILD` 隔离。

## 复跑

```bash
cd npc/ooo
make BUILD=build/p4/baseline JOBS=4 ipc
```

使用输出的 `IPC baseline` 路径，本次为 `build/p4/baseline/ipc/run-sohrkj5_`。每次新建目录。两核各自编译，`ref/` 由原 `riscv64-ref_defconfig` 隔离构建。每份镜像和延迟组合都启动新进程。模型参数 `none exception --no-clint` 表示无 AXI 错误注入，借用以陷入为终点、无 RAM 签名的入口并关闭新核外壳的 MTIP 输入。原核保留自己的连接，程序不开中断。检查器按数学预期逐条核对 PC、指令、rd、值及唯一终止事件，再调用 REF 核对两核的程序序和全部 GPR。

### 窗口复算

以下用循环入口 PC 定位两端，独立于计量器的退休条数索引。替换为复跑输出目录。汇编可用 `riscv64-linux-gnu-objdump -b binary -m riscv:rv64 -D --adjust-vma=0x30000000 "$out/independent.bin"` 核验。每个 `*.trace` 和同名 `*.bus` 分别保留 CPU 事件及实际 AXI 握手。

```bash
out=build/p4/baseline/ipc/run-sohrkj5_
grep -h 'PASS' "$out"/{independent,chain}-[03].log
python3 -B - "$out" <<'PY'
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json, sys
p = Path(sys.argv[1])
s = json.loads((p/'summary.json').read_text())
assert len(s['results']) == 8 and len(s['sha256']) == 26
for path, digest in s['sha256'].items():
    assert sha256(Path(path).read_bytes()).hexdigest() == digest, path
for key, metrics in s['results'].items():
    rows = [line.split() for line in (p/(key+'.trace')).read_text().splitlines()]
    heads = [int(r[0],16) for r in rows if r[1:3] == ['R','30000020']]
    assert len(heads) == 67 and len(rows) == 4431
    lo, hi = heads[2], heads[66]
    gaps = Counter((a[2] == '30000124', int(b[0],16) - int(a[0],16))
                   for a,b in zip(rows,rows[1:]) if lo <= int(a[0],16) < hi)
    assert (lo,hi,hi-lo,gaps.total()) == tuple(metrics[k] for k in ('start','stop','cycles','retired'))
    print(key, lo, hi, gaps, gaps.total() / (hi-lo))
PY
```

四组 REF 日志均为 `retired=4430 transfers=0 terminal=EBREAK`。两种负载和两档延迟都得到下列间隔分布。每例有 80 对 Flash AR/R。新核延迟 0 / 3 最后响应拍为 373 / 853，原核为 311 / 791。各窗口内总线无握手。CPU 轨迹周期按十六进制读，总线按十进制读。

```text
independent-0-old   388 4676 Counter({(False, 1): 4160, (True, 2): 64}) 0.9850746268656716
independent-0-ooo   517 9093 Counter({(False, 2): 4160, (True, 4): 64}) 0.4925373134328358
chain-3-old         868 5156 Counter({(False, 1): 4160, (True, 2): 64}) 0.9850746268656716
chain-3-ooo         997 9573 Counter({(False, 2): 4160, (True, 4): 64}) 0.4925373134328358
```

新核 `independent-0-ooo.trace` 中下列三行显示回跳、计时首拍和下一次退休。

```text
201 R 30000124 ee0f9ee3 0 0 0 0 0
205 R 30000020 108093 1 9 0 0 0
207 R 30000024 110113 2 9 0 0 0
```

**补充检查。** 使用独立临时副本逐项注错，调用 `measure`，通过 [rejected](../../../../../ooo/system/run.py#L69) 核对拒绝原因。11 项均拒绝。此项单独执行，未计入 `make ipc` 的八次实跑。

| 输入 | 一次注入一个错误 |
|---|---|
| independent-0-ooo.trace | 删除或重复第 141 行、将该行写回 9 改成 8、以 chain 镜像和预期核对、末行 cause 改 2、删除终止事件 |
| independent-0-ooo.bus | 删除最后的 R、删除最后一对 AR/R、首个 AR 改 AW、首个响应 0x13 改 0x12、在第 517 和 518 拍插入首字的 AR/R |

独立复核确认原核、新核及 REF 的逐条结果，另检查末行补零字的覆盖。本轮开发时先用 P3 留存的原核和 REF 对照，再接入自动重建和末行检查。三轮八份 trace、八份 bus 均逐字节一致。最终 `summary.json` 记录本次脚本、模型、REF、镜像和轨迹的 26 个 SHA-256，均已复核。路径和构建目录会影响复跑的二进制及清单指纹。

```text
52873d9fc2cc42deccd9bc4d44b2f1e2a915db151f4b939292c455c4b9619a98  Makefile
89ad97395f04a6e302fbd81480120c1bfd65a61c7deaea08afdfbe853bf77e76  system/ipc.py
2438af20987977cfa1b5f98fb19405eb9d4e1347a0c20daaded71670f061b915  build/p4/baseline/ipc/run-sohrkj5_/summary.json
780f15f95c2664d08205a8d3c1f8b7c27c6eb04a69c18936ad291a6e3ab5c301  build/p4/baseline/ipc/run-sohrkj5_/ref/ref.so
1322fb8863402f01ebf690352cdbbffa45ba472726d85134c1323dc61599dd6c  build/p4/baseline/ipc/run-sohrkj5_/independent.bin
e48f751a86a15b149e16d517f52cd330f64f6487cf8db1bc577d205f275747a6  build/p4/baseline/ipc/run-sohrkj5_/chain.bin
```

<a id="sta"></a>
## 复核既有网表

沿用 [P3 额外综合步骤](../../ooo-p3/linux/evidence/README.md#核内时序复现)的 `PLATFORM=1`、`OOO_EXTERNAL_TIME`、8 项 ROB、紧凑除法器。直接解析已有网表和报告。本轮没有重做综合，也没有把默认平台的面积混入外部时基核。

```bash
python3 -B - <<'PY'
from pathlib import Path
import ppa
p = Path("build/linux/sta/external_time")
for d in (p,p/"at250"):
    print(d, ppa.metrics(d))
PY
cd build/linux/sta/external_time
sha256sum ooo_core.netlist.v at250/ooo_core.netlist.v
sed -n '5p;30,32p;328,346p' ooo_core.rpt
grep -A5 -E 'DFF_X1 (_74290_|_74042_) ' ooo_core.netlist.v
```

两份网表 SHA-256 均为 `88e438f34527a64e14a97b4ec70d4a0fd2ec24cf79907fa5dbd6c8fac27d8c8d`。500 MHz 报告首条路径从 `_74290_:Q` 至 `_74042_:D`，网表对应 `done_5_` 和 `value[0]_63_`。核内理想时钟、无布线，路径 3.906 ns，建立检查 0.041 ns，估算 253.364 MHz。两频点均 39,697 个单元、70,878.094 µm²。

| 约束 | 建立 WNS | 建立 TNS | 无波形总功率 | 网络开关项 | 库表越界告警 |
|---|---:|---:|---:|---:|---:|
| 500 MHz | −1.947 ns | −11,557.036 ns | 67.43 mW | 0 | 10 |
| 250 MHz | +0.053 ns | 0 ns | 62.86 mW | 0 | 10 |

此表只适用于 P3 核内对照。裸核热循环的配置不同，未将这两组数据相乘估计能耗或系统吞吐。
