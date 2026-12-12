# ONScripter 系统回归

2026-12-12。执行[补测计划](../plan/README.md)，覆盖[Navy-native 显示](../../ONSCRIPTER_NAVY_NATIVE_DEBUG.md)及[RV64 NEMU 直启、nterm exec](../../ONSCRIPTER_RISCV_NEMU_PORT.md)。**现场旧应用三路均能运行。按当前源码重编后，三路均停在标题页之前，miniSDL 拒绝了 ONS 的唤醒事件。** 仅在副本放宽事件上界即可恢复。原树未改动此行为，不能把诊断对照计为当前源码通过。

## 现场条件与程序

- 根目录为 `boot_linux@65edf6c` 加当前工作树。ONS 嵌套库 `5e72dbb`，保留已有 `src/system/ONScripter.cpp` 现场差异，文件 SHA-256 开头 `85ec9afdc340`。miniSDL 的 `event.c` 开头为 `67ad1573c6ca`。NEMU 解释器 `c64535dce805` 开启 800×600 VGA。
- 使用现有五个游戏文件及 149,026,304 字节原盘 `d6d7dafdc98b`。原应用与盘中 ELF、游戏资源逐文件比对，原盘逐字节重组校验。源码组重建 ONS、关联库和 nanos 内核，仅在私有盘替换 ONS ELF，更新文件表、偏移和 512 字节对齐，其他程序仍用原盘。未更换 NEMU 解释器。项目游戏文件、盘和默认内核均未覆盖。
- `native` 用 Navy-native 的 `native.so`、`-r <游戏副本>`、SDL2 offscreen 和软件渲染。NEMU 两条均使用完整虚拟磁盘、SDL dummy。音频只检查资源请求。所有按键均通过测试进程内的 SDL 队列投递，未接触桌面。
- `direct` 只在隔离的 nanos 源副本里，把 FG_PROCESS 初始前台从 `/bin/pal --skip` 改为 `/bin/onscripter -r /` 后编译。保留调度和加载代码。`nterm` 继续从 PAL 起动，经 F2 后逐键输入 `/bin/onscripter -r /` 和回车。旧应用组的 nterm 路径直接使用原内核 `f59151e911c0`。

## 运行和判据

在工作区根目录，以下各行均为独立实验。只运行第一行会漏掉当前源码的问题。每项在新的临时目录中构建或运行，保留 `result.json` 和每路的 `test.log`。第二、三行本轮应返回非零。

```bash
test=npc/verif/records/process/system_regression_20261212/ons/check_ons.py
python3 -B "$test"
python3 -B "$test" --rebuild --timeout 90
python3 -B "$test" --rebuild --event-probe trace --timeout 120
python3 -B "$test" --rebuild --event-probe allow --timeout 300
```

[驱动](check_ons.py)允许 `--cases native` 单跑主机路径。源代码构建使用 `make ISA=native VME=1 app` 和 `make ISA=riscv64 VME=1 app`，内核使用 `make ARCH=riscv64-nemu image`。编译期仍有路径格式化、窄化转换和未检查音频读写返回值等既有警告。游戏会探测六个可选光标 BMP，原应用能容忍缺失。

[主机观察器](observe.c)通过 SDL2 接口读取成功更新的窗口表面或 NEMU 纹理。对 800×600 共 480,000 像素取低 24 位 RGB，按行序逐个像素异或和乘 FNV 64 位常数。使用原两端稳定画面的 **479,385 个非黑像素、摘要 `7675592c19409ef8`** 作为当前资源集的标题页判据。只保留计数和摘要。标题资源的日志和帧异步出现，两者均须观察到。它们的先后次序不作为断言。

成功还要求出现应用版本、800×600、背景与标题资源、BGM 请求。看到标题后发送 Shift+Q，native 要求进程退出 0。NEMU 必须在收到按键后再次见到 nterm 的 ELF 入口 `0x40011994`，再观察到光标交替的两个画面摘要 `ec9865b3306a7ca9` 和 `67cf764b7f223f67`，才允许送 SDL_QUIT 结束主机。仅 NEMU 返回 0、模拟进展或出现游戏版本均不足以通过。

## 故障定位

1. 旧应用的标题和键盘退出均成功。当前源码重编时，NEMU 已加载 ONS、显示版本和分辨率，三个进程均未产生目标标题。90 秒截止仅说明未达到目标。另一次探索即使补送空格，native 仍只有 48 个非黑像素。
2. [miniSDL 头文件](../../../../../../navy-apps/libs/libminiSDL/include/sdl-event.h)将 `SDL_USEREVENT` 定为 2。[事件队列](../../../../../../navy-apps/libs/libminiSDL/src/event.c)自 `7eb176d` 起拒绝 `type > SDL_USEREVENT`。[ONS 事件处理](../../../../../../navy-apps/apps/onscripter/repo/src/system/ONScripter_event.cpp)第 30–36 行声明偏移 0–6 的私有事件。等待结束时在约 946、961 行推入 `ONS_BREAK_EVENT`，其值为 7，入队失败后代码仍返回，约 1087 行的消费分支等不到该事件。
3. `trace` 仅给拒绝分支加类型打印，三路都直接记录 `OBS rejected=7 base=2`。这补上了[早先静态线索](../../code_correctness_review/crp-f0107-f0108/README.md)的动态证据。该代码早于本轮 CPU 修复，检查 NEMU 和主机路径即可复现。
4. `allow` 在副本只把上界改为 `SDL_USEREVENT + 6`，保持非法键值防护，重复相同测试。恢复输出与退出说明该过滤条件足以触发本例故障。它也会放行原 [F0092](../../code_correctness_review/crp-f0092/README.md) 要求拒绝的类型 3。此为诊断试验，未将放宽上界作为正式修复。后续可为 ONS 私有事件设明确映射，复核原入队约束、事件掩码、定时与音频回调，保留非法键值和超位宽事件的反例。

## 结果与证据


下表的程序和日志列是各次 SHA-256 前 12 位。时间从观察器初始化起算，单位毫秒，受宿主负载影响。重编路径和时间会改变文件哈希。正例的首帧时间指首次匹配稳定标题摘要。负例无该时间。

| 组别 | 路径 | ONS ELF | 标题时间或失败事件 | 结果 | 日志 |
|---|---|---|---|---|---|
| 旧应用 | native | 988b0f4890ff | 4106 | 退出成功 | 78b11bcc7b68 |
| 旧应用 | direct | 29692cbb65d7 | 45010 | 返回 nterm | 293cb6bac831 |
| 旧应用 | nterm | 29692cbb65d7 | 49597 | 返回 nterm | 4f1d17bd1915 |
| 当前源码 | native | 5dcfbb579ae8 | 未到标题，非黑 48 | 失败 | 4ac6e45d4b34 |
| 当前源码 | direct | bb152bfcd035 | 未到标题，非黑 48 | 失败 | 8f506c7ad224 |
| 当前源码 | nterm | bb152bfcd035 | 未到标题，非黑 48 | 失败 | b6946f7fa643 |
| 拒绝点打印 | native | eda16e9d9dc6 | 拒绝 7 | 复现 | 71f4943e19c3 |
| 拒绝点打印 | direct | bf1d04e08f44 | 拒绝 7 | 复现 | fe21cd25af1d |
| 拒绝点打印 | nterm | bf1d04e08f44 | 拒绝 7 | 复现 | b77f4bd2bd1b |
| 仅副本放宽 | native | 6d21bf4560e6 | 4180 | 退出成功 | 633be8f3f933 |
| 仅副本放宽 | direct | 12f37d4864a1 | 59877 | 返回 nterm | 717ae92311b0 |
| 仅副本放宽 | nterm | 12f37d4864a1 | 63424 | 返回 nterm | a799b400b917 |

四条命令的退出状态依次为 0、1、1、0。现存 RV64 应用入口为 `0x40066238`，当前源码组入口为 `0x40067fd0`。原盘 F2 路径和源码直接启动的有效判据摘录如下，路径和跨帧调试行省略。

```text
[old / nterm]
ONSTEST frame 49597 n=346 rgb=479385 hash=7675592c19409ef8
Jump to entry = 0x40011994
ONSTEST frame 56278 n=351 rgb=479385 hash=ec9865b3306a7ca9
ONSTEST frame 56329 n=353 rgb=479385 hash=67cf764b7f223f67
[source / direct]
ONSTEST frame 7345 n=20 rgb=48 hash=399020a3f70885f5
[trace / direct]
OBS rejected=7 base=2
[allow / direct]
ONSTEST frame 59877 n=188 rgb=479385 hash=7675592c19409ef8
Jump to entry = 0x40011994
ONSTEST frame 66932 n=194 rgb=479385 hash=67cf764b7f223f67
```

本地同级 `logs/{old,source,trace,allow}/` 保留每组 `result.json`、`evidence.json` 与三份日志，默认忽略。原游戏、截图、可执行文件和磁盘文件不随报告分发。当前证据仅限标题、键盘退出和返回终端。未验证桌面合成器、音频听感、存档、完整剧情或 NPC 运行。时间阈值单独不足以定位故障，本次结论依赖事件拒绝的直接记录和恢复对照。
