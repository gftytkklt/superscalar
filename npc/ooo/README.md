# 单宽乱序 RV64 整数核

[架构与整体计划](../verif/docs/ooo/README.md) · [OOO-P1 实测与限制](../verif/records/process/ooo-p1/README.md) · [原核](../README.md)

`ooo_core` 是独立、可综合的单 hart 原型。它可以从 `0x30000000` 执行整数程序，越过未完成的乘除和等待操作数的指令，按程序顺序交付结果。双核、双发射、A、特权、Sv39 和 Linux 在后续目标中。本目录单独选源和构建，原 SoC 不会选入新核。

## 复现

在工作区根目录运行。只使用本机已有工具，输出放在 `npc/ooo/build/`。同一个工作区内的不同命令按顺序执行。

```bash
make -C npc/ooo lint
make -C npc/ooo DIV=legacy lint
make -C npc/ooo compare
make -C npc/ooo -j2 DIV=legacy ppa
make -C npc/ooo -j2 DIV=compact ppa
```

- `make -C npc/ooo` 默认选紧凑除法器，运行模块向量和两档整核回归。单独运行可选 `unit`、`test4`、`test8`。依赖 Python 3、Icarus、Verilator、C++17 与 `riscv64-linux-gnu-` 交叉工具链。
- `compare` 先跑复用原除法器的 `legacy`，再跑 `compact`。每种配置用独立顺序模型核对退休和访存，另要求篡改写回数据时检查器明确报错。固定 ROB 深度下再比较两份逐例摘要和周期。检查日志见 `build/{legacy,compact}/test{4,8}.log` 和 `inject{4,8}.log`。
- `ppa4`、`ppa8` 或 `ppa` 分别在独立目录运行 Yosys、ABC 和工作区的 `yosys-sta`。命令打印当次报告目录，查看 `summary.json`、`stat.txt`、`ooo_core.rpt`、`ooo_core.cap` 和 `ooo_core.pwr`。需要本地 iEDA、Nangate45 典型库和约束脚本。流程退出 0 表示生成并核对了报告，时序余量、功耗假设须另读。

## 数据通路

```text
顺序 PC → 派发与重命名 → 循环 ROB 中最老的就绪指令 → 整数 ALU / 多周期 MDU
                       ↑     │                         │
                       │     └→ 仅队首可访存或改向       │
                       └────────────────── 单完成口 ←───┘
                              队首退休 → 架构 GPR
                              队首异常 → 报告并停机
```

1. [顶层](rtl/ooo_core.sv)每拍最多派发、发射、完成、退休各一条。ROB 深度为 2 的幂，本阶段实测 4、8。每个槽保存 PC、指令、源标签、目的寄存器、值与异常。派发先取源映射，再覆盖目的映射。x0 不分配映射。满队列即使同拍退休也等到下一拍再收指令。
2. 源值来自已完成的生产者，或来自架构 GPR。生产者退休时撤销对其槽位的依赖，同拍派发也处理这个边界。较新的同名生产者可提前完成，但无法抢先退休并覆盖尚需读取的旧值。只有最新写者退休时才清映射。
3. [执行单元](rtl/ooo_execute.sv)处理 RV64I 整数运算、W 形式、分支、跳转、地址与异常检查。[乘除封装](rtl/ooo_mdu.sv)支持 RV64M 的 13 个编码。构建时从[原核](../vsrc/ysyx_22040750.v)提取 Booth 乘法、基 4 单元与迭代除法。旧除法器在返回时仍读取输入符号，封装为其保存符号。[紧凑版](rtl/ooo_div.sv)在启动时保存符号，以 65 位试减替代 128 位试减。两版均在请求接受后 64 拍给出除法结果。
4. 同时只允许一个乘除请求，返回拍优先占用完成口。控制流和访存仅在队首执行，访存还须等乘除空闲。分支按顺序预取，改向时保留本条链接写回，撤销所有年轻映射、结果和在途乘除。此处没有跨冲刷返回的外部事务。接入异步总线时须重新处理请求身份。

## 端口约定

同步高复位，所有握手和事件在上升沿采样。只在相应有效信号为 1 时解释载荷。

| 接口 | 有效条件与含义 |
|---|---|
| 取指 | `imem_addr` 给出当前 PC，`imem_valid && imem_ready` 接受对应的 32 位 `imem_data`。允许停供。改向后外部须按新地址供数。 |
| 数据 | `dmem_valid && dmem_ready` 同拍完成一笔。等待时保持请求。64 位字节地址，`1 << dmem_size` 为字节数，读写数据均在低位，小端。写只在 `dmem_write && !dmem_error` 的有效握手时生效。无拆分响应。 |
| 完成 | `complete_valid` 与 `complete_pc` 用于观察乱序，包含错路或故障指令。仅 Verilator 暴露 `kill_mdu` 检查冲刷覆盖。 |
| 退休 | `retire_valid` 交付 PC、指令、rd 和数据，rd 为 0 时忽略写值。每笔成功写存储先在不可撤销的队首握手，随后退休。 |
| 异常 | `trap_valid` 与退休互斥，给出故障 PC 和 cause 一拍，随后停机至复位。支持目标错位 0、非法 2、EBREAK 3、读错位/访问错 4/5、写错位/访问错 6/7、ECALL 11。未实现 CSR 陷入入口。 |

本阶段使用独立指令映像和稀疏数据 RAM。FENCE 由访存串行化满足，FENCE.I 触发非法指令。无缓存、地址翻译、设备、副核或中断。本地顺序模型仅覆盖测试所需语义，尚未接入 NEMU。
