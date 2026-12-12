# RT-Thread 启动时的 D-cache 回写对照

2026-12-12 · [系统补测](../README.md) · [原版 RT 实验](../rt/README.md) · [构建方案](../models/README.md) · [原始数据](evidence/)

**直通配置停止前进，延迟比 4.5 的配置也重复写回。** 只看后者的 shell 会漏掉问题。该现象在修复前的源码和当前工作树都存在。为了区分软件镜像、外设时序和缓存发起条件，在两组独立的临时副本中进行对照。原工作区不应用实验变量。

## 同一镜像与同一笔访存

所有 SDRAM 对照使用实际相同的 RT 镜像 `f1444c11` 和 REF `e43d0863`。引导程序交替读取 Flash、写入 SDRAM。观察读地址 `0x30004960` 时被替换的脏行 `0xa0004160`。按 D-cache 主侧握手计数，避免把下游总线拆宽算作多次回写。由 [bind 观测器](../rt/sdram_watch.sv)在时钟沿采样。完整日志和输入 SHA-256 在各自目录中。

[核源文件](../../../../../vsrc/ysyx_22040750.v)中 `rd_x_done = rd_x_active && I_mem_rvalid && I_mem_rlast`，现有实例读就绪恒为 1。主状态机以 rd_x_done 决定是否进入 RD_WB，写地址与写数据子状态机的 wr_issue 却直接检查 I_mem_rlast。RVALID 低时也能启动写过程。对照仅将 wr_issue 第一个子条件中的 I_mem_rlast 换成既有 rd_x_done，核文件 SHA-256 前缀从 `176c6639` 变成 `49bdad6b`。其余逻辑、监视器、镜像及窗口固定。

| 直通或延迟配置 | 窗口周期 | 无有效读数据的脏行发起次数 | 全窗口 AW / B | 目标行 AW | 目标读 R 末拍 → 最后一次 B | 窗口有效 WB |
|---|---:|---:|---:|---:|---:|---:|
| [直通，原逻辑](evidence/watch-current/) | 1,099,980 | 3,575 | 3,587 / 3,587 | 7 | 764,692 → 764,692 | 11,551 |
| [直通，对照](evidence/watch-gated/) | 1,099,980 | 0 | 723 / 723 | 1 | 768,288 → 768,311 | 16,591 |
| [R45，原逻辑](evidence/watch-current-r45/) | 6,499,980 | 5,187 | 5,199 / 5,199 | 9 | 5,283,048 → 5,283,087 | 14,249 |
| [R45，对照](evidence/watch-gated-r45/) | 6,499,980 | 0 | 602 / 602 | 1 | 5,308,092 → 5,308,174 | 14,171 |

- 直通原逻辑在 R 最后一拍到来之前已经接受了七次 AW。第七个 B 在进入 RD_WB 的同一沿被消费。进入 RD_WB 后写子状态机均空闲且 b_pend 为零，等不到新的 B。原版停在 11,551 次 WB。对照在读完成之后的第 6 拍才发出一次 AW，之后收到 B 并继续运行。
- R45 原逻辑也提前发出九次 AW。最后一个 B 比 R 末拍晚 39 拍，RD_WB 仍能收到它。因而启动和总线时延等式检查即使成功，也不能证明写回次数正确。对照在目标读完成后发起一次 AW。
- 第一项计数条件为 AW 子机空闲、脏行替换、wr_issue 且 RLAST 为高、RVALID 为低。全窗口计数与目标行次数的范围不同。窗口结束时新旧不一定执行到同一条指令，不从 WB 差异估算性能收益。这个测试没有证明与该读相邻的其它传输一定没有问题。
- 例外仍需独立审查。当前 `sram_rflag` 和 `mmio_process` 也使用未限定的 RLAST。本实验没有改动这两个位置，不能推广为全缓存验证或直接作为合入依据。

## 无 bind 的完整命令验证

独立从修复前 65edf6c 重建[带延迟的基线模型](evidence/baseline/)，SHA-256 前缀为 f7f10133。PSRAM 和 SDRAM 均使用当前 R45 所跑的原镜像与 REF。两条均完成 11 条预置命令。归一化串口分别与当前 R45 的 3,314 字节和 3,324 字节完全相同。更早的 a9a2f8b7 备份出现 mstatus 对拍失败，不能用该备份替代本次修复前源码。

[直通副本](evidence/gated/)及[R45 副本](evidence/gated-r45/)保持上述唯一条件差异，使用模型 49818453 和 4db6c18b。两者都从进入 msh 执行到第 11 条 am_hello、打印空参数并返回提示符。正规化串口与[当前 R45 同镜像原始命令](../rt/evidence/sdram-retry.serial)逐字节相同，均为 3,324 字节，SHA-256 前缀 50ca24404ec3。仍有缺少 RTC、目录和注册测试的问题。

串口与内存探针共用日志。早期直通控制器在终端事件之后遇到连续超过两兆字节的探针输出，短尾缓冲漏掉退出条件。[首次模拟日志](evidence/gated/initial.log.gz)中命令已完整执行，宿主到达上限返回 3，[初始控制器](evidence/gated/initial-driver.log)按非预期结束拒收。重放时保留全部新块及上一块的末 64 KiB，在匹配完整串口后结束。重跑使用同一模型、镜像和 REF。R45 若遇 CR 与 LF 之间插入探针，初版通用换行会多出一空行。对应的初始串口以 initial.serial 结尾，运行时回执保留初始摘要。最终用原始字节先去 CR 再清理探针，保存为 sdram.serial。

## 复测

五个负对照均在日志副本上验证。伪造无效读期间的写启动，分别删除 AW、读末拍或 B 握手，以及插入 DIFF ABORT，检查器都拒绝。

从根目录执行。离线检查在不加 `--reproduce` 时会对原逻辑的两项失败返回 1。完整重跑依赖项目当前 REF 和 [RT 构建依赖](../rt/README.md)，会另建临时工作树。每种配置写入不同目录，代码副本之外的文件保持原状。

```bash
set -eu
r=npc/verif/records/process/system_regression_20261212
python3 -B "$r/compare/check_trace.py" --reproduce
w=$(mktemp -d)
python3 -B "$r/models/build_models.py" "$w" --compare-old
for kind in psram sdram; do
  python3 -B "$r/rt/rt_regress.py" "$kind" --output "$w/$kind" --build-only
done
image=rt/bsp/abstract-machine/build/rtthread-riscv64-npc.bin
for mode in watch-current watch-gated watch-current-r45 watch-gated-r45; do
  python3 -B "$r/compare/compare_rt.py" "$w" "$mode" --sdram "$w/sdram/$image"
done
python3 -B "$r/compare/check_trace.py" "$w" --reproduce
for mode in baseline gated gated-r45; do
  python3 -B "$r/compare/compare_rt.py" "$w" "$mode" --sdram "$w/sdram/$image" --psram "$w/psram/$image"
done
```

[实验脚本](compare_rt.py)的 baseline 从 65edf6c 的源码副本重建 R45。gated、gated-r45 分别使用直通和带延迟的临时对照。以上三个长跑模式不开 bind。复测请确认新编镜像的链接布局与执行顺序，若编译时间或工具版本改变，重新核对访问地址和时点。[检查器](check_trace.py)只在严格回放时要求此次的目标地址、重复次数和时序关系。
