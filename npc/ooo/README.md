# 单宽乱序 RV64 整数核

[架构与整体计划](../verif/docs/ooo/README.md) · [OOO-P1 实测与限制](../verif/records/process/ooo-p1/README.md) · [OOO-P2 裸核对拍](../verif/records/process/ooo-p2/README.md) · [OOO-P3 单核 A](../verif/records/process/ooo-p3/README.md) · [特权与陷入](../verif/records/process/ooo-p3/priv/README.md) · [Sv39](../verif/records/process/ooo-p3/sv39/README.md) · [单核平台与 OpenSBI](../verif/records/process/ooo-p3/platform/README.md) · [原核](../README.md)

`ooo_core` 是独立、可综合的单 hart 原型。它从 `0x30000000` 执行整数程序，可越过未完成的乘除和等待操作数的指令，按程序顺序交付结果。可在两段 RAM 中执行 RV64A 的 LR/SC 与 AMO，并在 M/S/U 间切换、处理异常和响应中断。支持 Bare 和 Sv39 地址翻译。[独立仿真平台](#platform)可执行 OpenSBI 和 S 态探针。已在同一平台上启动单 hart Linux 并通过[BusyBox 串口交互验证](#linux)。双核和双发射仍在后续目标中。本目录单独选源和构建，原 SoC 不会选入新核。

<a id="validation"></a>
## 旧测试在新核上怎么跑

旧五级核的 [tb_main.cpp](../verif/tb_main.cpp) 和 [SoC 仿真](../Makefile)沿用原顶层。新核有独立的退休、陷入和访存事件，使用本目录的 [Makefile](Makefile) 选择模型。旧测试源码、预期结果和参考机可以分别复用。各行独立说明验证范围。

| 在 npc/ooo 执行 | 程序与模型 | 如何判定 |
|---|---|---|
| `make compare` | [原汇编](../verif/tests)中的 shift_fwd、bug3_div、lduse_fwd，另有定向和随机流。两种除法器、两档 ROB。 | [本地顺序模型](sim/reference.h)逐条核对，检查写入签名和错误写回负控。legacy 指除法器选型。 |
| `make ipc` | [单宽热循环](#ipc)，新核、原五级核和隔离的 NEMU REF。 | 逐条核对退休和终止，核对 Flash 读回、测量窗口和退休间隔。 |
| `make system` | 上述三例、原 cache_data 和新增 cache_probe，同一镜像分别跑原核与新核。 | [运行器](system/run.py)按程序序对照两核与隔离构建的无设备 NEMU REF，另验签名、总线写回、异常和注错。 |
| `make sv39` | 包含 system、atomic、priv。复用 rv64ua 的 19 个测试体、NEMU 的三份汇编，另加本地探针。 | 对共同语义逐条对拍。中断时序、页表写回等用定向检查器核对。 |
| `make platform` | 新核、原缓存与 CLINT、仿真 AXI RAM 和 UART。OpenSBI 进入 S 态探针。 | 核对固件参数、定时器、串口单字节往返、FENCE.I、边界和权限。 |
| `make linux` | 在同一平台用 P8 Linux Image 代替探针。 | [串口交互](#linux)、客体输出、定时中断与用户态退休共同判定。 |

后二者直接运行 Verilator 生成的新核模型。旧 P8 的 native NEMU 是软件基线，无设备 REF 不提供这些平台事件。整段 Linux 没有逐指令对拍。上述命令也不包含旧 SoC 全量回归、原核所有微测或形式化验证。

## 复现

在工作区根目录运行。只使用本机已有工具，输出放在 `npc/ooo/build/`。同一个工作区内的不同命令按顺序执行。

```bash
make -C npc/ooo lint
make -C npc/ooo DIV=legacy lint
make -C npc/ooo compare
make -C npc/ooo system
make -C npc/ooo atomic
make -C npc/ooo priv
make -C npc/ooo sv39
make -C npc/ooo platform
make -C npc/ooo -j2 DIV=legacy ppa
make -C npc/ooo -j2 DIV=compact ppa
```

- `make -C npc/ooo` 默认选紧凑除法器，运行模块向量和两档整核回归。单独运行可选 `unit`、`test4`、`test8`。依赖 Python 3、Icarus、Verilator、C++17 与 `riscv64-linux-gnu-` 交叉工具链。
- `compare` 先跑复用原除法器的 `legacy`，再跑 `compact`。每种配置用独立顺序模型核对退休和访存，另要求篡改写回数据时检查器明确报错。固定 ROB 深度下再比较两份逐例摘要和周期。检查日志见 `build/{legacy,compact}/test{4,8}.log` 和 `inject{4,8}.log`。
- `atomic` 包含 `system` 的全部检查，增加单核 A 的端口测试、实际程序、异常和负控。需要本机 `am-kernels/tests/riscv-tests/isa` 的 rv64ua 源码和标量宏，见[单核 A](#atomic)。只跑端口测试用 `atomic-unit`。设 `BUILD=build/p3/check` 可隔离本轮输出。
- `priv` 包含 `atomic` 的全部检查，再运行[特权程序与中断检查](#priv)。使用本机 NEMU 的三份汇编测试，输出在 `$(BUILD)/priv/run-*`。仅运行平坦接口中断测试用 `priv-unit`。
- `sv39` 包含 `priv` 的全部检查，再运行[地址翻译检查](#sv39)。`sv39-unit` 单独运行遍历器及中断反压测试。程序、轨迹与输入指纹在 `$(BUILD)/sv39/run-*` 及 `$(BUILD)/img/`。
- `platform` 单独运行固件、边界和翻译用例，需要 dtc、fdtget 和[本地 P8 固件](../verif/linux/boot/README.md)。用 `FW_DIR` 指定包含原版 fw_jump.bin 和 fw_jump.elf 的目录。输出在 `$(BUILD)/platform/run-*`。仅运行 UART/RAM 单测用 `platform-unit`。
- `ppa4`、`ppa8` 或 `ppa` 分别在独立目录运行 Yosys、ABC 和工作区的 `yosys-sta`。命令打印当次报告目录，查看 `summary.json`、`stat.txt`、`ooo_core.rpt`、`ooo_core.cap` 和 `ooo_core.pwr`。需要本地 iEDA、Nangate45 典型库和约束脚本。流程退出 0 表示生成并核对了报告，时序余量、功耗假设须另读。

<a id="ipc"></a>
## 单宽 IPC 基线

在根目录运行 `make -C npc/ooo BUILD=build/p4/baseline ipc`。复用 `system` 的两种缓存模型和隔离 REF。运行目录为 `$(BUILD)/ipc/run-*`。每份镜像包含 67 圈循环，每圈 64 条 ADDI、计数减一和条件回跳。独立组有 16 路交错累加，依赖组逐条使用上一条算术结果。两组均跑 AXI 延迟 0 和 3。

[计量器](system/ipc.py)检查完整程序，再以第 3 圈到第 67 圈首条退休之间的 64 个完整循环计时。窗口内出现 AXI 握手则拒绝该热循环结果。每例保存 `.trace`、`.bus` 和运行日志，四组三方对拍全部通过才写 `summary.json`。周期差包括分支恢复和未退休的拍。当前解析器只接受单退休。[实测和限制](../verif/records/process/ooo-p4/README.md#ipc) · [复核步骤](../verif/records/process/ooo-p4/evidence/README.md)。

## 数据通路

```text
顺序 PC → 派发与重命名 → 循环 ROB 中最老的就绪指令 → 整数 ALU / 多周期 MDU
                       ↑     │                         │
                       │     └→ 仅队首可访存或改向       │
                       └────────────────── 单完成口 ←───┘
                              队首退休 → 架构 GPR
                              队首异常 → 记录 CSR、撤销年轻指令、跳转
```

1. [顶层](rtl/ooo_core.sv)每拍最多派发、发射、完成、退休各一条。ROB 深度为 2 的幂，本阶段实测 4、8。每个槽保存 PC、指令、源标签、目的寄存器、值与异常。派发先取源映射，再覆盖目的映射。x0 不分配映射。满队列即使同拍退休也等到下一拍再收指令。
2. 源值来自已完成的生产者，或来自架构 GPR。生产者退休时撤销对其槽位的依赖，同拍派发也处理这个边界。较新的同名生产者可提前完成，但无法抢先退休并覆盖尚需读取的旧值。只有最新写者退休时才清映射。
3. [执行单元](rtl/ooo_execute.sv)处理 RV64I 整数运算、W 形式、分支、跳转、地址与异常检查。[乘除封装](rtl/ooo_mdu.sv)支持 RV64M 的 13 个编码。构建时从[原核](../vsrc/ysyx_22040750.v)提取 Booth 乘法、基 4 单元与迭代除法。旧除法器在返回时仍读取输入符号，封装为其保存符号。[紧凑版](rtl/ooo_div.sv)在启动时保存符号，以 65 位试减替代 128 位试减。两版均在请求接受后 64 拍给出除法结果。
4. 同时只允许一个乘除请求，返回拍优先占用完成口。控制流和访存仅在队首执行，访存还须等乘除空闲。分支按顺序预取，改向时保留本条链接写回，撤销所有年轻映射、结果和在途乘除。平坦模型直接改向，缓存桥会先排空在途的旧取指。

## 端口约定

同步高复位，所有握手和事件在上升沿采样。只在相应有效信号为 1 时解释载荷。

| 接口 | 有效条件与含义 |
|---|---|
| 取指 | `imem_addr` 在允许取指时给出物理地址，`imem_valid && imem_ready` 接受对应的 32 位 `imem_data`。允许停供。`imem_error` 在握手时令该槽携带取指故障。`imem_flush` 表示改向、等待翻译、故障暂停或停机，外部丢弃旧响应。 |
| 数据 | `dmem_valid && dmem_ready` 同拍完成一笔。等待时保持请求。显式访存及页表读写共用 64 位物理字节地址，`1 << dmem_size` 为字节数，读写数据均在低位，小端。写只在 `dmem_write && !dmem_error` 的有效握手时生效。无拆分响应。 |
| 取指同步 | 平台配置的队首 FENCE.I 保持 `fence_req`，缓存完成同步时返回 `fence_ready`。裸核默认关闭该配置，可将 ready 接零。`dmem_machine` 标明 MPRV 生效后的数据权限是否为 M。 |
| 完成 | `complete_valid` 与 `complete_pc` 用于观察乱序，包含错路或故障指令。仅 Verilator 暴露 `kill_mdu` 检查冲刷覆盖。 |
| 退休 | `retire_valid` 交付 PC、指令、rd 和数据，rd 为 0 时忽略写值。每笔显式写存储先在不可撤销的队首握手，随后退休。 |
| 陷入 | `trap_valid` 与退休互斥。`trap_pc` 为故障 PC 或中断恢复 PC。`trap_irq` 给出 cause 的最高位，`trap_cause` 给出低四位。`trap_tval` 是附加值，`trap_target` 是处理入口，`trap_to_s` 标识 S 态处理，`priv_mode` 是陷入前的模式。 |
| 中断 | `mtip` 接缓存桥的 `I_mtip` 电平。软件在 M 态可置 SSIP/STIP，S 态可通过 sip 写已委托的 SSIP。 |

平坦回归使用独立指令映像、稀疏数据 RAM 和本地顺序模型。FENCE 由访存串行化满足，默认配置的 FENCE.I 触发非法指令。P1 compare 和早期平坦接口测试显式使用 `PRIVILEGED=0`，保留首次异常后停机的契约。缓存系统和中断测试默认启用特权。只验证单 hart。

<a id="priv"></a>
## 特权与陷入

[特权模块](rtl/ooo_priv.sv)默认从 M 态启动。SYSTEM 在 ROB 队首执行，CSR 读值走普通写回口，写入和 xRET 只在退休时生效。异常、中断与成功的 MRET/SRET 清除 LR 保留和所有在途年轻指令。委托遵循 medeleg/mideleg，M 态不会向下委托。直接模式取向量基址，向量模式仅在中断时加上四倍原因号。

- 支持目标错位 0、取指访问错 1、非法 2、断点 3、读错位和访问错 4/5、写错位和访问错 6/7，U/S/M ECALL 8/9/11 和取指、读、写页故障 12/13/15。地址错误保留完整 64 位值。非法指令记录 32 位编码，断点记录 PC。ECALL 和中断的 tval 为零。
- 按使能、委托和当前模式筛选中断，按 MTIP、SSIP、STIP 的顺序响应。在 ROB 为空或上一条已退休时才接收，已发出的访存和 AMO 先完成。切换特权后重新判断使能。复位时 satp 为 Bare。合法 WFI 与 SFENCE.VMA 串行完成。cycle、time 使用核周期计数，instret 计正常退休。平台配置的 time 与 mtime 同步。未实现 PMP 或外部中断控制器。
- 特权轨迹在下述 R/T 格式末尾增加 `mode to_s target`，T 的 data 记录 tval，中断的 insn 为零。[对拍器](system/priv_oracle.py)逐条比较 PC 和 GPR，另用指令和 CSR 状态推导陷入、返回与委托。三份无设备 REF 程序在验证外壳使用 `--no-clint` 拉低 MTIP。原 CLINT 的 mtimecmp 复位为零，默认输出高电平。[定向程序](system/priv_faults.S)保留该输入，处理程序内的断点继续执行，仅以指定出口的 EBREAK 结束。[平坦测试](sim/priv_irq_tb.sv)独立注入可控制的中断。

<a id="sv39"></a>
## Sv39 地址翻译

[特权模块](rtl/ooo_priv.sv)接受 satp 的 MODE 0 和 8，其他 MODE 写入保持原值。M 取指直通，MPRV 置位时 M 数据访问使用 MPP。U/S 根据 satp 选择翻译，SUM 只影响 S 对 U 页的数据访问，MXR 允许读可执行页。satp 写指令与合法 SFENCE.VMA 退休时撤销年轻指令，从 PC+4 重新取指。所有 ASID 和地址范围均采用相同同步方式。

- [遍历器](rtl/ooo_sv39.sv)从 44 位根 PPN 逐级读 8 字节 PTE，检查虚址符号扩展、保留位、非叶 U/A/D、权限和超页对齐。支持 4 KiB、2 MiB、1 GiB。页表与目标均按下方物理表检查，地址截短前拒绝高位别名。默认取指限 Flash，平台配置增加主 RAM，隐式写入只允许落入 RAM。访问错误报告原访问类型的 1/5/7，页故障报告 12/13/15，tval 均为原虚址。
- 在同一物理 D 口先读 PTE，需要时整字写回 A/D，完成后才放行显式访问。失败 SC 仍查写权限，可置 A，保持 D。AMO 按写权限翻译一次，地址保留到写完成。页表读改写的互斥依赖单写入者。增加其他 hart 或 DMA 前要重审。
- 无 TLB。需要翻译的取指在 ROB 空时开始，期间不派发其他指令。取指遍历有在途请求时推迟中断，完成后可在派发前陷入。数据翻译归队首所有，中断等待该指令退休。此实现牺牲翻译模式下的执行重叠，Bare 仍可乱序执行。
- 轨迹中 P/p 为 PTE 读请求和响应，W/w 为 A/D 写请求和完成。显式 L/l、S/s 记录物理地址及数据，退休和陷入保留虚拟 PC。[同址和别名程序](system/sv39.S)共用[逐事件检查器](system/sv39_oracle.py)。[故障程序](system/sv39_faults.S)按[预期陷入和映射](system/sv39_faults.py)核对。另查[脏行写回、签名和负控](system/sv39_cases.py)。

<a id="atomic"></a>
## 单核 A

[原子单元](rtl/ooo_atomic.sv)只在 ROB 队首获得执行权。访存期间指令和操作数留在原槽位。所有 aq/rl 组合在本单 hart、无其他 RAM 写入者的环境里都按序访问。无 AXI 原子事务。设备不参与原子操作。增加第二个 RAM 写入者前须重新确定互斥和排序。

- [可写域](rtl/ooo_ram_map.sv)与缓存桥共用。A 指令用 rs1 给出的完整 64 位有效地址，若开启翻译则检查对应物理地址，仅允许自然对齐的主 RAM 与 SRAM。非法编码先报 2，错位报 4/6，越界或禁区报 5/7，斜线前为 LR，后为 SC 或 AMO。普通 Flash 读保持。平坦口注入的 AMO 读错也报 7。
- LR 在读完成后记录物理地址和宽度。保留跨分支改向，复位、成功的普通写或 AMO、正常结束的 SC、陷入或成功的 xRET 都会清除。SC 先检查地址权限，保留失配时返回 1 且没有数据事务，匹配时等写完成再返回 0。
- AMO 读完锁存旧值，写完成后只退休一次。W 形式用低 32 位计算，读出的旧值符号扩展到 64 位，写掩码保留相邻字。rd=x0 仍执行访存。

### 运行及判据

`make atomic` 使用前述裸核模型。两档 AXI 延迟均运行[汇编自检](system/atomic_probe.S)、[C 工作队列](system/atomic_jobs.c)、18 个标准 AMO 和 `lrsc`。只替换标准测试的[入口与终止宏](system/riscv_test.h)，.text 位于 Flash，.data 和 .bss 位于初始全零 SRAM。构建拒绝 .data 非零的镜像。Zacas 未在本范围。

新核 A 程序单独逐条[对照 NEMU](system/atomic_oracle.py)，普通程序保留三方核对。A 程序的轨迹在下述格式上增加小写 `l` 和 `s` 记录 CPU 侧读响应与写完成。LR 的顺序为 `L l R`，AMO 为 `L l S s R`，成功 SC 为 `S s R`，失败 SC 只有 `R`。程序须按预期写出实际 SRAM 签名，a0 为零且以 EBREAK 结束。另查操作覆盖、脏行回写、[异常与注错](system/atomic_cases.py)。运行目录为 `$(BUILD)/p3/run-*`。

<a id="platform"></a>
## 单 hart 平台与固件

`make platform` 由[生成脚本](platform/soc.py)在构建目录单独启用 `PLATFORM=1`。保留原缓存、CLINT、Flash 和 SRAM，主 RAM 由 [AXI 模型](system/axi.h)提供。低 4 MiB 保留原转换器，其余主 RAM 用 64 位突发。平台核本体综合用 `make PLATFORM=1 ppa8`。这些改动不改变原 SoC 的物理容量或默认裸核配置。

| 物理地址，含首尾 | 平台访问规则 |
|---|---|
| 0x80000000–0x87ffffff | 128 MiB 主 RAM，可取指、读写、使用原子指令和页表 |
| 0x02004000–0x02004007 | M 态 mtimecmp，对齐 32/64 位读写，复位全 1 |
| 0x0200bff8–0x0200bfff | M 态 mtime，对齐 32/64 位只读，原平台每拍加一，Linux 仿真每 500 拍加一 |
| 0x10000000–0x10000007 | [轮询式 16550 子集](platform/uart.h)，仅字节读写，发送立即完成，无中断 |

- [设备树](platform/ooo.dts.S)声明单 hart、1 MHz 时基和串口。MMIO 禁止取指、原子操作和隐式页表访问。有效 S/U 权限不可直接访问计时器。串口可经页表显式映射。
- 队首 FENCE.I 暂停取指，桥先排空旧请求，再通知两侧缓存同步。缓存完成写回和失效后才允许退休，从 PC+4 重取。I 口未发出请求时，地址值不参与判断缓存是否就绪。
- [镜像检查器](platform/images.py)核对本地 P8 固件指纹、ELF 装载范围、DTB 和各镜像边界。宿主预装固件、[S 态探针](platform/probe.S)和 DTB。[Flash 启动桩](platform/boot.S)以 a0=0、a1=0x82200000 进入 0x80000000，固件跳至 0x80200000。
- [运行器](platform/run.py)在两档延迟下运行[物理边界](platform/bounds.S)、[翻译与设备权限](platform/translated.S)和固件。[检查器](platform/verify.py)核对 CSR 探测、S 态交接、自修改代码、两次 SBI TIME 调用、MTIP、STIP、SRET 与串口往返。固件初始化仅记录关键 CPU 事件，交接后保留全部事件。完整 AXI 记录在各自的 `.bus`。见[验收证据](../verif/records/process/ooo-p3/platform/evidence/README.md)。

<a id="linux"></a>
## 单 hart Linux 启动和交互

在根目录运行 `make -C npc/ooo BUILD=build/linux/final linux`。只检查镜像、串口、控制台和计时 CSR 用 `linux-unit`。单独运行 [cycle/time 读回检查](sim/time_tb.sv)用 `time-unit`。需要[本地 P8 资产](../verif/linux/boot/README.md)，[镜像检查](platform/linux_images.py)使用原始清单、固件 bin/ELF、内核和固件配置、Image 与内嵌的 initramfs。加载 0x82200000 处的[新平台设备树](platform/ooo.dts.S)，命令行为 `console=ttyS0,115200 earlycon`。旧设备树的串口是 0xa00003f8，新平台为 0x10000000。

按用户确认的时钟比，只有 `linux-model` 选用 `linux-soc.v` 和 `OOO_EXTERNAL_TIME`。CLINT 每 500 个核心周期增加一次 mtime，time CSR 直接读取该寄存器。cycle CSR 每拍增加。DTB 的 1 MHz 配合 Linux 的 HZ=250，每 2,000,000 拍一个周期。此比值不表示综合达到 500 MHz。原平台继续测试每拍一 tick。

1. [模型](platform/linux.cpp)检查 Flash 复位、固件和 Linux 入口、特权级、a0、a1、satp、Sv39 和用户态执行。每千万拍输出退休 PC、定时器与串口进度。Linux 长跑省略逐笔 AXI 日志，保留握手与错误检查。定向平台用例仍写完整日志。
2. 主机管道接入 [UART](platform/uart.h)。Linux 以 IRQ=0 轮询 IIR，仍需上报接收、短包及发送就绪状态。模型复用 [P8 串口](../../nemu/src/device/serial.c)的 16 字节队列、回环与简化超时语义，无外部中断线。RX 在 AXI 读握手完成后计数，内部回环单独处理。
3. [控制台检查](platform/linux_console.py)先查启动里程碑和行首 `/ # `。依次执行 `cat /proc/uptime`、`ls /`、`cat /init`、`cat /proc/uptime`。每条命令用 `&& echo` 打印独立标记，核对命令回显、结果正文、标记独占一行和下一次提示符。目录项逐个匹配，/init 按换行归一后的完整内容核对。脚本里的 PS1 不能触发发送。
4. [宿主](platform/linux_run.py)要求客体时间递增，首次接收和停止之间有 MTIP、STIP、比较器更新、SRET 和 U 态退休。成功后关闭输入并等待模型正常退出。宿主主动停止不证明 Linux 关机。超时、中途退出、错误输出及输入漂移都不通过。

每次在 `$(BUILD)/platform/linux-*` 下生成 `inputs.json`、`progress.log`、`tx.uart`（客体输出）、`sent.uart`（宿主发送）、`rx.uart`（客体读入）及 `result.json`。应结合退出状态和本次目录核对。[执行记录](../verif/records/process/ooo-p3/linux/README.md)区分离线检查与实际启动进展。

## 缓存与裸核对拍

`make -C npc/ooo system` 固定使用 8 项 ROB 和紧凑除法器。先运行 `cache-unit` 与 `axi-unit`，分别构建 `old-model` 和 `ooo-model`，再由 [run.py](system/run.py) 执行对拍、越界探针和错误注入。还需仓库 NEMU 的宿主构建依赖。输出在 `build/p2/`，每次独立生成 `run-*/inputs.json`、REF、两核日志和事件文件。运行时会打印本次路径。

### CPU 与缓存的接口

[ooo_cache_core](rtl/ooo_cache_core.sv) 使用原 CPU 端口。I、D 各允许一笔在途。取指握手后等待缓存脉冲，ROB 满时保存指令，改向时排空旧请求。即使目标 PC 没变也不能把旧响应当成新响应。越界 PC 进入 ROB 时记录 cause 1，等到队首再报告。数据端由队首显式访问或页表遍历器发起，在缓存接收当拍只发一次，匹配读或写完成后才交付结果。读掩码在低位，写掩码与数据按地址低三位移到对应字节道。

| 默认裸核物理范围，含首尾 | 允许的访问 |
|---|---|
| 0x30000000–0x30ffffff | Flash 取指、读数据。复位 PC 为起点 |
| 0x80000000–0x803fffff | PSRAM 可缓存读写 |
| 0x0f000000–0x0f001fff | SRAM 直通读写 |

在截为 32 位前检查完整地址。数据越界读写分别报告 5、7。原缓存没有给 CPU 返回 AXI 错误的端口，脏行写回也可晚于 store 退休。总线应答错误、超时和越界事务均使验证失败。裸核未开放 SDRAM、MROM、CLINT 寄存器或其他设备的地址访问。

### 验证边界

- [Makefile](Makefile) 在构建目录生成两份原顶层。两份都在 CPU 和 I-cache 间对零 PC 同步拉低 ready 与 valid，防止旧核 EBREAK 提前跳到初始 mtvec 占住共享读通道。[p2_top](system/p2_top.sv) 断言只有原核发出有效断点才允许出现该请求。新核版本另换 CPU 实例类型，并提供仅用于对照无设备 REF 的 MTIP 开关。保留缓存、SRAM 阵列、仲裁、总线转换与主口，原工程选源和整机顶层不变。
- [AXI 存储模型](system/axi.h) 按实际握手更新字节，读写方向各一笔，先收 AW 再收 W。模拟自然对齐单拍与 INCR 突发，分别测试零延迟和各通道插 3 拍。每个用例从全零 RAM 和同一 Flash 镜像开始。此模型未模拟实际 SoC 外设和芯片时序。
- [采样器](system/tb_system.cpp) 在上升沿前记录 `cycle kind pc insn rd data addr mask cause`，除种类外均为十六进制。R 为正常退休，T 为独立陷入，L/S 为缓存接受的读写。L/S 按字节地址右对齐，L 的数据通过退休写回核对。另存 `.bus` 记录 AXI 五通道握手，物理回写和指令 store 分开核验。定向测试的物理检查按实际程序预期的直通写入与脏行驱逐顺序执行。
- [oracle.py](system/oracle.py) 复用 [NEMU 隔离构建](../../nemu/tests/m1_p9_ref.py) 的 riscv64-ref_defconfig 和无设备共享库，每次对拍启用新进程，按既有 init(0)、33 个 64 位字的 PC/GPR 接口逐条执行。按程序序关联数据事件，不按周期或相同 PC 合并。EBREAK 只核 PC、编码和两核 cause 3，终止时检查实际写入签名，不调用 REF 的退出路径。原整机退出约定不变。
