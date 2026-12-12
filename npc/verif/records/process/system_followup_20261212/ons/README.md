# miniSDL 用户事件与 ONScripter 修复

2026-12-12，执行[系统补改计划](../plan/README.md)。**恢复从源码构建的 ONS 三条路径，同时保留非法事件、越界键值和队满保护。** 代码仅改 miniSDL 公开头及队列实现。ONS、其他应用、现有磁盘、游戏素材和预编库原样保留。

## 来源与契约

- [F0092](../../code_correctness_review/crp-f0092/README.md) 第 32 行将 miniSDL 枚举的最后一个名称当作合法事件上界。提交 `7eb176d` 的 [event.c](../../../../../../navy-apps/libs/libminiSDL/src/event.c) 原第 21 行拒绝 `type > SDL_USEREVENT`。此前 `9251511` 的队列无该限制，但会接受可能导致移位越界的类型。到本阶段基线 `65edf6c`，该文件与 `7eb176d` 字节相同，SHA-256 开头 `67ad1573c6ca`。本次回归由历史 F0092 引入，早于本轮 CPU 改动。
- [SDL 1.2 的 SDL_UserEvent 手册](https://www.libsdl.org/release/SDL-1.2.15/docs/html/sdluserevent.html)规定用户类型从 `SDL_USEREVENT` 到 `SDL_NUMEVENTS - 1`。本机 `/usr/include/SDL/SDL_events.h` 第 65–66 行的标准值为 24、32，共 8 个用户槽。miniSDL 的 ABI 使用紧凑编号，按键 0、1，用户起点 2。保留这三个值、原数据布局、32 位掩码、键状态以及本地 Push 成功返回 1、失败返回 0 的约定。
- [ONScripter_event.cpp](../../../../../../navy-apps/apps/onscripter/repo/src/system/ONScripter_event.cpp) 第 30–36 行使用偏移 0–6，其中 MUSIC 为 3、BREAK 为 7、BGMFADE 为 8。第 946–948 和 961–963 行设置 BREAK 后发给队列并返回，第 1087 行等待消费。第 55–82 行的定时与音乐回调也用独立类型，第 207 行用类型掩码移除事件。`user.code` 另存淡入淡出方向等负载。扫描 Navy 应用与库的调用者，只有 ONS 自行投递这些事件，nterm、PAL、bird 等使用键盘路径。
- [F0107/F0108 原记录](../../code_correctness_review/crp-f0107-f0108/README.md)第 661 行保留了静态疑点。[改前动态实验](../../system_regression_20261212/ons/README.md)中，旧 ELF 三路可到标题，现有源码重建三路均停在 48 个非黑像素，拒绝点打印 `OBS rejected=7 base=2`。仅副本尝试放宽至偏移 6 时三路恢复。

## 正式改动

1. [sdl-event.h](../../../../../../navy-apps/libs/libminiSDL/include/sdl-event.h) 第 23–25 行公开 `SDL_NUMEVENTS = SDL_USEREVENT + 8`。用户范围明确为 2–9，包含 ONS 当前未用的第八个槽。类型 3 是合法 MUSIC，原 F0092 的反例 3 应修正为首个非法类型 10。
2. [event.c](../../../../../../navy-apps/libs/libminiSDL/src/event.c) 第 15、21–27 行编译期检查类型范围适配掩码，运行时区分键盘与用户事件。仅键盘读取并校验键值 0–82，用户负载完整复制。其他类型 10–255 在写队列、更新游标或修改键状态之前拒绝。Push、批量 Add 与 NDL 输入共用此检查。公开 `SDL_EVENTMASK` 保持原常量表达式语义，外部直接传参仍须使用合法类型。

## 可复测命令

从仓库根目录执行。需要本机已有 Navy 源码、交叉工具链、旧完整盘及五个本地游戏文件，离屏运行。命令会在临时目录重建，日志根目录在输出首行。复测当前源码无需任何旧诊断探针。

```bash
r=npc/verif/records/process
python3 -Bu "$r/system_followup_20261212/ons/check_events.py" --guest
python3 -B "$r/system_regression_20261212/ons/check_ons.py" --rebuild --timeout 360
```

[事件驱动](check_events.py)可省略 `--guest` 仅测主机。它提取历史版本的 event.c，用相同调用者和未改号的事件常量比较 Push 后 Poll 的结果。下表中 1 表示事件被接受、原类型被取回，0 表示被拒绝且队列为空。历史探针不对非法类型做移位。

| 版本 | 2 | 3 | 7 | 8 | 9 | 10 | 31 | 32 | 255 |
|---|---|---|---|---|---|---|---|---|---|
| 9251511 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 7eb176d | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 65edf6c | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 修复后 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

[边界用例](check_events.c)穷举 Push 与 Peep Add 各 256 种类型、按下和释放各 256 个键值。检查合法负载、拒绝后的存量事件与键状态、混合 Add、Peek/Get 选择、256 槽队满和跨环移除。主机 ASan 与 UBSan 均通过。当前执行环境下 LeakSanitizer 报 ptrace 限制，复跑关闭泄漏检测。主机用可控时钟、键盘和 PCM 接口驱动真实 miniSDL 定时与音频回调，验证淡入淡出、音乐两类事件的顺序和参数。F0092 本地原用例仅在隔离副本将负例 3 换为 10，重跑 1,108 项及 NDL 输入均通过。若旧本地用例缺失则脚本明确标记跳过。

## ONS 三路复跑

使用[原离屏驱动](../../system_regression_20261212/ons/check_ons.py)的 `--rebuild`，无 `--event-probe`。三路均到达标题，800×600，非黑像素 479,385，低 24 位 RGB 摘要 `7675592c19409ef8`。均见版本、背景、标题资源与 BGM 文件请求。送 Shift+Q 后，native 退出 0，两路 NEMU 均见 nterm 重新加载、两帧光标摘要交替，再由观察器结束主机。毫秒为观察器首次匹配时间，随宿主负载变化。表中哈希取 SHA-256 前 12 位。

| 路径 | ONS ELF | 首次标题 / ms | 结果 | 日志 |
|---|---|---|---|---|
| Navy-native | bef25d72d611 | 4191 | 正常退出 | c792963dc959 |
| RV64 NEMU 前台直启 | 4b8558fbcde7 | 20332 | 返回 nterm | 4e1f0b2d6a12 |
| RV64 NEMU F2 + nterm exec | 4b8558fbcde7 | 23747 | 返回 nterm | 9b693b986ecf |

两条 RV64 路径在私有盘以新版 ONS 替换原应用、重编 nanos，原盘 `d6d7dafdc98b`、新盘 `5767bce61bf6`。两次运行前后新盘摘要一致。直启仅替换私有内核前台初始程序与参数。NEMU 解释器 `c64535dce805`，ONS 嵌套版本 `5e72dbb`，保留既有 ONScripter.cpp 工作树差异 `85ec9afdc340`。三路实验仅论证标题、键盘退出与返回终端，不覆盖真实音质、桌面合成、存档、完整剧情或 NPC。

## 配套应用联测与旧库核查

- 为单独验证使用新库的键盘应用，`--guest` 在另一份原盘末尾追加重编的 nterm 与 `/bin/events`，在副本调整文件表，重建原前台配置的 nanos。F2 后向模拟器输入 `events` 和回车，见测试 ELF 入口 `0x40008200`、上述同一套类型和键值边界通过、nterm 入口 `0x40011bac` 再出现并恢复终端帧。新 nterm ELF `8642e45cfa22`，用例 ELF `19a19de72898`，日志 `b03cdf8d546a`。
- 初版联测错误地用 Poll 断言内部队列为空。nterm 在 Return 按下时执行程序，Poll 仍能从真实 NDL 取到抬键。修正测试后先以 Peek 验空，再用 Poll 验证额外事件只能为 Return 抬键，随后检查 Poll 为空。实测 `PASS NDL Return release after nterm exec` 与 `PASS miniSDL 256 types, 2x256 symbols, Push/Add, masks, wrap`。此处没有再调整生产代码。
- 工作区现成的 `libminiSDL-{native,riscv64}.a` 是以绝对路径引用目标文件的薄归档。用 `ar t` 定位后，旧 native 的 `event.o`（`7e55a8c0ef9f`）直接链接九项历史探针得 `111111111`，新编 native 为 `111110000`。旧 RV64 的 `event.o`（`b1bab144cd7e`）由 `riscv64-linux-gnu-objdump -dr` 可见 `push_event+0x24` 在类型大于 2 时跳转拒绝。新 RV64 目标 `ed099294d749` 先区分键盘，再判断用户偏移是否超过 7。旧应用、旧静态库和源码可能各处于不同版本，单跑存量应用不能证明当前源通过。
- 上述 `--rebuild` 在隔离目录跳过所有 `build/`，按 `ISA=native`、`ISA=riscv64` 分别运行 ONS 的 `make VME=1 app`，重建依赖与 ELF，并重新生成试验盘索引和内核。若需更新自用镜像，须将新版应用重新打入盘并用一致的文件表重建 nanos，单独更新静态库不会改变已链接的 ELF。本轮没有覆盖默认镜像和旧库。

同级本地 `logs/` 仅留文本与摘要。三条路径的 `native.log`、`direct.log`、`nterm.log` 及 `result.json` 对应 ONS，`unit.log`、`guest.log` 对应事件和新 nterm，`fixture-first.log` 保留初次抬键断言，`provenance.log` 保存旧库与新库证据。未记录游戏画面或打包游戏数据。明细日志按现有规则本地忽略。
