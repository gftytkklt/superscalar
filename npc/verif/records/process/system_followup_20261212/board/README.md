# VGA 复位与板卡回归

2026-12-12，按[补改计划](../plan/README.md)复核[初次反例](../../system_regression_20261212/nvboard/README.md)。本组产品变更只有独立 ysyxSoC 仓库内的 [vga_top_apb.v](../../../../../../npc/ysyxSoC/perip/vga/vga_top_apb.v)。新旧模型使用相同的 RGB 坐标和输入，实际在 SDL 展示区取回的 307,200 个像素从全部错位恢复为逐点一致。未改 NVBoard 库、仿真宿主、APB 映射、AM 驱动、渐变程序或历史判据。

## 接口和归因

- [NVBoard 更新逻辑](../../../../../../nvboard/src/nvboard.cpp)只在 VGA_BLANK_N 为高时调用接收器。默认每个有效周期写入一个像素，[接收器](../../../../../../nvboard/src/vga.cpp)收满 640 × 480 才回绕，未用同步脉冲寻找帧首。因而复位时应保持输出消隐，首次有效采样应是左上角。
- [宿主](../../../../../../npc/csrc/soctest.cpp)在上升沿先调用 nvboard_update，再执行 eval。旧 RTL 复位行列均为零，原点被当成有效区。十个复位上升沿各送出一次原点，释放时宿主还会读到上次结算的原点。相对正常首像素多出十次采样，线性帧序列因此错位。只给有效信号补复位屏蔽会使释放时宿主仍看到消隐，而 RTL 已在释放沿从零推进到列 1，下次采样漏掉列 0。
- 第 72–76 行修改行列的复位分支，使用 H_TOTAL−1、V_TOTAL−1 表示最后一个消隐周期。水平和垂直计数器沿用原回绕逻辑，释放后的第一个上升沿到达 (0,0)。第 88 行可见条件同时要求 reset 为低，复位时 RGB 和 valid 全零。没有按复位次数设置补偿量。原 APB 字节使能、帧缓冲保持、活动区、行帧长度和同步输出电平均未改。
- 该问题在上一轮修复前已存在。根仓库 65edf6c 下的复位时机可追溯到 edf9b390，先采样后 eval 的顺序可追溯到 4bb531f5。独立 ysyxSoC 的 796b2c54 将原空模块补为扫描器，文件 SHA-256 前缀 068f9f2e 与本轮 before 和嵌套库 8bbca288 的同一文件一致。NVBoard 4b11ded 保留按有效像素递增的逻辑。新文件前缀 cd25c043。[补丁](vga.patch)已用 before 文件在副本验证可应用并得到当前文件。根仓库忽略嵌套库，补丁与原始捕获为本地资产。
- 这项修正保证上电复位期间没有多采像素，重新复位后 RTL 能再从原点输出。NVBoard 接收器在画面中途另行复位发送端时没有重置接收指针的接口。未据此宣称接收器能在任意半帧位置自行重新对齐。

## RTL 和像素实验

[独立时序测试](vga_timing.sv)通过 APB 写入 307,200 个各不相同的非零像素，只看外部 RGB、valid、hsync 和 vsync。Icarus 实测复位 1、3、10、29 拍，检查复位过程及撤销至第一上升沿之间的消隐，包含两帧连续扫描、行中复位及重新起帧，共 5 帧。每帧 800 × 525 拍、640 × 480 个有效像素，首像素 000001、末像素 04b000，非活动区 RGB 为零。沿用现有 hsync 在列 640–735 为高、vsync 在行 480–481 为高的相位。旧 RTL 在复位区报 valid=1。仅屏蔽 reset 的诊断副本出现提前有效，第一上升沿后的像素为 000002，复现漏首像素。

[板卡构建](build_nv.py)隔离使用 DIFF=1、PERF=0、WITH_TRACE=0、WITH_SDL=1。首批使用原 SDRAM 监控器 6181e68e。正常模型 664844aa，链接[原 SDL 观测器](../../system_regression_20261212/nvboard/observe.cpp)后为 7e8ec5c3。仅回退 VGA 的对照为 929036be，127 项输入文件中仅 VGA 源文件不同。共用 REF e43d0863。SDL dummy 和软件 renderer 提供离屏读回，观测器没有屏蔽任何 VGA 采样。

| 同一 [vga_fill](../../../../../../npc/test_prog/vga_fill.c) 镜像 958c38be | 半周期上限 | 逐点错误 | 帧 SHA-256 前缀 |
|---|---:|---:|---|
| 只回退 VGA | 13,000,000 | 307,200 | 5ff92b5b |
| 修后相同上限 | 13,000,000 | 0 | dd423792 |
| 修后原始长运行 | 56,000,000 | 0 | dd423792 |

原判据按行优先逐个比较 R=x 低八位、G=B=y 低八位。旧版只有将期望序列移动十格才匹配，记录为失败对照。新版两次的 ARGB 原始文件均与此前仅用于诊断的接收端对照逐字节相同。正常图案含 6 个纯黑像素，307,194 个非黑像素符合预期。

## 外设、系统和 AM

原始 [NVBoard 检查器](../../system_regression_20261212/nvboard/run_board.py)与 [BSP 检查器](../../system_regression_20261212/nvboard/boot_rt.py)继续使用。首批 14 条板卡结果包括 2 条正常退出、11 条到达预期事件及 1 条错位对照。h 要求双端 GOOD、相同 PC、三项性能守恒及退出 0。其余常驻用例在预定事件出现后运行至精确 SIM_END，返回 3。只要宿主超时、DIFF 出错、串口顺序不符或帧判据缺失就拒绝。

- RT-Thread 的两个 WITH_SDL=y 原始启动镜像分别为 60b92282 和 4c5a355a。SDRAM 在旧限额 40,000,000 半周期已经执行到第 11 条 am_hello 并回到提示符，末尾无额外命令。另以 160,000,000 半周期核两种启动。去掉 ANSI 与 CR 后，PSRAM 的 3,314 字节、SDRAM 的 3,324 字节分别与宿主串口完全一致。SDRAM 启动归因见[RT 记录](../rt/README.md)，此处验证板卡通路。
- 交互镜像 8f2e324d 预置 am_hello rtc 和 am_snake。观测到 mainargs、游戏画面变化、GAME OVER，收到退出提示后从 SDL 注入 Q 按下释放、鼠标选中终端、逐字输入 version 和回车。NVBoard 串口收到 RT-Thread 5.0.1 并回到 msh，记录到 11 种非黑采样。
- 板卡 AM 原始 h 和固定入口的短 h 均有 10 行问候。原版未链接观测器，EBREAK 时 37,033,045 周期，PC 为 0x8000118c。短版 88,001 周期，PC 为 0x80000140。原始 v 采集到 170 种非黑渲染样本，短版 55 种，均有正帧率输出。渲染样本数随宿主调度变化，只作画面活动证据。
- gpio_demo 观测到开关 0000 → 0001 → 8001、16 个 LED 单灯轮转回绕以及数码管八种轮转。AM 原始 k 和短 k 均观察到 PS/2 的 A 按下及释放，再收到 UART 的 Z。输入通过原 SDL 事件通路发送。
- 首批无板卡模型为直通 61b38026、延迟比 4.5 的 8ba8e068，均为原监控器版本。完整 h 使用同一镜像 77c4ac23，分别在 39,219,418 周期、141,566,590 周期退出 0，WB 分别是 4,327,193 和 4,098,041。两者 10 行问候、三项守恒、双端 PC 0x8000118c 均符合。原始 a 在 37,386,572 周期打印不支持音频后双端 GOOD，仅验证拒绝路径。
- 无板卡 AM 缩时 d 保留调度器，仅在隔离副本把 10⁷ 循环改为 1,000 次，沿用旧缩时镜像 cc6c7886。打印 20 ms 模拟相对时间、640 × 480、帧缓冲回退、无磁盘和 Test End。缩时 i 的单项镜像 0c02030f 打印 75 次 y。两项均至 SIM_END 退出 3，仅计事件覆盖。没有重跑原 10⁷ 等待或证明定时抢占。

### 最终监控器复验

首批运行期间 [SDRAM 监控器](../../../../perf/sdramprobe.sv)更新。重新隔离构建了当前源码，普通板卡版 dd6c1d27、观测版 bf6b52ba。两次构建清单对比只更换了 sdramprobe.sv，从 6181e68e 到 c4734058。使用相同的四份测试配置，双时限 fill 的 ARGB 文件与首次运行逐字节相等。原限 SDRAM 40,000,000 半周期和 PSRAM 160,000,000 半周期的两个启动镜像都输出完整 11 条命令，两个原始串口文件分别与首次运行逐字节相等。复测单列，不把前一批其余用例标为新监控器的运行结果。

原始运行日志和帧采样已留档。另在临时副本篡改单个像素并同步报错计数，或单独破坏键盘释放、开关状态、交互命令、视频心跳、DIFF 终态和 SDRAM 串口命令。7 种反例全部被语义检查拒绝。

## 复查和复跑

在工作区根目录运行。[离线复核](check_evidence.py)使用本地 [归档](evidence.zip)与上次系统回归的原始输入清单和帧参考。归档保留本轮原始输出、SDL 事件、镜像指纹、三个时序副本、两套构建清单、帧文件和五个 RT 或裸机镜像。归档 SHA-256 为 `fd06948fc547bdec9440fac6e08decbf96a3105bcb93cd9930e4c3cd59b241f0`。离线重判和五份镜像解压核对均已通过。

```bash
set -eu
f=npc/verif/records/process/system_followup_20261212
b=$f/board
p=npc/verif/records/process/system_regression_20261212
python3 -B "$b/check_evidence.py"
work=$(mktemp -d)
python3 -B "$b/check_timing.py" "$work/phase"
python3 -B "$b/build_nv.py" "$work" --prior-probe >"$work/models.log"
python3 -B "$b/build_nv.py" "$work" --prior-probe --baseline >"$work/baseline.log"
python3 -B "$p/am/build_am.py" "$work/images" nv nv-one headless scan yield
python3 -B "$b/check_evidence.py" --images "$work"
python3 -B "$b/replay.py" "$work" --jobs 4
python3 -B "$b/replay.py" "$work" --check
mkdir "$work/probe"
python3 -B "$b/build_nv.py" "$work/probe" >"$work/probe/models.log"
python3 -B "$b/check_evidence.py" --images "$work/probe"
python3 -B "$b/replay.py" "$work/probe" --cases short-fill board-fill original-sdram boot-psram
```

无板卡用例复用上面的 work、f、b、p。以下命令默认使用当前监控器复跑同一判据。复现首批版本时，models 指向首批直通与 R45 模型的父目录，略去构建命令。

```bash
models=$work/headless-models
python3 -B "$f/integration/models.py" "$models"
python3 -B "$p/am/check_npc.py" "$work/images" "$work/am" \
  --fast "$models/fast/ysyxSoCFull" scan-fast-d yield-fast-i quick-h quick-a >"$work/am.jsonl"
python3 -B "$b/check_am.py" "$work" --r45 "$models/r45/ysyxSoCFull" >"$work/r45.jsonl"
python3 -B "$b/check_am.py" "$work"
```
