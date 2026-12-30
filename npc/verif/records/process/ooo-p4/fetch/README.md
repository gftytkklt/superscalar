# OOO-P4 · 单宽取指桥仿真

2026-12-29 · [单元计划](../../../../docs/ooo/README.md#ooo-p4) · [原始基线](../README.md#ipc) · [取指桥](../../../../../ooo/rtl/ooo_cache_core.sv) · [定向测试](../../../../../ooo/sim/fetch_tb.sv)

基于 `ooo@f427d4b` 加单宽取指工作树。用户要求当天不做综合，随后授权在十分钟内运行仿真。仅验证本单元，未进入下一单元。新桥在 Bare、同一 4 KiB 页且当前指令被消费时，可以在返回拍提交下一个 PC。若缓存不接收，下拍重新请求。Sv39 保留逐条翻译。

## 计量结果

两份程序、两档 AXI 延迟均得到下表结果。按[基线方法](../evidence/README.md#窗口复算)，在相同的 64 圈热循环内统计 4,224 次退休，包含计数和回跳。两种桥都用相同镜像通过原核、新核、独立 NEMU REF 逐条对照。去掉周期后，全部 IPC 轨迹与既有基线逐事件相符。

| 配置 | 延迟 0 的窗口 | 延迟 3 的窗口 | 拍数 | 无退休拍 | IPC |
|---|---|---|---:|---:|---:|
| 新核串行桥 | [517, 9093) | [997, 9573) | 8,576 | 4,352 | 0.492537 |
| 新核连续取指桥 | [390, 4870) | [870, 5350) | 4,480 | 256 | 0.942857 |
| 原五级核 | [388, 4676) | [868, 5156) | 4,288 | 64 | 0.985075 |

连续取指减少 47.76% 的热循环周期。4,096 次算术指令到下一条的间隔从 2 拍缩到 1 拍。64 次计数减一到分支的间隔仍各 2 拍，64 次回跳到首条的间隔仍各 4 拍。未见双退休，P4 的 IPC > 1 目标尚未验收。

## 同版平台对照

两种桥分别构建，两个平台延迟档的功能检查全部通过。表中取各自平台日志终止时的 `cycle=`，变化相对串行桥计算，正值表示耗时增加。

| 用例 | AXI 附加延迟（拍） | 串行桥（拍） | 连续取指桥（拍） | 周期变化 |
|---|---:|---:|---:|---:|
| 边界与异常 | 0 | 4,176 | 4,320 | +3.45% |
| 边界与异常 | 3 | 8,835 | 10,070 | +13.98% |
| 地址翻译 | 0 | 1,221 | 1,161 | −4.91% |
| 地址翻译 | 3 | 2,133 | 2,121 | −0.56% |
| OpenSBI | 0 | 48,333,703 | 45,370,644 | −6.13% |
| OpenSBI | 3 | 86,965,392 | 90,575,307 | +4.15% |

边界用例均退休 824 条、处理 43 次异常并到达 EBREAK。按总线日志中的 Flash 读地址握手计数，延迟 0 时从 704 增至 896，延迟 3 时从 712 增至 896。每个 32 B 行需 8 次读，分别多取 24 行和 23 行。新增行中没有退休或陷入的 PC，也没有显式数据读。

以 `bounds-3.trace` 第 339–340 行和 `bounds-3.bus` 为例，`0x300004d8` 的 JAL 跳到 `0x30000500`。连续取指桥在第 3,820 拍退休跳转，第 3,824 拍开始读顺序路径上的 `0x300004e0` 行，第 3,896 拍才开始读目标行，第 3,963 拍目标指令陷入。串行桥跳过该顺序行，从第 3,879 拍到第 3,953 拍。该间隔从 74 拍增至 143 拍，说明错路填充会延迟目标取指。尚未量化它对 OpenSBI 总耗时的贡献。

## 验证范围

- 从 16:59:49 到 17:05:23 共 5 分 34 秒，含构建和两版对照。全部命令退出码为 0，Verilator lint 通过。
- 两档取指桥均通过原 11 例、补充 8 例，合计 38 次。24 条 ADDI 的连续退休间隔分别为 2 拍和 1 拍。另查停供、反压、ROB 满、同址重定向及迟到响应、页末、FENCE.I 排空和两次独立翻译。
- 两版 `platform` 均通过 13 个镜像负控和 11 个轨迹及控制台负控。OpenSBI 通过 34 个 CSR 探测、进入 S 态、FENCE.I 后代码返回值从 11 变为 22、定时中断及 UART 收发检查。
- 连续取指配置的 `sv39` 通过 10 组三方对拍、42 次 A 程序、85 个预期异常、8 次特权、6 次翻译和 45 个负控。与 P3 对照的 201 份 trace 去掉周期后，只有两份 priv_faults 的两条 rdcycle 读值随执行时间改变。总线握手时序和读流量允许变化。
- `compare` 两种除法器、两档 ROB 合计 80 次程序检查，4 次错误退休均被拒绝。Linux 单测涵盖时基、UART、镜像检查和控制台回放。上次完整 Linux 启动交互从创建 inputs.json 到写入 result.json 约 1,429 秒，本次未启动。未运行综合、STA 或能耗评估。

## 复现

以下命令从 `npc/ooo` 执行，按序使用不同构建目录。实际运行用同一截止时间约束所有仿真。日志和指纹保留在本机 `build/p4/check-4ZCN2Fpo`。再次运行请使用新目录。

该目录的 `timing.log` 记录执行时刻，`source.sha256` 记录 19 个输入文件的指纹。串行桥和连续取指桥的平台轨迹分别在 `serial/platform/run-0cz30ucr` 和 `pipeline/platform/run-ksnekycx`。IPC 报告分别在 `serial/ipc/run-lwe85zy3/summary.json` 和 `pipeline/ipc/run-c76tw2gb/summary.json`。

```bash
mkdir -p build/p4
out=$(mktemp -d build/p4/check-XXXXXXXX)
make BUILD="$out/pipeline" JOBS=6 fetch-unit
make BUILD="$out/pipeline" lint
verilator --lint-only --assert --top-module ooo_cache_core -GPLATFORM=1 -DOOO_EXTERNAL_TIME rtl/*.sv "$out/pipeline/legacy_mdu.v"
verilator --lint-only --assert --top-module ooo_cache_core -DOOO_SERIAL_FETCH rtl/*.sv "$out/pipeline/legacy_mdu.v"
for cfg in serial pipeline; do
  make FETCH="$cfg" BUILD="$out/$cfg" JOBS=8 ipc
done
for target in sv39 compare linux-unit platform; do
  make BUILD="$out/pipeline" JOBS=8 "$target"
done
make FETCH=serial BUILD="$out/serial" JOBS=8 platform
```

## 12 月 30 日复核

上表和复现命令对应 12 月 29 日保留的取指工作树。恢复后先用 `build/p4/check-4ZCN2Fpo/source.sha256` 核实旧版，再单独测量两桥的面积和时序。两者均无组合环，连续桥顶层面积多 0.53%。加入双宽与预测后的 RTL 已变化，不能用最终版本重跑来替代这里的旧数值。后续见[同一错路填充的复核](../wide/README.md#错路填充复核)和[综合结果](../wide/README.md#ppa)。
