# NVBoard 离屏交互和 VGA 对齐

2026-12-12 · [系统补测](../README.md) · [模型](../models/README.md) · [逐次结果、输入哈希](evidence/results.json) · [原始输出](evidence/)

本组实际链接 NVBoard，开启 DIFF、WITH_SDL，配置直通访问。使用 SDL dummy 视频和音频驱动、软件渲染。除原版 h 外，用[链接层观测](observe.cpp)向本进程 SDL 队列送事件，记录 NVBoard 终端解码字符、引脚和渲染结果。输入走原事件处理和外设，夹具没有直接写客户机寄存器或内存。未使用真实屏幕、键鼠或实体板卡。

## 结果和边界

| 程序 | 观测结果 | 判定边界 |
|---|---|---|
| AM h | 原版宿主 10 行问候，37,033,045 周期到 EBREAK，双端 PC `0x8000118c`。精简镜像的终端也收满 10 行 | 两项退出 0，三项计数检查正确 |
| AM k | PS/2 收到 A 按下和松开，键号 43。点击串口后，收到 UART 字符 Z，值 90 | 完整与精简镜像均有序收到。精简镜像在 65edf6c 旧源码对照也收到 |
| AM v | 原版和精简版均打印正帧率。屏幕反复出现变化的大面积非黑图像 | 应用存活与变化，不代表像素位置正确，帧率也不能当宿主速度 |
| gpio_demo | 两次点击，输入从 0000 到 0001 再到 8001。16 个 LED 依次单灯轮转并回绕，数码管 12345678 的八种轮转均匹配 | 观测引脚和开关事件 |
| vga_fill | **失败**。新旧版本均在整幅图像的线性序列中偏移 10 个像素。接收端跳过十次后完全一致 | 另见下方逐像素反例 |
| RT-Thread PSRAM | 5.0.1 进入 msh。执行 `am_hello rtc`、打印 `mainargs = 'rtc'.`，再执行 `am_snake`，看到 11 种非黑渲染采样和 GAME OVER | [串口记录](evidence/board-rt/term.txt)。前两条命令由测试镜像预置，原始命令组另见 [RT 回归](../rt/README.md) |
| 同一 RT 镜像，追加输入 | 出现退出提示后按下并松开 Q，点击终端，逐字输入 `version` 和回车，得到 RT-Thread 5.0.1 并回到 msh | [实际收发](evidence/board-shell/term.txt) · [SDL 顺序](evidence/board-shell/events.log)。该命令由宿主通过模拟串口发送 |

仅 h 正常退出。其余是常驻循环，检查 DIFF 启动、事件顺序或帧内容、无报错和指定半周期上限。新宿主达到 SIM_END 返回 3，旧宿主返回 0。任一返回码单独均不足以证明通过。精简镜像由 AM 同源入口专门化生成，保留完整镜像作为独立实测。

## 原样启用 WITH_SDL=y 的两种启动

另按运行指南保留原 BSP 内置命令，使用[启动脚本](boot_rt.py)。这组没有预置游戏命令，也没有注入键盘事件。直通、DIFF=1。

- [PSRAM 原始命令](boot/psram/current/term.txt)的镜像前缀为 60b92282。默认 11 条命令全部执行到最后的 hello 和提示符。消除 ANSI 和行尾差异后，NVBoard 解码串口与宿主打印逐字节一致，共 3,314 字节。达到 160,000,000 半周期后返回 3。
- [SDRAM 新旧记录](boot/sdram/)使用同一镜像 4c5a355a。当前版和 65edf6c 源码对照到 40,000,000 半周期仍无串口，连续三次采样均停在有效 WB 11,551、LSU 2,305。分别返回 3 和 0，均为启动失败。参见[同址握手分析](../compare/README.md)。

## VGA 的 10 像素错位

[RTL 管脚检查](../periph/README.md)在完整可见区核对 RGB、同步和消隐。另从 SDL_RenderPresent 前的左下 640 × 480 区域读回 ARGB8888，取低 24 位。稳定帧应为 `R=x&255, G=B=y&255`。新旧三次试验用相同裸机镜像，保存三个仅含合成渐变的 frame.raw。按行优先展开后，两个未经干预的接收器输出哈希相同，**307,200 个原坐标全部不匹配**，改以 `expected[(i-10) % 307200]` 比较则零差异。

[宿主](../../../../../../npc/csrc/soctest.cpp)在复位期间照常更新十次 NVBoard。[VGA 扫描器](../../../../../../npc/ysyxSoC/perip/vga/vga_top_apb.v)复位置零行列，原点处有效信号为高。[NVBoard 更新](../../../../../../nvboard/src/nvboard.cpp)按有效标志调用[接收器](../../../../../../nvboard/src/vga.cpp)，收满一帧才回绕。仅用[接收端对照](control.cpp)跳过起始十次 vga_update，原坐标 **307,200/307,200** 匹配。没有改动生产 RTL、宿主或板卡库，诊断对照不计原版通过。

## 复查与重跑

在工作区根目录执行。第一条检查器命令要求重现两处既知错位、两条直通 SDRAM 停滞并拒绝八个伪造样本。去掉 `--reproduce` 后按正常验收返回 1。运行完整回归时同样预期该错位导致非零退出。

```bash
r=npc/verif/records/process/system_regression_20261212
python3 -B "$r/nvboard/check_evidence.py" --reproduce
work=$(mktemp -d)
python3 -B "$r/models/build_models.py" "$work" --compare-old
python3 -B "$r/nvboard/boot_rt.py" "$work" psram
python3 -B "$r/nvboard/boot_rt.py" "$work" sdram --compare-old
python3 -B "$r/nvboard/run_board.py" "$work" --compare-old --jobs 3
python3 -B "$r/nvboard/run_board.py" "$work" --short --cases h k v gpio fill --compare-old --jobs 3
```

[复跑工具](run_board.py)为每个用例保留输入身份、输出和退出码。在已有构建上可用 `--cases shell k` 单跑交互，需使用空的 full-board 输出目录。路径、编译时间、链接的观测代码版本会影响哈希，复判以本次快照和实际事件为准。初次记录的 shell 使用追加交互功能后的观测版，脚本重建统一使用此版。
