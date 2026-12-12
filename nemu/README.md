# NEMU — 本工作区的 RV64 功能模拟器

**2026-12-12 静态核对。** 本项目以单 hart RV64 为主。NEMU 可独立运行软件，也可作为 NPC 的指令级参考。Linux 单核启动记录见 [M1 启动说明](../npc/verif/linux/boot/README.md)，模拟器与宿主的现状和回归条件见 [实审附录](../npc/verif/records/process/system_review_20261212/simulator/README.md)。

## 选择运行模式

| 使用场景 | 配置和入口 | 核对范围 |
|---|---|---|
| 独立运行软件或 Linux | 本地 native 配置选 RV64、`TARGET_NATIVE_ELF=y`、`DEVICE=y`，当前 `DIFFTEST` 关闭。Linux 多镜像装载见 [monitor.c](src/monitor/monitor.c) | PMEM 从 `0x80000000` 开始，当前 128 MiB。串口、时钟、键盘、VGA、音频和磁盘模块启用，SD 卡关闭。镜像和外设状态需另核。 |
| NPC 对 NEMU | [riscv64-ref_defconfig](configs/riscv64-ref_defconfig) 选择共享库、静态内存、关闭设备。NPC 选 `DIFF=1` | [三参 regcpy](src/cpu/difftest/ref.c) 传 32 个 GPR 和 PC，普通指令对比执行前 PC、执行后 GPR。设备访问可跳过，不直接核对内存、CSR、特权状态或多核可见性。只有关闭设备的构建才在 `0xa0000000` 注册 SDRAM。 |
| NEMU 对外部参考 | [Kconfig](Kconfig) 启用 `DIFFTEST` 后 RISC-V 默认选择 Spike | [二参 regcpy](src/cpu/difftest/dut.c) 用于另一套接口。使用前须核准参考适配器、ISA、错位策略及镜像。 |

**旧二进制已隔离。** [修复与复测](../npc/verif/records/process/system_repairs_20261212/README.md)记录本地新组合。 当前源码的 `difftest_raise_intr` 会写回目标 PC，NPC 会显式调用 `difftest_init(0)`。本地旧 REF（SHA-256 前缀 `2ae21a86`）未写回 PC，旧宿主（`a9a2f8b7`）未保证传入 0。应从对应源码隔离重建两端，验证端口、注入后的第一条指令及 PC/GPR 注错拒绝。当前 NPC 只解析中断注入符号，未调用该接口。[二进制定位和只读复核方法](../npc/verif/records/process/system_review_20261212/simulator/README.md#elf-pair)

## 源码和恢复条件

- [RV64 解码](src/isa/riscv32/inst.c) 包括整数、乘除、A 扩展 W/D、CSR、FENCE 与 FENCE.I。[特权和异常](src/isa/riscv32/system/intr.c) 覆盖 M/S/U 子集，[Sv39](src/isa/riscv32/system/mmu.c) 用软件页表遍历。部分非法编码仍进入宿主 INV，EBREAK 用作测试终点。当前模型按单 hart 串行解释，无法验证跨核内存顺序。
- [选源规则](src/isa/filelist.mk) 读取 `src/isa/$(GUEST_ISA)`。本地目录软链接 `src/isa/riscv64 -> riscv32` 未由根仓跟踪。冷启动先在 `nemu/` 核对 `readlink src/isa/riscv64` 和目标文件。仅当该项缺失时，可在还原用工作副本中执行 `ln -s riscv32 src/isa/riscv64`。不要覆盖已有目录。
- 确认生成配置中 `CONFIG_ISA_riscv=y`、`CONFIG_RV64=y`、`CONFIG_ISA="riscv64"` 且未开启 RVE。[旧 AM 配置](configs/riscv64-am_defconfig) 使用已失效的 `CONFIG_ISA_riscv64`，不能据文件名推断运行于 RV64。当前工作树未见 x86 ISA 目录，其他 ISA 不作为本次基线。
- [M1 测试入口](tests/) 覆盖特权、原子、Sv39、设备及 REF。[P9 脚本](tests/m1_p9_ref.py) 复用已构建的 NPC，可用 `--npc` 选择独立模型，包含 IRQ 后 PC 与处理指令检查。该脚本不重建宿主。

## 上游项目历史简介

以下保留原始介绍。ISA 支持、设备数量及保护能力以本页上方的本地实现和实际生成配置为准。

NEMU(NJU Emulator) is a simple but complete full-system emulator designed for teaching purpose.
Currently it supports x86, mips32, riscv32 and riscv64.
To build programs run above NEMU, refer to the [AM project](https://github.com/NJU-ProjectN/abstract-machine).

The main features of NEMU include
* a small monitor with a simple debugger
  * single step
  * register/memory examination
  * expression evaluation without the support of symbols
  * watch point
  * differential testing with reference design (e.g. QEMU)
  * snapshot
* CPU core with support of most common used instructions
  * x86
    * real mode is not supported
    * x87 floating point instructions are not supported
  * mips32
    * CP1 floating point instructions are not supported
  * riscv32
    * only RV32IM
  * riscv64
    * only RV64IM
* memory
* paging
  * TLB is optional (but necessary for mips32)
  * protection is not supported
* interrupt and exception
  * protection is not supported
* 5 devices
  * serial, timer, keyboard, VGA, audio
  * most of them are simplified and unprogrammable
* 2 types of I/O
  * port-mapped I/O and memory-mapped I/O
