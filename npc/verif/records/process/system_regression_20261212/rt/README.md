# RT-Thread 系统回归与 SDRAM 停滞复现

2026-12-12，按 [RUN_GUIDE §4](../../../../docs/RUN_GUIDE.md) 和[补测计划](../plan/README.md)执行。沿用当前生产镜像工具、AM、RT-Thread 5.0.1 和四个 AM 应用。所有构建都用独立副本，无课程自动提交入口。这里的整机用例均为 RV64、`DIFF=1`、`WITH_SDL=0`、`WITH_TRACE=0`，同一启动方式的各个 NPC 共用相同的 BIN 和新 REF。板卡原配方与交互见 [NVBoard 实测](../nvboard/README.md)。

## 实测结论

| 运行路径 | 最后达到的检查点 | 结论 |
|---|---|---|
| 当前默认 R45，PSRAM | 两级搬移后打印堆范围 `0x8003d000..0x80400000`，11 条原预置命令、hello 输出及再次显示 `msh />` | 启动与命令窗口通过。随后驻留，900 秒外部限时收尾，rc=124 |
| 当前默认 R45，SDRAM | 单级搬移后打印堆范围 `0xa003d000..0xa8000000`。首轮 900 秒内已打印前 10 条并开始回显第 11 条，rc=124 | 同镜像重测 852.35 秒，11 条命令、hello 和最终提示符齐全，按事件发送 SIGTERM。存在重复回写 |
| 直通 PSRAM，新旧源码 | 两次都到达 hello 后的提示符，控制器按事件发送 SIGTERM。两版与当前 R45 的归一化 UART 共 3,314 字节，均为 `a9a9bfadf70b9f7558d024d20c1cc2f90ccae65c03fa78a3ace026f9bec77bf1` | 三份串口逐字节相同 |
| 直通 SDRAM，新旧源码 | 引导搬运阶段停止退休，均未到达 RT。两份 18,476 行访问轨迹及两份 12,513 行握手记录分别完全一致 | **失败，改前源码同现** |
| 当前直通 PSRAM，调度测试镜像 | `am_hello startup`、`am_microbench test` 十项全过、`am_hello resume`、`RT SYNC PASS count=8`，42,818,932 周期、4,913,743 次退休，三项 PERF 自检通过 | 正常退出，rc=0，REF 和 DUT 同在 `0x800200a4` 报 GOOD TRAP |
| NEMU 独立解释器，RT 定时抢占 | 1,001,004 µs 得 99 tick，信号量等 5 tick 返回 -2，软件定时器一次回调耗时 108,001 µs，记录同优先级中断调度 20 次 | `F47 RT GUEST PASS`，GOOD TRAP，rc=0 |
| NEMU 独立解释器，RT 应用 | hello 参数 before → MicroBench 十项全过 → typing → snake → hello 参数 after → ps → done | 四应用都返回，GOOD TRAP，rc=0 |

PSRAM 和 SDRAM 都按 `update` 重建四个应用。原配置的 AM 应用 data/bss 为 2,612 和 44,620 字节。`ps` 可见 `tshell` 为 running、`tidle0` 为 ready。原样命令次序为 `help date version free ps pwd ls memtrace memcheck utest_list am_hello`，末条须打印 `Hello, AbstractMachine!` 和 `mainargs = ''.` 并返回提示符。`date` 提示找不到 RTC，`ls` 显示 `No such directory`，`utest` 自报 0 个用例。本次仅验证命令路径，未验证挂载、实时时钟或内核 utest 套件，也没有通过打印堆上界推断 128 MiB 地址空间全测。

- [rt_sync.c](rt_sync.c) 只加入测试副本。在 shell 与优先级 8 的工作线程之间做 8 轮信号量阻塞、唤醒及恢复，核对线程身份、计数顺序与 s2/s3 哨兵。NPC 上验证实际调度和上下文切换。NPC 的 `__am_timer_init` 为空，周期抢占结论限于下述 NEMU 测试。
- [clock_guest.c](clock_guest.c) 与 CRP-F0047 本地 guest 完全相同，SHA-256 为 `b929d0c0f51fe164e0e6d9de33f1132a71a9e6c7f87b4a8427d1204f92da6a9a`。两个优先级 8、时间片 2 的线程在忙循环中推进 138,162 和 24,780 次，检查寄存器和调度钩子。时间及次数会随宿主变化。
- [rt_apps.c](rt_apps.c) 保留实际 AM 读写，在测试副本链接层注入 A、ESC、Q。打字程序的 Wrong 从 0 增至 1，提交 4 帧、480,896 像素。蛇程序显示 GAME OVER 和退出提示，提交 49 帧、28,736 像素。数字统计的是绘制请求与同步次数，键值来自测试夹具。两个 NEMU 用例均在副本链接脚本补入应用 data/bss 的边界符号。
- 另外使用[历史 R45 备份](../../system_repairs_20261212/README.md)配当前 REF 检查旧文件。PSRAM 和 SDRAM 分别在 `0x8002053c`、`0xa002053c` 的 `ienabled` 中执行 `csrr a0,mstatus` 后 DIFF ABORT。REF `0xa00000088`，DUT `0xa00001888`，寄存器差 `0x1800`，两个进程仍返回 0。该文件早于当前修复前源码，严谨的新旧对照另用 `65edf6c` 重建。

再用下方命令分别从空目录重建并端到端复测 `sync`、`clock`、`apps`。三项均以 GOOD TRAP 和 rc=0 结束。第二次 NPC 调度镜像用时 42,760,765 周期、4,910,571 次退休，终态仍为 `0x800200a4`。NEMU 检出 100 tick、16 次中断调度，两个图形应用的同步帧数仍为 4 和 49。构建时刻和嵌入路径会影响二进制内容，两个镜像的周期差不作为性能比较。

## 直通 SDRAM 为什么没有启动

相同镜像从 Flash 复制到 SDRAM，在 `copy_bytes` 的 `0x30000070` 分支后不再有 WB。最后两条数据访问为写 `0xa0004800`、读 `0x30004960`。`SIM_END=12000000` 的独立短窗中，新旧两版的退休数均从第 8 个十万周期快照起固定为 11,551，LSU 固定为 2,305，至第 59 个快照仍不变。两版访问轨迹 SHA-256 同为 `4cda0c84f3b2e52531e6b50b122feaf6ff339f183db0f4ba3f45df9bdec85ad9`。旧版快照周期标签比新版小 1，其余 14 列逐项相同。限时日志均记 `reach SIM_END`，旧版 rc=0，当前 rc=3。另有长窗口复现同一停点。旧源码跑到 `SIM_END=500000000`，周期数 249,999,980，rc=0。当前源码最后快照为 230,000,000 周期，随后达到 1,200 秒墙钟限制。两次测试控制器都按失败退出。

[只读 bind 观测](sdram_watch.sv)显示，Flash 突发转换器的 [RLAST](../../../../../vsrc/ysyx_22040750.v#L4802) 可以在 RVALID 尚未生效时为 1。DCache 的 [wr_issue](../../../../../vsrc/ysyx_22040750.v#L1811) 用 RLAST 与脏标记启动替换写回，缺少实际末拍传输条件。[读缺失状态机](../../../../../vsrc/ysyx_22040750.v#L2174) 则等待真正的 `rd_x_done`。两个时点错开，旧的脏行被反复写回。

| 该次读请求 | 直通，改前与当前源码 | R45，当前源码 |
|---|---|---|
| `RVALID=0` 且 `RLAST=1` 时首次置 `wr_issue` | 周期 764,538 | 周期 5,282,362 |
| 针对 `0xa0004160` 的 AW 握手 | 7 次 | 9 次 |
| 真正末读 R 握手 | 764,692 | 5,283,048 |
| 最后一次写响应 B 握手 | 764,692，与末读同拍 | 5,283,087 |
| 结果 | 764,693 已在 `RD_WB`，AW/W 子机皆空闲、`b_pend=0`，继续等已消费的 B | 5,283,088 进入 `RD_ALLOCATE`，继续引导 |

直通两版的握手记录 SHA-256 均为 `8061807db1f0fb6a4f8540dd759e4607b951457f56f781989e36f3676e770760`。直通 2,200,000 半周期限制内，标记到 3,575 次 `AW_IDLE && wr_issue && replace_dirty && RLAST && !RVALID`。R45 在 13,000,000 半周期限制内也有 5,187 次。R45 启动可达，仍存在重复写和访存统计失真风险。[单变量对照](../compare/README.md)记录了独立临时副本中的因果检验。本目录仅增加观测和测试，无产品修复。

## 复测

原始日志在场时可先运行 `python3 -B npc/verif/records/process/system_regression_20261212/rt/check_evidence.py --reproduce`，核对本轮结果，包含已知失败。去掉 `--reproduce` 时，因重复回写和直通 SDRAM 停滞返回 1。

以下从工作区根目录执行，现有默认模型和 REF 的身份见[模型记录](../models/README.md)。脚本只运行副本里的 `update`、`image`，从 ELF 复核装载地址。运行参数和哈希写入各自的 `result.json`。`psram` 和 `sdram` 常驻，默认 1,800 秒墙钟上限与 500,000,000 半周期上限，只有命令、输出、提示符依序齐全才主动停止。提前退出、对拍异常、连续三次快照无退休或到达任一上限会报错。`clock`、`apps`、`sync` 必须自然退出。

```bash
set -eu
r="$PWD/npc/verif/records/process/system_regression_20261212"
x="$r/rt"
work=$(mktemp -d)
python3 -B "$x/rt_regress.py" clock --output "$work/clock"
python3 -B "$x/rt_regress.py" apps --output "$work/apps"
python3 -B "$x/rt_regress.py" psram --output "$work/psram"
python3 -B "$x/rt_regress.py" sdram --output "$work/sdram"
```

直通对照需要先按模型记录复原改前副本。下例将旧版无板卡的直通机单独构建。`--old` 在同一 BIN 和 REF 上检查两个模型的归一化串口。`nv` 只生成板卡交互镜像，预置 `am_hello rtc` 和 `am_snake`。保留原命令的板卡镜像可用 `sdram --build-only --with-sdl` 或 `psram --build-only --with-sdl`。

```bash
python3 -B "$r/models/build_models.py" "$work" --compare-old
old="$work/oldmodels/npc"
fast="$work/models/fast/ysyxSoCFull"
base="$work/rt-baseline/ysyxSoCFull"
NPC_HOME="$old" CCACHE_DIR="$work/ccache" make -C "$old" \
    BUILD_DIR="$work/rt-baseline" INC_PATH="$old/csrc/include" \
    WITH_SDL=0 WITH_TRACE=0 DIFF=1 PERF=0 'VERILATOR=verilator -j 4' "$base"
python3 -B "$x/rt_regress.py" psram --npc "$fast" --old "$base" --output "$work/ps-pair"
python3 -B "$x/rt_regress.py" sync --npc "$fast" --output "$work/sync"
python3 -B "$x/rt_regress.py" nv --output "$work/nv-image"
```

使用同一 SDRAM 镜像重现短窗及握手。若只跑诊断，可先通过 `sdram --build-only --output "$work/sdram"` 生成镜像。`SIM_END` 到点属于截断，下面的命令保留真实返回码。`RTDC` 在 DCache 边界取样，`RTCV` 在宽度转换器取样，通道位序为 VALID、READY、可选 LAST。当前源码的 `RETIRE_TRACE` 为有效 WB，旧源码不支持此输出。

```bash
img="$work/sdram/rt/bsp/abstract-machine/build/rtthread-riscv64-npc.bin"
ref="$PWD/nemu/build/riscv64-nemu-interpreter-so"
trace_rt_sdram() {
    out=$1
    mkdir -p "$out"
    rc=0
    (cd "$out" && SIM_END="$3" CACHESIM_TRACE=cache PERF_CTR_TRACE=ctrs.csv \
        RETIRE_TRACE=pcs.wb "$2" "$img" "$ref" >run.log 2>&1) || rc=$?
    echo "$rc" > "$out/rc"
    grep -E 'reach SIM_END|PERF\[final\]: cycles=|RTDC total_|ABORT' "$out/run.log"
}
trace_rt_sdram "$work/current-short" "$fast" 12000000
trace_rt_sdram "$work/old-short" "$base" 12000000
cmp "$work/current-short/cache" "$work/old-short/cache"
for name in current old delayed
do
    source_dir="$work/models/npc"
    limit=2200000
    delay=0
    case "$name" in
        old) source_dir="$old" ;;
        delayed) limit=13000000; delay=1 ;;
    esac
    dst="$work/watch-$name"
    NPC_HOME="$source_dir" CCACHE_DIR="$work/ccache" make -C "$source_dir" \
        BUILD_DIR="$dst" INC_PATH="$source_dir/csrc/include" \
        WITH_SDL=0 WITH_TRACE=0 DIFF=1 PERF="$delay" PERF_R45="$delay" \
        VERILATOR="verilator -j 3 $x/sdram_watch.sv" "$dst/ysyxSoCFull"
    trace_rt_sdram "$dst" "$dst/ysyxSoCFull" "$limit"
    grep '^RT' "$dst/run.log" > "$dst/watch.log"
    grep -E '^RTDC.*(AW=11:a0004160|done=1| B=11$|total_aw=)' "$dst/watch.log"
done
cmp "$work/watch-current/watch.log" "$work/watch-old/watch.log"
```

## 样本身份和本地证据

| 输入 | SHA-256 |
|---|---|
| 原样 PSRAM BIN，247,036 字节 | `cffb9fa1d07314f9a2c26d14133e8aa866d12db913b9e20e76a1e926cc63988e` |
| 原样 SDRAM BIN，247,060 字节 | `f1444c11eaec3fdda0259bea7b93b7ef3f6dbf6a7d84a6d5b8738c78d8bec5c6` |
| `65edf6c` 重建直通模型 | `51f1027a82837ddadbd2aba7c1a6f1fa5b5a905d781a685ef5da76c81c3f0bf9` |
| 调度镜像 | `ec4e61a040caf55f94162b5d80f429bc05b355f5746eb3be1ea4129e61437f23` |
| NEMU 定时镜像 | `ec6ab49913761cb8d9cc110d825888497706b79c992047f94400110d2e1c0fcc` |
| NEMU 应用镜像 | `114b5f34b6a261581a324a06ce2026b90060c06ce4a62f5bf3649fee65737f1f` |

SDRAM 重测的原始串口在 memtrace 的一个 CR 与 LF 之间被探针插入输出。最初以文本方式读取日志多出一个空行，运行时回执中的摘要对应 `sdram-retry.original.serial`。复测脚本已改用原始字节解码后剔除 CR 和探针，`sdram-retry.serial` 为 3,324 字节，SHA-256 为 `50ca24404ec36ec14b435c6896cf31b1282f4dd4905b0fd6a0e05f6be3b220ec`。两种读法取到的命令及应用结果一致。

构建时刻、工作路径等会改变新 BIN 哈希。本机 `evidence/objects.json` 保存所测输入，`*-build.log` 有 ELF 装载段及链接器的既有 RWX 提示。`*-new` 指当前 R45 首轮，`*-old` 指历史二进制，`*-base`、`*-final` 分别指旧源码和当前源码直通。`probe.*` 为短窗，`*-bind.key.log` 为关键拍，完整记录另存 gzip。`checks.log` 记录 11 次日志变异和两个旧二进制假绿均被拦截。`host-check.log` 用已有日志回放核验同一读块带逾 140 KiB 探针、插入探针拆开 UART 文本、停滞和异常中止的判读。这些原始日志随本地忽略资产保存，跨机可按上面命令重建。
