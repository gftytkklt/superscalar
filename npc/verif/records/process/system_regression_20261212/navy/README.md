# nanos-lite / Navy 系统补测

2026-12-12，按[本轮计划](../plan/README.md)补跑[原四进程回归](../../code_correctness_review/hello-scheduling-20261019/README.md)。NEMU 完成真实用户态路径，NPC 完成双内核线程和 DiffTest 终态验证。**当前 NPC 仍不能启动这套完整用户态镜像**。所有构建、按键和虚拟盘写入都在副本内完成。未修改产品代码、工作区原盘和现有默认构建。ONScripter 另见[专项结果](../ons/README.md)。

## NEMU 上的真实应用

使用现有 RV64 NEMU、现有 Navy 盘（149,026,304 字节，291,067 个 512 字节块）。本节重编项只重建 AM 和 nanos-lite，应用来自原盘，未验证所有 Navy 应用重新编译后的行为。

| 路径 | 本轮观察 | 判定 |
|---|---|---|
| 现成内核、无探针重编内核 | 分别执行 `si 300000000` 后 `q`。依次加载 PAL、NTerm、nslider、hello，入口为 `0x40047a7c`、`0x40011994`、`0x4000b66c`、`0x40005574`。后台连续输出 42、43 条，均正常返回 0。用本目录脚本复跑现成内核另观测到 44 条 | 通过有界启动与持续运行检查 |
| 调度诊断副本 | 在 `schedule()` 返回前记录选中的 PCB。以 100 次为一组，25 组全部符合，累计前台 2,475 次、hello 25 次。每次第 100 个槽均由其他 PCB 切到 hello | 通过，比例按选择次数计。未测墙钟时间份额 |
| 三个前台 | 历史夹具、新脚本各跑一次。PAL 首屏后 F2 显示终端，输入 `qzx` 得到未找到命令和新提示。F3 切到幻灯片，Down 和 Up 令第 0 页切到第 1 页再逐字节返回。F1 后中心恢复 PAL，回车后有新帧。两轮后台 hello 从 15 增长到 62、80 | 通过交互冒烟。PAL 边缘保留先前幻灯片内容，只确认中心画面恢复和帧推进，未验证完整重绘或游戏流程 |
| 终端派发 | `echo rrtest` 回显，`cpp-test` 构造、main、析构齐全，`execvp-test` 和 `busybox-test` 分别经 PATH 和直接执行 cat，各核匹配 1,000 行。再执行 `file-test` 与 `audiotest`，六项均重新进入 NTerm 并匹配提示帧。最后 `event-test` 收到 `kd G`、`ku G` | 两轮均通过 |
| 文件实写对照 | 原盘的 `/share/files/num` 已有预期结果。在另一份独立副本偏移 4,327,772 处将该文件恢复成 1 到 1,000，`file-test` 输出 `PASS!!!`，再读整盘 SHA-256 从 `75fc1f5f995d` 变回原盘 `d6d7dafdc98b` | 通过读写和回读检查 |
| 计时与图像 | `timer-test` 启动时先补齐已过期的阈值，本轮随后报 19500、20000、20500、21000 ms。`bmp-test` 在现成和重编内核均到达 `Test ends! Spinning...`，SDL 帧中心与 projectn.bmp 的 16,384 个 BGR 像素逐一相同 | 通过有限观测。仅核对目标区域，未要求整屏一致 |
| 音频 | `audiotest` 开启缓冲区、10 次状态采样并完成。dummy 下可用容量一度降至 0。另用 SDL disk 后端两次，最后 4,096 个交织 S16 值中各有 4,075 / 4,076 个非零值，范围 −2954 到 2953，正向过零 21 / 20 次 | 有限通过。前段还包括 PAL，检查只取测试结束时的尾段。未测持续播放、无欠载或实体听音 |
| `exec-test` | 用裸命令首次进入后输出 `argv[1] = 1` 及 `exec-test: execl failed`，返回终端。改由终端直接输入 `/bin/exec-test` 后参数依次递增 1 到 5 | 相对路径失败，绝对路径连续重入通过。[测试程序](../../../../../../navy-apps/tests/exec-test/main.c)递归使用 `execl(argv[0], ...)`，不会像首次命令那样按 PATH 搜索 |

[观测器](observe_sdl.c)沿用原回归实现。按键经 SDL 队列和真实客体设备链路送入，画面取自 SDL 纹理。交互测例到达观测点后在宿主结束，不能由进程码推断客体主动退出。最初逐帧比较 NTerm 时误判闪烁光标。对比发现两帧只在一个 7×13 字符格内不同，重跑只接受这两个已观测的提示帧哈希。保留文本结果和帧摘要，没有归档游戏、磁盘、帧或 PCM 数据。

## NPC 上的能力边界与新旧对照

完整默认 `FG_PROCESS + HAS_VME` 的 XIP 构建失败，SRAM、Flash 分别溢出 149,199,012 和 132,280,344 字节，且缺少 `__am_lookup_page`、`__am_user_area`。改用 PSRAM 启动和 512 字节空内嵌盘后容量报错消失，两个未定义符号仍在。两次独立构建均复现，Make 返回 2。[npc.mk](../../../../../../abstract-machine/scripts/platform/npc.mk) 选用 dummy VME，符合[原 CCR-F0031、F0071 边界](../../code_correctness_review/FINAL_FINDINGS.md)。这两项阻塞了完整用户态，下列测试只覆盖内核。

在 AM 与 nanos 副本选 `TEST_KLOAD`、关 VME、保留 CTE，以 PSRAM 启动，使用 512 字节空盘。所有模型均开 DIFF，使用相同 REF。原始循环无退出逻辑。在 fast 模型上不加探针，50,000,000 周期内记录 14 条完整线程消息，两个参数各从第 1 次连续执行到第 7 次。之后 `SIM_END=100000000` 返回 3，记作有限观测。

诊断副本在 `hello_fun` 检查两个参数 `0xdeadbeef`、`0xabcdef01` 交替以及各自计数，完成 8 条后 `halt(0)`。32 KiB 采用原栈和 UART 除数 54。另测 4 KiB 栈和除数 1，仅该副本 AM 传入 `WITH_SDL=1`，RTL 全程不接 NVBoard。下表同一栈配置内各模型共用同一份镜像，均运行至终点并返回 0。

| 模型 | 栈 | EBREAK 周期 | WB 事件 | 主机 PC 相对 REF |
|---|---:|---:|---:|---:|
| 修复前 R45 | 32 KiB | 70,826,854 | 8,006,074 | −4 |
| 当前 R45 | 32 KiB | 70,826,855 | 8,006,074 | 0 |
| 当前 fast | 32 KiB | 41,506,026 | 11,293,399 | 0 |
| 修复前 R45 | 4 KiB | 13,833,678 | 372,242 | −4 |
| 当前 R45 | 4 KiB | 13,833,679 | 372,242 | 0 |

两组旧版主机虽报 GOOD，却都打印 `0x80001ad4`，REF 为 `0x80001ad8`，端口值也不一致。当前三个终态的主机和 REF 均报 `0x80001ad8`，端口为 0，pipeline、cat_sum、fetch 三项 PERF-CHECK 均通过。两次当前 R45 的 APB 延迟等式违例均为 0。fast 关闭 PERF 延迟，不对该等式作判定。旧新版统计边界不同，周期差不能直接解读为性能变化。32 KiB 对照首轮两个宿主均在 420 秒被截断，返回 124。将时限放宽至 2,200 秒后两边均完整结束，表中只计重跑结果。

## 复跑

从工作区根目录执行。要求原应用盘、文件表、NEMU 和 [NPC 模型及 REF](../models/README.md) 在位。旧模型对照还需上轮留存的本地备份。构建位置和时间会影响镜像、UART 输出及周期，比较时共用同一个构建目录的镜像。应用画面哈希与入口检查针对本次固定盘。

```bash
set -eu
s=npc/verif/records/process/system_regression_20261212/navy
w=$(mktemp -d)
python3 -B "$s/fixture.py" "$w" full vme rebuilt diag kload kcheck short
for mode in prod rebuilt diag; do
    python3 -B "$s/check.py" "$w" "$mode"
done
python3 -B "$s/guest_apps.py" "$w/apps"
for mode in switch exec-relative exec-test timer-test bmp-test file-mutation audio-disk; do
    python3 -B "$s/guest_apps.py" "$w/$mode" "$mode"
done
NANOS_IMAGE="$w/rebuilt/image.bin" python3 -B "$s/guest_apps.py" "$w/rebuilt-bmp" bmp-test
python3 -B "$s/../models/build_models.py" "$w" --fast-only
for mode in kload kcheck; do
    python3 -B "$s/check.py" "$w" "$mode" --fast "$w/models/fast/ysyxSoCFull"
done
for mode in short kcheck; do
    python3 -B "$s/check.py" "$w" "$mode"
    python3 -B "$s/check.py" "$w" "$mode" --old
done
```

[构建脚本](fixture.py)对 `full`、`vme` 检查已知链接失败，对其他模式要求产出镜像。[运行判据](check.py)区分不退出的内核、受控终态和旧模型偏差。[交互脚本](guest_apps.py)为每组建立新盘。临时目录需容纳多份约 149 MB 的文件。

本地忽略证据见 `local/results.json` 和 `local/SHA256SUMS`，在本目录执行 `(cd local && sha256sum -c SHA256SUMS)` 核对。前台与应用详见 `prod-ui/ui`、`fg-switch`、`apps-final`、各单项命令日志。内核看 `kload/native.log`、`fast.log`、`long/`、`short/`。首次不完整结果在 `first-attempt/`。关键 SHA-256 前缀如下。

| 输入 | SHA-256 前缀 |
|---|---|
| NEMU、Navy 原盘、原内核 | `c64535dce805`、`d6d7dafdc98b`、`f59151e911c0` |
| 重编内核、调度诊断 | `370e84bf80e9`、`9b964c9ffb37` |
| 原始双线程、32 KiB 诊断、4 KiB 诊断 | `583cfe594c31`、`dca28c286695`、`3e6802b8b368` |
| 新 R45、旧 R45、fast、REF | `187dbad5a8e5`、`a9a2f8b7b76f`、`9a8b58d94d4a`、`e43d0863c439` |

收尾核对了 70 项本地文本证据的摘要。另在内存中分别扰动当前 R45 终点 PC、线程参数、PERF-CHECK 结果、DiffTest 端口和调度总数中的前台计数，五项均被检查器拒绝。已移除本批临时盘、资源对象、截图和 PCM 共 84 个文件，原盘摘要复核未变。
