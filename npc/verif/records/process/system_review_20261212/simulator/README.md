# 模拟器、参考模型与 SoC 宿主审阅

2026-12-12，根仓 `boot_linux@65edf6c`。[审阅总表](../README.md) · [开发路线](../roadmap/README.md)。下列源码位置相对仓库根目录，`ISA/` 指 `nemu/src/isa/riscv32/`，`RTL` 指 `npc/vsrc/ysyx_22040750.v`。本轮为静态核对和本地 ELF 只读检查，未加载动态库、运行模拟器或重新编译。

**优先级最高的是重建相互匹配的基线。** 本地默认 NPC 主程序与 NEMU REF 各有一处可定位的旧行为，分别缺少已提交的初始化传参、注入后 PC 写回。只换 REF 会保留旧宿主。先用当前源码在隔离输出目录重建两端并复核接口，再采信新回归。此结论细化 [NCR-F0017](../../npc_correctness_review/u1/HOST_BUILD_REVIEW.md#ncr-f0017)，不撤销 [CCR-F0116](../../code_correctness_review/crp-f0116/README.md) 和 [CCR-F0119](../../code_correctness_review/crp-f0119/README.md) 对各自版本的验收。

## 1. 选源和覆盖

根仓 `git ls-files nemu npc/csrc` 得 169 + 9 项。NEMU 包括 69 项 src、18 项 include、23 项 tests、43 项 tools、5 项 configs、3 项 scripts、4 项 resource 和 4 项顶层文件。逐类盘点后复核 RV64 构建配置、取指至提交、异常与翻译、设备访问、两端 ABI、宿主全部 9 个文件和测试判定，复用 [CCR P2](../../code_correctness_review/P2.md)、[P3](../../code_correctness_review/P3.md) 和[修复台账](../../code_correctness_review/repair-status/README.md)。未把工具生成器、第三方模拟器全树、旧 ISA 分支或全部设备逐行重审记为完成。

| 模式 | 选源、状态与限制 |
|---|---|
| RV64 native | `nemu/Makefile:21–40` 读 auto.conf，`nemu/src/isa/filelist.mk:16–17` 用 GUEST_ISA 选源。本地 .config 和 auto.conf 为 RV64、native、DEVICE 开、DIFFTEST 关。PMEM 128 MiB，自 0x80000000 起。UART、RTC、键盘、VGA、音频、磁盘启用，SD 卡关闭。启用磁盘模块并不证明镜像存在。 |
| NPC 的 shared REF | `nemu/configs/riscv64-ref_defconfig` 选择 RV64、TARGET_SHARE、GARRAY、DEVICE 关。`nemu/src/memory/paddr.c:42–69` 仅无设备时注册 0xa0000000 起的 128 MiB SDRAM，native 的同址段有设备映射。无设备的 `time` 读零，参见 `nemu/include/device/timer.h:5–15`。不能直接比较两种配置的 MMIO、时间或同地址负载。 |
| 模拟器作 DUT | `nemu/Kconfig:169–206` 控制另一路 DIFFTEST，RISC-V 启用时默认选择 Spike。这与 NPC 的 `DIFF=1` 开关相互独立。QEMU、KVM 和现存的 Spike 构建产物均未在本轮运行。 |
| RV64 目录与配置恢复 | 实测 `readlink nemu/src/isa/riscv64` 为 `riscv32`，路径受 `nemu/.gitignore:2` 忽略。仅克隆根仓需恢复该目录链接或等价选源。休眠的 `nemu/configs/riscv64-am_defconfig:1` 使用未定义的 `CONFIG_ISA_riscv64`，现行 `nemu/Kconfig:3–33` 需要 `ISA_riscv` 和默认关闭的 `RV64`，沿 [F0022 限制](../../code_correctness_review/crp-f0022/README.md) 处理。该配置与 REF、`ARCH=riscv64-nemu` 分开。 |
| 非默认分支 | `ISA/include/isa-def.h:21–33` 在 RVE 下仅 16 个 GPR，而 `nemu/src/cpu/difftest/ref.c:69–92` 和 `ISA/difftest/dut.c:20–26` 固定遍历 32 个。RVE 不能套用现有接口。RV32 与 RV64 共用源，但 `nemu/include/common.h:41–44` 仅 ISA64 定义 128 位类型，`ISA/inst.c:360–362` 无对应条件保护。MIPS、LoongArch 仅见教学解码骨架，未见 x86 ISA 目录。均不作为可用基线。 |

<a id="elf-pair"></a>
## 2. 本地默认产物与现行源码的两处直接差异

| 只读对象 | SHA-256 |
|---|---|
| `npc/build/ysyxSoCFull` | `a9a2f8b7b76fe71149ad493feea44b3e4dcaad632578af8691ffd0ecc9274595` |
| `nemu/build/riscv64-nemu-interpreter-so` | `2ae21a862cbd667658efbb8bf465df9d2e197cb84e777ab925fe86adef4f79ce` |
| `npc/verif/build/m1p9-ref-final/ref.so`，历史对照 | `ea44e661db1b9ef12612ef6d07449bc9c5efa920c8267149801d45f4a134ee62` |
| `nemu/build/riscv64-nemu-interpreter`，native | `c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57` |
| `nemu/.config`，native | `1f39c9964be5cc00d9aa28e1e1b1cde4b72e651e77c3d6ed181788b27d0d94f7` |
| `nemu/configs/riscv64-ref_defconfig`，REF 配方 | `c4ae49f3d969ed40b76c7c2893450eb289dc6f581c4296013e0eae01169c80b6` |

`npc/Makefile:154–157` 默认追加上述 NEMU 动态库。现存 `npc/build/.build_cfg` 为 DIFF=1、PERF=1、PERF_R45=1，WAVE、WITH_TRACE、WITH_SDL、DEBUG_APBDLY、PERF_R426 均为 0。配置戳、时间戳、导出符号齐全和文件名都不能代替版本配对。以下地址只对应表列哈希的 x86-64 ELF。

1. **REF 注入中断。** 当前 `nemu/src/cpu/difftest/ref.c:100–103` 将 `isa_raise_intr` 返回值写回 `cpu.pc`。本地 REF 的 `difftest_raise_intr` 在 0x646b 读取 `cpu+0x100`，经 0x6472、0x2c16 尾跳到 `riscv_raise_exception`。M/S 分支更新 CSR 和特权级，入口地址由 RAX 返回，两路径均无 `cpu+0x100` 写回。**现存 REF 不能用来验证显式注入后的重定向。** 当前 `npc/csrc/util/difftest.cpp:34–35` 只解析此符号，常规步进未调用，不能据此推导普通用例已失败。
2. **宿主传参。** 现行 `npc/csrc/util/difftest.cpp:36–41` 要求 `void (*)(int)` 并显式传 0。现存宿主在 0x10802 解析 `difftest_init`，0x1081a 保存至 RBP，0x10837 再调用 `dlsym` 解析 display，随后于 0x1085f 直接 `call *%rbp`，中间未将第一个整数实参 EDI 设为 0。该机器码没有保证 `init(0)`，实际收到的 port 未测。当前 REF 的 init 只打印端口，不实施完整复位。

可在仓库根目录复核。先确认哈希，版本变化时按符号重新定位。

```bash
sha256sum npc/build/ysyxSoCFull nemu/build/riscv64-nemu-interpreter-so
nm -D --defined-only nemu/build/riscv64-nemu-interpreter-so
for symbol in difftest_raise_intr isa_raise_intr riscv_raise_exception; do
  objdump -d --disassemble="$symbol" nemu/build/riscv64-nemu-interpreter-so
done
objdump -d -C --start-address=0x106c3 --stop-address=0x108ca npc/build/ysyxSoCFull
objdump -s --start-address=0x722a0 --stop-address=0x722e0 npc/build/ysyxSoCFull
```

## 3. 哪些错误能够逃过现有对拍

| 路径 | 具体行为及触发 | 需要的反例和合格判据 |
|---|---|---|
| NPC → NEMU REF | `RTL:821–856` 单路有效、32 位 PC，`npc/csrc/soctest.cpp:119–132` 每个有效上升沿最多一次。普通步在 `npc/csrc/util/difftest.cpp:55–79` 先读参考当前 PC，再执行一步，取执行后 GPR。三参 regcpy 选择复制，结果包为 32 GPR + PC。未独立比较下一 PC、指令、内存、CSR、特权或 trap。错误 store 若未被读回，末尾签名可能看不见。 | 保留 PC/GPR 注错，增加只改 store 字节掩码、只改 cause、只改最后一条 next PC 的负例。要求在首个相关事件拒绝并留存定位。完整 RAM 比对应在缓存与待写事务约定的可见点进行。 |
| 设备跳过 | `RTL:903–921,2125–2128` 将 MROM、SRAM 纳入对拍但都绕过数据缓存。PSRAM 对拍窗口至 0x88000000，缓存只到 0x80400000。flash 对拍至 0x31000000，缓存按 0x3 前缀判断至 0x40000000。均为右端开区间。窗口之间的差集不能据此认作物理可用内存。skip 时直接复制全部 DUT GPR 并设 PC+4，连错误的无关 GPR 也会写入参考。 | 规定有效 PA 区间、设备宽度、响应和不可达地址。注入错误的非目标寄存器、重复读设备、越界访问，检查每条可追溯的设备事件及无关状态保持。异常、重定向与变长指令禁止沿用无条件 PC+4。 |
| NEMU → Spike | `nemu/src/cpu/difftest/dut.c:24–27,117–170` 用二参 regcpy，`ISA/difftest/dut.c:20–26` 比执行后 PC/GPR。attach 重送 PMEM 与寄存器，`nemu/tools/spike-diff/difftest.cc:39–77` 只传 GPR、PC。跨特权或分页后恢复会缺 CSR、特权、reservation 及设备状态。 | 禁止混装两条同名不同签名的 ABI。记录配置、断点与回放点。中断、satp 变更、LR 后分别恢复，与连续执行的事件流比较。未覆盖时从冷启动重放。 |
| Spike 配置生命周期 | `nemu/tools/spike-diff/difftest.cc:102–124` 以自动对象 `cfg_t cfg` 的地址构造长寿命 sim。嵌套源 `repo/riscv/sim.cc:46–47,105–108` 和 `processor.cc:31–35` 保存该指针。初始化返回后，错位访问可由 `mmu.cc:240,288` 经 `mmu.h:277–279`、`processor.h:190` 读取已结束生命周期的配置。当前适配器还指定单 hart、RV64IMAFDC、错位关闭。 | 启用此参考前应让配置与实例同寿命，校对 ISA 与错位策略。待授权后验证初始化返回后的错位 load/store，并用约定的定向结果和宿主生命周期检查双判。未证明现存 Spike 库已触发。 |
| 模拟器 MMIO | `nemu/src/memory/vaddr.c:91–101,135–136` 的 AMO 读以写权限翻译，仍可进入已映射的 MMIO。`nemu/src/device/io/mmio.c:56–64` 仅判整段范围。当前 native 的 UART 注册 8 字节，但 `serial.c:44,110` 要求单字节，基址 0xa00003f8 的四字节读可触及宿主断言。对键盘寄存器做 AMO 还可能先触发出队，后因写操作被拒，见 `keyboard.c:85–98`。 | 在调用设备前明确访问类型、位宽和副作用契约。分别证明合法字节事务只生效一次，禁用域 AMO、错误宽度和异常路径没有消费输入。此为配置边界，尚未替用户选择拒绝语义。 |
| 宿主加载与停止 | `npc/csrc/util/memory.cpp:23–52` 对缺失或过大文件打印后返回，调用者无失败状态。仅填镜像长度，`soctest.cpp:41–46,70–75` 却向 REF 同步整个 16 MiB，DIFF 还直接读取 argv[2]。`probe.cpp:26–37` 和 `soctest.cpp:128–164` 中 BAD、DIFF ABORT、主动停、RTL finish 可能同为退出 0，参见 [NCR-F0015](../../npc_correctness_review/u1/HOST_BUILD_REVIEW.md#ncr-f0015)。 | 缺参、不存在、空、超长、短读和错误参考库必须在复位释放前拒绝。固定未装载尾部策略并验证哈希，区分自然成功、预期失败、调试停止与超时。 |

嵌套 Spike 仓 HEAD 为 `b3cb1ef52ba0cb1bce84135febef1c4941c5455b`。忽略文件模式后仍见 `spike_dasm/spike_dasm_option_parser.cc` 删除，未恢复、未判定其导致现有构建失败。以上指针分析以该工作树源码为准。

## 4. 从单核基线到可信的多核参考

- **先固定测试分母。** `nemu/tests/` 的 P5、P6、P7、P8、P9 各有 4、2、3、13、1 个文件，分别覆盖特权与 INV、A、Sv39、设备与装载、REF。P5 明确将未匹配 opcode 视作宿主 ABORT，不能当完整非法指令 trap 测试。P6 脚本 35–45 行按 glob 排除 amocas，现场有 19 个标准 A 源，但脚本不校验全集。P9 脚本 48–78、81–135、138–216 行构建隔离 REF 并使用现成 NPC，保留 67 个 UI/UM 候选、7 个 CPU 样例及 PC/GPR 负控。仅检查导出存在不能覆盖注入返回值。须另核固定名单和哈希、skip 原因、init(0)、M/S direct 与 vectored 的 handler 首条、冲突结果拒绝。脚本以 Python assert 作判定，不能用优化模式执行。
- **分清模拟器时钟和提交数。** `nemu/src/cpu/cpu-exec.c:89–111` 每次 exec_once 后增加计数，取指异常也可由 `ISA/inst.c:444–452` 返回并被计入。宿主 inst/s 只代表解释器吞吐。每 hart 按顺序记录 PC、指令长度、下一 PC、GPR/CSR 写、trap、内存事务与序号，分离未退休异常和正常退休。双发射同拍第二槽必须能看到第一槽提交结果，逐槽比对，禁止只比较拍末快照。
- **单独验证原子性和可见性。** `ISA/inst.c:155–199,229–233,427–436` 串行处理 aq/rl、FENCE 与 LR/SC。SC 的错位检查先于 reservation 清除，普通 checked store 尝试即清，见 `nemu/src/memory/vaddr.c:145–155`。M/S trap 和返回路径未显式清除。当前 `ISA/reg.c:109–111` 的 mhartid 恒零，`nemu/src/device/mtimer.c:32–40` 有一个比较器。多核参考需独立 hart 状态、异常、计时与中断，统一物理地址上的 reservation 失效及共享写入顺序。检查同 VA 重映射、不同 VA 同 PA、远核写入、LR 后调度、AMO 与普通写冲突、跨核 TLB 失效。单一串行解释结果不足以判定多种合法交错，保留各 hart 的地址、写掩码、读值来源与同步事件，交由独立内存序检查。
- **按状态范围恢复。** `nemu/src/monitor/sdb/sdb.c:161–200` 快照只写 CPU_state 和 PMEM，且保存时未检查写入与关闭结果。多核重放需要配置版本、所有 hart、共享内存、页表 A/D、设备输入时间线、种子及一致的观察点。对比连续运行和恢复的逐事件摘要，缺字段时标记不支持。Linux 多镜像路径已有 `nemu/src/monitor/monitor.c:86–99,386–393` 的 kernel/DTB 区间同步，沿用已修 F0016。该装载逻辑不自动提供 NPC 的启动地址图。

上列回归是后续验收建议。本轮保留 [M2-P1](../../../../docs/LINUX_M2_PLAN.md) 人工分工、[LPR 现状](../../linux_prerequisite_review/M2_STATIC_REVIEW.md) 与原审阅门槛。
