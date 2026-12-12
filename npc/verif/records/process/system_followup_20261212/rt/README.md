# RT-Thread 双启动、调度与写回复验

2026-12-12 · [补改计划](../plan/README.md) · [原始回归](../../system_regression_20261212/rt/README.md) · [原单变量对照](../../system_regression_20261212/compare/README.md)

**直通 SDRAM 已从停在 11,551 次 WB 恢复到完整执行 11 条命令，延迟比 4.5 下的重复写回也消失。** 本轮用原始镜像和参考库复验硬件。另用测试命令直接核实原系统的 RTC、目录和 utest 状态。此目录仅含测试、诊断、记录，产品变更由上级记录归档。

## 镜像与验收边界

首轮两模型包含修复后的核 `0c5cef5f` 和当时的 SDRAM 探针 `6181e68e`。随后的两个最终模型仅把该探针更新到 `c4734058`。全部是 RV64、`DIFF=1`、`WITH_TRACE=0`、`WITH_SDL=0`。直通为 `PERF=0`，R45 为 `PERF=1 PERF_R45=1`。完整 SHA-256 见各组 `result.json` 和 `source.sha256`。

| 模型 | 镜像和动作 | 结果 |
|---|---|---|
| 直通 `61b38026`、R45 `8ba8e068` | 原 PSRAM 双级启动 `cffb9fa1`，原 SDRAM 单级启动 `f1444c11` | 四组均按序完成预置 11 条命令，末条 `am_hello` 返回提示符 |
| 同上 | 原调度镜像 `ec4e61a0` | 两组 `am_hello startup` → MicroBench test 10/10 → `am_hello resume` → `RT SYNC PASS count=8`。八轮信号量唤醒与上下文检查通过，三项 PERF 自检正常。DUT、REF 同报 GOOD TRAP 于 `0x800200a4`，rc=0 |
| 同上 | 新增 API 测试镜像 `238f6381` | 两组均验证下述 API 状态。DUT、REF 同报 GOOD TRAP 于 `0x8001ff34`，rc=0 |
| 最终直通 `79c3f608`、R45 `56d7d011` | 再跑原 SDRAM 和短窗观测 | 两组均完成 11 条命令并返回提示符。两种时序的短窗对照均通过 |

- 启动判据包括实际对拍、AM 段非空、堆范围、四个 AM 命令的注册、`tshell` 与 `tidle0` 状态、命令顺序、hello 输出、空参数及新提示符。两张原 BIN 的归一化 UART 与上一轮默认 R45 各自逐字节一致。PSRAM 为 3,314 字节，SDRAM 为 3,324 字节。
- 原 shell 供后续交互，观察到完整端点后由测试控制器发送 SIGTERM，rc=−15。整段字节流先去 CR、去探针，再核对串口，单次大块写入不会截掉前半段。5,400 秒墙钟上限、1,500,000,000 半周期上限与连续三次快照无退休均判失败。仅对短窗诊断允许精确到达预设 `SIM_END`。
- 调度镜像在直通的 EBREAK 为 42,818,932 周期、4,913,743 次 WB，与原直通记录一致。R45 为 134,142,681 周期、4,000,089 次 WB。不同的等待与轮询次数会改变指令流，不据此比较相对性能。该客体检查线程调度和寄存器恢复，NEMU 的周期抢占原证据未重跑。
- PSRAM、调度和 API 结论来自首轮修后模型。最终探针的专项增测限于 SDRAM。首轮、最终两批均使用既有 REF `e43d0863`。

## 写回是否由有效读末拍触发

[原监视器](../../system_regression_20261212/rt/sdram_watch.sv)与[独立守卫](replacement_check.sv)通过 bind 注入诊断副本。守卫从 D-cache 的外部 R 通道 VALID、READY、LAST 和替换状态独立计算何时应回写，允许 AW 和 W 独立握手。按实际脏行替换逐笔核对一次地址、四个数据拍及一次应答。

| 观察窗口 | 目标行 AW 次数 | RVALID 为低时启动替换写次数 | 窗口 WB | 目标读末拍 → 最后 AW → 最后 B |
|---|---:|---:|---:|---|
| 修前直通，1,099,980 周期 | 7 | 3,575 | 11,551 | AW 最后一次在 764,675，末读与最后 B 都在 764,692 |
| 修后直通，同窗 | 1 | 0 | 16,591 | 768,288 → 768,294 → 768,311 |
| 修前 R45，6,499,980 周期 | 9 | 5,187 | 14,249 | AW 最后一次在 5,283,011，末读与最后 B 在 5,283,048 和 5,283,087 |
| 修后 R45，同窗 | 1 | 0 | 14,171 | 5,308,092 → 5,308,098 → 5,308,174 |

同一 `copy_bytes` 读 `0x30004960`，替换脏行 `0xa0004160`。直通修前在 RD_RELOAD 提前消费最后的 B，进入 RD_WB 后无新应答。修前 R45 的最后一个 B 晚到 39 拍，软件虽继续运行仍存在重复写。两组旧源码副本为真实负例，均被修后判据拒绝。修后两种时序都在 B 下一拍进入 RD_ALLOCATE，并继续访问 `0xa0004808` 和 `0x30004968`。

- 直通窗口共 721 次脏行替换，721 AW / 2,884 W / 721 B。R45 共 600 次，600 AW / 2,400 W / 600 B。均无多发、漏发、未决替换或次序错误。总线另有两次非替换类写入，故整窗总 AW 分别为 723 和 602。
- 修后仍实际观察到 127,666 和 485,688 个 `RLAST=1 && RVALID=0` 的 reload 周期。两组均未因此发起替换写或触发 SRAM 取数。表中“次数”仅按 AW 子状态机空闲时的启动计数，区别于条件持续为高的周期数。短窗正常结束标志为 rc=3 和对应的 2,200,000 或 13,000,000 半周期限制，不冒充整机正常退出。
- 两个修后版本在相同窗口中的 D-cache 计数、目标事件、访问序列、WB 序列分别完全一致。固定周期窗内修前、修后执行进度可能不同，不把 WB 差当作加速比。

### 探针能否正确看见第一拍

对照仅改变 `sdramprobe.sv`，另做独立的数据核对。原镜像 `.text` 的物理装入地址是 `0x30000158`，目标地址 `0xa0000000`。以 BIN 偏移 `0x158` 为起点解码 16 KiB 数据，与 32 位从端 `BASE W` 逐地址对账，同时检查字节使能和每个 32 字节突发末拍。

| 记录 | 旧探针，修后 RTL | 最终探针，同一 RTL |
|---|---|---|
| 直通和 R45 各自打印的写拍 | 4,096 | 4,096 |
| 正确窗口内的唯一地址 | 4,041，漏掉含首字在内的 55 个，混入 55 个窗外地址 | 4,096，数据、WSTRB、LAST 全部匹配 |
| 第一条写记录的字节偏移 | `0x4` | `0x0`，数据 `0x00000513` |

最终两组还把上游 D-cache 的 64 位写拍按低、高 32 位拆开核对。原 D-cache 探针仅记录前 20,000 拍，其中落入目标范围的 3,664 个 32 位子拍全部匹配。这个测试只覆盖上述范围，不能推断整个 SDRAM 容量或所有事务。

更新探针前后，各自的 UART 逐字节一致。直通 7 组、R45 35 组共同的性能快照均逐字段一致，无 `SDRAMPROBE RD-MISMATCH` 或其他探针告警。返回提示符前最后采样分别为第 35,000,000 周期退休 9,571,302 条和第 175,000,000 周期退休 6,236,048 条。此处的计数只作同一时序下的对照，无法据此给出命令的精确结束周期。

## 旧现象、接口和来源

- [读替换条件](../../../../../vsrc/ysyx_22040750.v#L1822)以活跃回填的有效末拍 `rd_x_done` 发起回写。[SRAM 读使能](../../../../../vsrc/ysyx_22040750.v#L1963)、D-cache 和 I-cache 的 MMIO 状态清除也核对了相同条件。`af7e672` 已用裸 RLAST 触发替换，`b8b2c8f` 拆分地址与数据机后两处沿用。`c5bac31` 可见回填完成条件与按 beat 组合的 RLAST，`c22472b` 将 Flash 数据读接入突发转换。`ac711cb` 提取两处表达式为 `wr_issue`，父版本已有相同条件。`65edf6c` 和上一轮修复后的 `176c6639` 都能复现。静态历史和动态复现的边界见 `evidence/prior/origin.log` 和[前次实测](../../system_regression_20261212/rt/README.md)，不推定最早发生动态停滞的提交。
- [API 客体](check_api.c)只在副本中加入 `apiproof` 命令，原 BSP 的设备、文件系统、时钟和测试注册均保留。`rt_device_find("uart")` 成功，`rt_device_find("rtc")` 为空。[gettimeofday](../../../../../../rt/components/libc/compilers/common/ctime.c#L486) 返回 −1，errno 为 EINVAL（22），秒数为 0。[date](../../../../../../rt/components/drivers/rtc/rtc.c#L280) 继续打印这个值，所以显示 1970。未验证实时时钟。
- [DFS 初始化](../../../../../../rt/components/dfs/dfs_v1/src/dfs.c#L92)挂载了 `/dev`。客体查到 `/dev`，未查到 `/` 的挂载。`dfs_file_open("/", O_DIRECTORY)` 返回 −ENOENT（−2），与 [ls](../../../../../../rt/components/dfs/dfs_v1/src/dfs_file.c#L779) 的 `No such directory` 相符。
- [utest](../../../../../../rt/components/utilities/utest/utest.c#L91) 的导出表为空，原 PSRAM、SDRAM ELF 的起止符号分别都在 `0x80027568` 和 `0xa0027568`。`utest_list` 完成枚举，执行的测试例数为 0。[memcheck](../../../../../../rt/src/mem.c#L565) 在检查出错后也会返回 0。判据同时核对未打印 `Memory block wrong:`、已分配字节数大于零且不超过峰值、峰值不超过总量。这些观察限于原镜像的已配能力，未添加 RTC 驱动、根文件系统或伪造测试例。

## 复测入口

从仓库根目录运行。离线校验包含原始证据哈希、两组修前负例、修后状态机及端点检查，以及对截断日志、对拍未启动、BAD TRAP、错误同步数、内存诊断和伪造探针告警的拒绝测试。

```bash
set -eu
r="$PWD/npc/verif/records/process/system_followup_20261212"
x="$r/rt"
python3 -B "$x/check_evidence.py"
```

现场复测依赖本轮 `evidence/images` 内保留的三张原 BIN、诊断镜像与 `evidence/prior` 的三份修前源码快照，随本地忽略资产保留。默认使用当前 REF，必须与实测摘要一致。请使用新临时目录，旧的长期驻留日志不能作为新结论。

```bash
w=$(mktemp -d)
unset CACHESIM_TRACE PERF_CTR_TRACE RETIRE_TRACE
python3 -B "$r/integration/models.py" "$w/release"
cp -a "$w/release/npc" "$w/first"
gzip -dc "$x/evidence/prior/sdramprobe.sv.gz" > "$w/first/verif/perf/sdramprobe.sv"
cp -a "$w/first" "$w/old"
gzip -dc "$x/evidence/prior/ysyx_22040750.v.gz" > "$w/old/vsrc/ysyx_22040750.v"
gzip -dc "$x/evidence/prior/vga_top_apb.v.gz" > "$w/old/ysyxSoC/perip/vga/vga_top_apb.v"
gzip -dc "$x/evidence/images/api.bin.gz" > "$w/api.bin"
for mode in fast r45
do
    delay=0
    api=api
    if [ "$mode" = r45 ]
    then
        delay=1
        api=api-r45
    fi
    dst="$w/models/$mode"
    NPC_HOME="$w/first" CCACHE_DIR="$w/ccache" make -C "$w/first" \
        BUILD_DIR="$dst" PERF="$delay" PERF_R45="$delay" WITH_TRACE=0 \
        WITH_SDL=0 DIFF=1 'VERILATOR=verilator -j 3' "$dst/ysyxSoCFull"
    python3 -B "$x/run_rt.py" "$dst/ysyxSoCFull" "$w/$mode"
    python3 -B "$x/api_rt.py" "$dst/ysyxSoCFull" "$w/$api" --image "$w/api.bin"
    python3 -B "$x/run_rt.py" "$w/release/$mode/ysyxSoCFull" "$w/final/$mode" --cases sdram
done
python3 -B "$x/watch_rt.py" "$w/old" "$w/before" --before
python3 -B "$x/watch_rt.py" "$w/first" "$w/after"
python3 -B "$x/watch_rt.py" "$w/release/npc" "$w/final/after"
python3 -B "$x/check_evidence.py" --root "$w"
```

去掉 `api_rt.py` 的 `--image` 参数可从新副本构建 API 客体，嵌入路径和构建时刻会改变镜像哈希。原 RT 镜像的构建入口、BSP 预置命令及以往的 NEMU 时钟与图形验证仍见[原记录](../../system_regression_20261212/rt/README.md)。
