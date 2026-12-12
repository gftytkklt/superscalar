# 缓存、互连、SoC 与外设交叉审阅

2026-12-12，按[整体计划](../plan/README.md)核对选源、模块边界、关键条件及反例。最先要验证的是 **SDRAM 上半区突发末拍的 rank、MROM 后备存储和 CLINT 非命中读**。下列是当前源码的静态推导，未运行仿真、构建、形式验证或 STA，不替代 [NCR-I06](../../npc_correctness_review/INTERFACES.md) 等后续逐分支审阅，也不改变 [LPR](../../linux_prerequisite_review/README.md) 与 Linux 主线停点。

## 选源与身份

下文行号以本次工作树为准。核指 [ysyx_22040750.v](../../../../../vsrc/ysyx_22040750.v)，生成顶层指 [ysyxSoCFull.v](../../../../../ysyxSoC/generated/ysyxSoCFull.v)。`soc/`、`perip/`、`rocket-chip/` 均相对 [npc/ysyxSoC](../../../../../ysyxSoC/)，控制器三文件相对 `perip/sdram/core_sdram_axi4/`。

| 核查对象 | 本次结论 |
|---|---|
| [npc/Makefile](../../../../../Makefile) 31–46、84–103、135–150 | 选 1 个核 .v、32 个 perip .v、精确文件名 ysyxSoCFull.v 和 10 个性能/探针 .sv，顶层 ysyxSoCFull。目录中的 ysyxSoCFull-ChipLink.v 不在此集合。编译集合包含 sdram_top_apb.v，实例为 sdram_top_axi。整机命令含 `--noassert`，不可直接充当断言回归。选源不保证旧 BIN 就来自这棵树。 |
| [SoC.scala](../../../../../ysyxSoC/soc/SoC.scala) 26–57、98–140 与生成顶层 2592–2624、4272–4494、4525–4776、4832–4891 | 一颗 CPU，CPU 复位带 10 级延迟，外部中断输入接零。SDRAM 直接建 AXI4SDRAM 节点，APB 桥接 APB 延迟模块和扇出。ChipLink 生成条件为 false，当前无对端。 |
| [生成流程](../../../../../ysyxSoC/Makefile) 7–39、[SDRAM.scala](../../../../../ysyxSoC/soc/SDRAM.scala) 13–24、53–86 | ysyxSoC 下 USE_CHISEL=1 的 verilog 目标才走 Rocket → TestHarness → sed → SDRAM 补丁 → APB 拼接。DQ32、DQM4、rank 已在 Scala 声明，现有 rank 会使 scripts/sdram_ext_patch.sh 23–26 直接返回。生成后应单独验端口连通性与地址边界。保留 [P-D 原约束](../../B3_STAGE8_PD_DEBUG.md) 的 TransferSizes(1, beatBytes)，不通过改能力声明掩盖实际突发问题。 |
| 嵌套差异 | ysyxSoC@8bbca288 与其 HEAD 相比，两个 delayer 增加 R45 分支，sdram_axi_core 增注释。rocket-chip@e4572b08 修改 build.sc、AXI4 Parameters.scala（lock/cache/prot/qos 位宽置零）及 system/TestHarness.scala，另有两组未跟踪 Scala 副本。本次 `diff -qr` 核对 soc/ 与 chiplink/ 分别同其 rocket-chip/src/main/scala/{ysyxSoC,chiplink} 副本一致。根提交无法独自恢复这些输入。 |

当前 SHA-256 可供后续配对。核为 `beab7992c594cd0ba32cfc56cc15a787c4355f4660c84954d7052398bf4e5e74`，生成顶层为 `56a7a98bb3ea31cc8b1eee0be23584021dd33ac3b5383c34aa97db5f6293fdba`，sdram_axi_core.v 为 `8ed879a920a53c8b54da378ac1135c697d12a6bf8a27559f437e3b181831a046`。后续需另存嵌套补丁、生成工具及参数版本、构建指纹、REF 与运行日志。

## 地址边界与对拍

核 884–885、903–921、2125–2129、3389–3391、4274–4304 和 [REF 配置](../../../../../../nemu/configs/riscv64-ref_defconfig) 5–16 给出以下差异。区间右端均不包含。`EX_MEM_mmio` 是数据访存的 skip 标记来源，传至 WB 后才交宿主。表中“无标记”不保证实际完成对拍，也不表示该地址可写。

| 区域 | I/D Cache 与实际路径 | EX_MEM 与模型边界 |
|---|---|---|
| Flash | `[0x30000000,0x40000000)` 可缓存，读突发经 axiburst2xxx 拆为 8 次 32 位单拍 | 无标记仅前 16 MiB。`perip/spi/rtl/spi_top_apb.v` 186–191、237–242 用低 24 位读，拒绝到达外设的写。宿主 `csrc/include/common.h` 16–17 容量 16 MiB。0x31000000 可与起点取同一后备字。 |
| PSRAM | `[0x80000000,0x80400000)` 可缓存，读写均拆单拍。`perip/psram/psram.v` 31、72–78 是 4 MiB 模型 | 无标记范围延至 0x88000000，匹配 REF 的 128 MiB pmem，不能据此分配物理 PSRAM 空洞。 |
| SDRAM | `[0xa0000000,0xa8000000)` 可缓存，4×64 位突发经 Xbar、axi4_delayer、axi64to32 转为 8×32 位 INCR | 该 128 MiB 无标记。REF 关闭 DEVICE 时在 [paddr.c](../../../../../../nemu/src/memory/paddr.c) 50–68 注册 SDRAM。本地 native 配置开启 DEVICE，地址用途不同。见下文容量及 rank 风险。 |
| SRAM / MROM | `[0x0f000000,0x0f002000)` 和 `[0x20000000,0x20001000)` 单拍，分别由 AXI4RAM、AXI4MROM 承接 | 均无标记。MROM 的可访问性另见下文。 |
| CLINT / APB 设备 | 核内 CLINT 拦截 `[0x02000000,0x02010000)`。APB 设备由 SoC.scala 33–41 选址 | 这类数据访问标记 skip。仅同步 PC/GPR 无法证明一次且仅一次的外设效果。 |

**SDRAM 的声明、路由和储存体须分开核实。** SoC.scala 44 的长度 `0x2000000` 是 32 MiB。[链接脚本](../../../../../../abstract-machine/scripts/linker-sdram.ld) 5–6 和双 rank 控制器按 128 MiB 工作。生成顶层 594–595、616–617 对输出 3 的 AR/AW 路由只比较地址位 31、29、28，4688–4708 确认端点为 SDRAM。因而首十六进制位 A 和 E 都可选中，0xa2000000 也满足，无法从 Scala 声明推断只通前 32 MiB。控制器 184–192 使用 [26:2]，0xa8000000 和 0xe0000000 存在别名风险。重新生成或加入 ChipLink 后宽松译码可能变化。建议先统一内存属性表，再用合法区首尾、32/64 MiB 边界、越界与别名对验证路由、容量和故障处理。

## 优先复核的静态反例

### SDRAM 上半区突发末拍可能错选 rank

以无并发请求时的 `0xa4000000` 冷读为例。核 143–159、1925、3335 在读数据期间不再保持旧 AR 地址，外部空闲 AR 地址可为 0。生成顶层 674、1168、2264 与 `perip/amba/axi4_delayer.v` 97–103、224–230、`axi64to32.v` 83–92 未为末拍再锁存 AR 地址。

1. `sdram_axi_pmem.v` 151–163、192–200、310–320 以 req_addr_q 走连续拍。末拍 RAM 接受沿将 req_rd_q 清零，若无写请求，addr_w 退回实时 axi_araddr_i。`sdram_axi.v` 143–144、172–174 将该地址直连控制器。
2. `sdram_axi_core.v` 612–639、717–735 在接受沿寄存 READ/WRITE 命令、列和 bank，rank 却直接取实时输入地址的 bit26。此时命令仍对应上半区末字 `+0x1c`，rank 可已回到 0。
3. `perip/sdram/sdram.v` 39–45、67–69、113–115、163–165 在反相时钟上升沿按 rank 门控片选，可能从错误的颗粒读出最后四字节。写回末拍在同类条件下也需检查。控制器对初始化、预充和刷新还需核实两个 rank 的命令覆盖。

[阶段 I 记录](../../STAGE_I_SDRAM_EXT.md) 81、99–102 在当时路径下假设事务地址稳定。后续 P-D 改为 AXI。当前 [SDRAM TB](../../../../sdram/tb_sdram_ctrl.sv) 108–130 在握手后不主动扰动空闲 AR 地址，且直连 32 位口，不能排除此反例。建议在匹配当前源码的 SoC 与控制器级分别预置不同 rank、同 bank/row 的互异哨兵，强制逐出后重填，逐拍对比命令对应的 rank、八个 32 位字和相邻行。覆盖空闲地址置零/保持/翻转及读写交错，先证失败再验证修复。失败时优先考虑让 rank 随命令寄存并独立处理全体管理命令。未复验前不把上半区写入可用容量承诺。

### MROM 与 CLINT

- **MROM 后备未初始化。** [soctest.cpp](../../../../../csrc/soctest.cpp) 46 只选 FLASH，[memory.cpp](../../../../../csrc/util/memory.cpp) 2、17–20、46–60 中 mrom 保持空指针。生成顶层 3119–3123、4940–4947 在 MROM 读握手调用 mrom_read，普通 32 位读 0x20000000 即存在宿主解引用风险。建议明确 MROM 镜像和未装载行为，首尾字、越界、非法宽度和写入都要给出受控结果。不能把宿主异常当作模拟的访存异常。
- **CLINT 读可能永久等待。** 核 596–619、631–639、4274–4288、4467–4473 对整窗接收 AR，仅精确命中 0x0200bff8 和 0x02004000 才产生 RVALID。读高字地址 0x0200bffc 或假设存在的 hart1 比较寄存器 0x02004008 将无响应。写端可对未命中项应答而不更新。`mtime` 每拍加一，[AM 驱动](../../../../../../abstract-machine/am/src/riscv/npc/timer.c) 3–22 用单次对齐 ld 规避拆分读。多核前应明确共享时基、每 hart 比较寄存器及 IPI、非法地址的有界完成/异常，测试关中断、重新使能及跨核唤醒。

## 提高并发前的接口约束

| 当前证据 | 触发场景与后续验收 |
|---|---|
| 核 308–445、1638–1666、2012–2024、3150–3175、3377–3378、4596–4622 | 每侧 4 KiB、64 组、2 路、32 B 行。两路都有效时缺失选 way0。控制器有参数，封装仍固定两路、6 位 SRAM 地址和 256 位行，转换桥 4716、4742–4757 也限制组合。先用同组 3 行、脏替换、部分写、跨行自修改代码验证，再谈改几何。 |
| 核 1802–1817、1897、1945–1986、2129、2716–2757 | WR_HIT 可在无 AXI B 时向 CPU 报写完成。若换成逐拍发请求的新 LSU，WR_HIT 同拍又有读命中时，SRAM 地址和片选优先新读，写使能仍按旧写，存在错误行写入或丢写风险。现有 EX_MEM 等响应并寄存下次请求，未证现核可触发。需测相邻周期读写同/异组、同/异路，并对比所有受影响字节。 |
| 核 1781–1807、1946、2113、3397 | 主读完成检查 RVALID 和 RLAST，但脏写启动、部分旁路清除直接采 RLAST。更换互连时覆盖无效 R 周期的 LAST 扰动，要求无提前写回、无伪完成。旧生成 Xbar 有响应选择门控，未判定现链已出现此错误。 |
| 核 95–159、4325–4378、4760–4763、4792–4798、4825–4836、5120–5132 | I/D 共用一路 AR/R，等末拍交付后释放，主端 ID 固定 0。转换桥读优先，写按槽分别记录 AW/W。新增 MSHR 前先冻结每来源事务标识、分拍归属、反压和公平性，验证 AW 先、W 先、不同 ID 交错、同 ID 顺序和取消后迟到响应。 |
| `perip/amba/axi64to32.v` 80–81、110–130、145–171，核 4921–4933、5285–5305 | 写拆分依赖实时 AWSIZE，返回 RID 来自实时 ARID，低半拍保存的 RRESP 未并入返回，核未消费 RRESP/BRESP。当前固定 ID、固定宽突发及控制器常 OKAY 限制了触发。放开并发前分别扰动空闲地址属性，向低/高半拍和写响应注错，核对 fault、脏行保留及唯一交付。 |
| `soc/AXI4ToAPB.scala` 49–95、`perip/uart16550/rtl/uart_top_apb.v` 35–40、`perip/ps2/ps2_top_apb.v` 104–131、`perip/vga/vga_top_apb.v` 46–65 | APB 桥限单拍至 4 B。UART 在 setup 侧触发，键盘读可弹 FIFO，VGA 按字节更新。新核需将有副作用请求限制在不可撤销点，验证错误路径零触达、重放不重复、延迟开关两档一致。核内 CLINT 与 AXI SRAM 不沿用该宽度限制。 |

[ChipLinkBridge.scala](../../../../../ysyxSoC/soc/ChipLinkBridge.scala) 18–36、146–172 定义远端窗口及桥。SoC.scala 60–70、108–125 可条件接入对端 SimAXIMem，但当前核从口握手及响应全部绑零，私有写回缓存也无探测、降级或失效端口。多核验证可先用共享串行内存和关闭私有数据缓存的配置建立真值，再引入一致性协议。逐项检查单写者/多读者、脏数据转移、外部写破坏 LR 保留、AMO 线性化、远端指令缓存与 TLB 同步、互连有界进展。逐 hart 退休对拍之外要保存读值来源和写入可见事件，才能检查共享内存次序。以上是候选前置条件，未批准 ChipLink、DMA 或一致性实现。
