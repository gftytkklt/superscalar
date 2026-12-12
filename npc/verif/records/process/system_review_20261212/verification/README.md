# RTL 验证实审与结果勘误

2026-12-12，基线 `boot_linux@65edf6c` 加现场本地资产。返回[总体审阅](../README.md)。行号相对 `npc/verif/`，`RTL` 指 [ysyx_22040750.v](../../../../../vsrc/ysyx_22040750.v)。本次核读验证源、比对现存产物并按源码复算，未构建、仿真或运行形式化。以下是独立交叉核实，原 [NCR 台账](../../npc_correctness_review/FINDINGS.md) 的阶段、分类及批准状态不变。

**先处理会误判成功的路径，再取同版基线。** 旧脚本可以在测试失败时返回成功，当前裸核的结束条件无法识别全部程序错误。旧 UI/UM 结果表的周期列还存在可由全部 66 个同名日志复核的量纲错误。三类问题要分开验收。

<a id="rvcycles"></a>
## 1. riscv-tests 的 cycles 列实际取到了 I-cache 命中数

[runner](../../../../riscv_tests_run.sh) 第 71 行取最后一个匹配 `t=[0-9]+` 的子串。`hit=480` 也会匹配 `t=480`。真正的 GOOD TRAP 行以半周期数开头，见 `../csrc/util/probe.cpp:26–36` 和 `../csrc/soctest.cpp:80–92,135–144`。调整列名或统一除二都不能修复混合来源。

- 现场 `records/process/RISCV_TESTS_RESULT_npc.md`（2026-09-23，DIFF=0，SHA-256 `80fa3ace95e1f04bcdbe779d192d4c8625c8c2366216c6e6fbaee3f2aa8dbd2a`）有 66 行 PASS 和 1 行 ma_data SKIP。逐项按名称找到 `build/rvtests_logs/npc/<测试名>.log`。**66/66** 行旧值同时等于上述提取式和 `ICACHE_STAT: hit`，均异于 `PERF[ebreak]: cycles`。另有 66/66 份日志出现 `PERF-CHECK FAIL deliver-decode!=bubble`。后者是计数一致性问题，不能仅凭它认定 ISA 结果错误。
- 例如 `rv64ui-p-add.log:12–16,22,30` 的 GOOD 时标为 134623，取指交付数减解码数为 26，bubble 为 24，ebreak、final、I-cache hit 依次为 67291、67292、480。原表第 10 行记了 480。该日志 SHA-256 为 `d7a41a46f3bf39d7332515884f35982d9d016916d0c08441eefc14d0d0fb082c`。
- 以下只恢复现场日志的数值及单位，保留历史表的原始功能分类。缺少完整同版身份和计数闭合证据，**不可用这列旧值或以下重读值签收性能目标**。新跑应单独保存路径与模型、输入及工具哈希，按指定窗口唯一匹配结构化 cycles 字段，另记终止半周期、退休数和各检查结果。缺失、重复或窗口不符时判数据无效。NEMU 原生解释器不产生这里的 DUT 周期。
- 复核方式为逐行拆分原表，按首列取日志，比较原 cycles、最后一处 `t=([0-9]+)`、带行首限定的 `^ICACHE_STAT: hit=([0-9]+)`、`^PERF\[ebreak\]: cycles=([0-9]+)` 和 `^PERF\[final\]: cycles=([0-9]+)`。以下表格保留同名日志身份摘要，目录为本地可覆盖资产。

<details>
<summary>展开 66 行现场复核表</summary>

| 旧表测试名 | 原列值 = hit | ebreak 周期 | final 周期 | 日志 SHA-256 前 12 位 |
|---|---:|---:|---:|---|
| rv64ui-p-add | 480 | 67291 | 67292 | `d7a41a46f3bf` |
| rv64ui-p-addi | 265 | 43579 | 43580 | `c71b0e44df85` |
| rv64ui-p-addiw | 262 | 43571 | 43572 | `23c93d84122b` |
| rv64ui-p-addw | 476 | 66047 | 66048 | `6f1620bccbf0` |
| rv64ui-p-and | 552 | 71079 | 71080 | `49ed9afdd78f` |
| rv64ui-p-andi | 241 | 37367 | 37368 | `47777fff7bf7` |
| rv64ui-p-auipc | 93 | 21131 | 21132 | `0e7572a66862` |
| rv64ui-p-beq | 330 | 44871 | 44872 | `a830424af4bb` |
| rv64ui-p-bge | 354 | 48603 | 48604 | `cdebc4a4d73c` |
| rv64ui-p-bgeu | 437 | 57355 | 57356 | `b24c7d319d26` |
| rv64ui-p-blt | 330 | 44871 | 44872 | `d0f7c0c926f9` |
| rv64ui-p-bltu | 409 | 53623 | 53624 | `03979f1cfbb7` |
| rv64ui-p-bne | 332 | 44875 | 44876 | `31a88e0de700` |
| rv64ui-p-fence_i | 446 | 34181 | 34182 | `2a2f73228b94` |
| rv64ui-p-jal | 89 | 21135 | 21136 | `ea9670f7efb6` |
| rv64ui-p-jalr | 154 | 27387 | 27388 | `04f51ded8ebf` |
| rv64ui-p-lb | 288 | 43679 | 43680 | `324f69fa579f` |
| rv64ui-p-lbu | 288 | 43679 | 43680 | `cd7ad0ee4a28` |
| rv64ui-p-ld | 466 | 67375 | 67376 | `cd985a797dbb` |
| rv64ui-p-ld_st | 1396 | 247833 | 247834 | `701be132a55d` |
| rv64ui-p-lh | 303 | 44911 | 44912 | `68167132f4d6` |
| rv64ui-p-lhu | 311 | 46187 | 46188 | `c1266b5794a8` |
| rv64ui-p-lui | 97 | 21139 | 21140 | `04e5a2df3513` |
| rv64ui-p-lw | 315 | 47419 | 47420 | `1e79a2dd5d7d` |
| rv64ui-p-lwu | 346 | 51159 | 51160 | `7f67a3f23d46` |
| rv64ui-p-or | 581 | 76055 | 76056 | `4ce77db0bf14` |
| rv64ui-p-ori | 234 | 37359 | 37360 | `3407be6d4a9b` |
| rv64ui-p-sb | 487 | 63783 | 63784 | `aa939ad3461e` |
| rv64ui-p-sd | 697 | 88767 | 88768 | `6f633e86a1a3` |
| rv64ui-p-sh | 550 | 70023 | 70024 | `860581aa35b7` |
| rv64ui-p-simple | 75 | 17403 | 17404 | `0b0848ac53db` |
| rv64ui-p-sll | 541 | 78483 | 78484 | `0dd065966fcf` |
| rv64ui-p-slli | 287 | 47311 | 47312 | `d2842534971d` |
| rv64ui-p-slliw | 293 | 48555 | 48556 | `4d63d8211eef` |
| rv64ui-p-sllw | 541 | 78483 | 78484 | `85636aed0278` |
| rv64ui-p-slt | 470 | 66039 | 66040 | `e987fb49917e` |
| rv64ui-p-slti | 258 | 42335 | 42336 | `03bad43b7cc7` |
| rv64ui-p-sltiu | 258 | 42335 | 42336 | `f0706ef49f8e` |
| rv64ui-p-sltu | 485 | 68531 | 68532 | `d13b0eaf6218` |
| rv64ui-p-sra | 517 | 73511 | 73512 | `bac41204994c` |
| rv64ui-p-srai | 277 | 44827 | 44828 | `c8de743f6d8d` |
| rv64ui-p-sraiw | 317 | 52291 | 52292 | `705d8c7e9510` |
| rv64ui-p-sraw | 552 | 79731 | 79732 | `f534ba0d2ec6` |
| rv64ui-p-srl | 555 | 78507 | 78508 | `b46f7951286a` |
| rv64ui-p-srli | 296 | 47319 | 47320 | `a5fbeefcac72` |
| rv64ui-p-srliw | 301 | 49799 | 49800 | `d9bcfceaee7d` |
| rv64ui-p-srlw | 547 | 78491 | 78492 | `be67319e9b4b` |
| rv64ui-p-st_ld | 744 | 128643 | 128644 | `5a140b9c3866` |
| rv64ui-p-sub | 472 | 66043 | 66044 | `e8481e69ba46` |
| rv64ui-p-subw | 469 | 64803 | 64804 | `d5a4450606f6` |
| rv64ui-p-sw | 571 | 70063 | 70064 | `5bc1ee66cda2` |
| rv64ui-p-xor | 576 | 76047 | 76048 | `c8bbcb5c44f3` |
| rv64ui-p-xori | 233 | 36123 | 36124 | `7b9391c74c40` |
| rv64um-p-div | 135 | 29111 | 29112 | `e4c74272d652` |
| rv64um-p-divu | 133 | 28915 | 28916 | `9667de825701` |
| rv64um-p-divuw | 126 | 27671 | 27672 | `667bf2b66238` |
| rv64um-p-divw | 129 | 27807 | 27808 | `bda109d98068` |
| rv64um-p-mul | 471 | 66279 | 66280 | `6f748219108a` |
| rv64um-p-mulh | 482 | 62967 | 62968 | `51dce24feec7` |
| rv64um-p-mulhsu | 482 | 62967 | 62968 | `fc27d8fdbc2b` |
| rv64um-p-mulhu | 510 | 67987 | 67988 | `3eb79a22b83a` |
| rv64um-p-mulw | 418 | 56243 | 56244 | `4854ce982661` |
| rv64um-p-rem | 127 | 27739 | 27740 | `f190db001108` |
| rv64um-p-remu | 128 | 27675 | 27676 | `8a7ce24ad7a5` |
| rv64um-p-remuw | 124 | 26499 | 26500 | `920ba4645c33` |
| rv64um-p-remw | 129 | 27807 | 27808 | `2d73c409efbb` |

</details>

## 2. 选源、终态和历史证据边界

| 路径与位置 | 实审结论 | 采信前的正反例 |
|---|---|---|
| [Makefile](../../../../Makefile) 38–68、75–117、128–142、148–185、191–217 | `all` 循环最后的 echo 掩盖子失败。断言批次会累积非零码，但空集可成功。微测试镜像只依赖 .S，链接脚本和编译参数缺席。PMODEL、ABURST 走时间戳，pboot 单列 PB_N。裸核两个 .ld 仅本地存在。formal 先依赖微测试镜像，再删除旧结果目录。对应 NCR-F0001/F0008 | 固定清单、模型/工具/参数及镜像身份。首例、中例、末例失败和缺件、空集必须整批失败。验证改单个 .ld、宏或模型参数后下游重建。先保留旧证据 |
| `riscv_tests_build.sh:14–30,61–84`、`riscv_tests_patch_env.py:21–68,126–148`、`riscv_tests_run.sh:30–101` | 当前 rv64ui 54、rv64um 13，独立 SKIP 仅 ma_data。适配会修改嵌套 env，存在 MARK 会跳过完整校验。任一 UI 文件可阻止自动重编，runner 遍历产物并按 GOOD 优先判定，汇总及表单写失败不可靠。对应 NCR-F0002/F0003 | 以源集合核对两端 ELF、bin、env、日志和唯一主机终止行。重复 GOOD、GOOD 与 ABORT/非零共存、缺 UM、超时、UNDET、报告写失败均应被拒。输出和日志按次隔离，默认 OUT 会覆盖旧表 |
| `../../am-kernels/tests/riscv-tests/isa/rv64ui/ma_data.S:21–35,93–100,314–336` 和 `env/p/riscv_test.h:183–203,240–267,312–327` | 原程序比较错位访问结果，未定义专用 mtvec_handler。未提供专用处理函数时错位 trap 会进入失败路径。适配还固定 hartid=0，禁用多核初始化和结束宏的 fence，强制 M 模式。旧 UI/UM 不能证明多核可见性 | 保留原 SKIP。按 M3 所选策略分别验证正确的错位数据结果或精确异常及零副作用。多 hart 测试需独立启动、每 hart 栈、真实同步和结束汇合 |
| `../../am-kernels/tests/cpu-tests/Makefile:18–61`、`../csrc/soctest.cpp:72–76,119–145`、`../csrc/util/difftest.cpp:51–79` | AM 的汇总与 riscv-tests runner 不同，会检查 GOOD/BAD 冲突和 wrong 的 XFAIL。必须核实 DIFF=1 和 REF 身份，默认 DIFF 关闭。比较 PC/GPR 且 MMIO 可回填，独立宿主退出码不足。对应 NCR-F0015–F0017 | 普通样本、wrong 预期失败、PC/GPR 注入、MMIO 逐条分类、REF 与 DUT 身份错配拦截分开保存。共享库版本配对仍待证 |

<a id="micro"></a>
## 3. 15 个裸核微测试及 pboot 的可观测结果

[裸核 TB](../../../../tb_main.cpp) 第 38–43、211–252 行和 RTL 871–876 的判断只涉及 ebreak、超时和模型错误。下表是按程序计算的**候选逐例判据**。除另注外，偏移为 SRAM 0x0f000000 的字节偏移，默认读 64 位。检查必须证明每个期望写入实际发生，特别是值为 0 的状态，初始清零不算完成。统一要求正常、唯一、按时结束且无断言错误。对应 NCR-F0004。

| tests/ 下的文件与行号 | 需要核查的结果 | 覆盖限定或负例 |
|---|---|---|
| bug2_csr.S 12–26 | +0、+8 均为 0x12345678 | a0 本身保留非零，统一要求 a0=0 会误杀 |
| bug3_div.S 7–20 | +0、+8、+16、+24 为 -1、-5、-1、0 | a0=5。分别注入错误商与余数 |
| bug4_fencei.S 8–14 | +0 字节 0x42、+4 字节 0x4c | SRAM 单拍，不能证明脏缓存回写 |
| cache_data.S 10–35 | +0=A、+8=B、+16=+24=A+B | A=0x1122334455667788，B=0xaabbccdd，和为 0x1122334500224465。两条行相差 0x2000，按 RTL 1639–1648 同组异 tag |
| cache_region.S 15–55 | +0=A+B、+8=A、+16=B | 另证从 0x80001000 执行搬入的指令 |
| fencei_cache.S 11–33 | +0 为 0x12345678 | 观察回写、失效、从目标地址重新取指 |
| fencei_pipeline.S 22–48 | +0、+8、+16 的低 32 位为 0x11、0x22、0x5a5a | 程序只分支检查第二次结果。拒绝 0xbad 和超时 |
| inst_misaligned.S 16–74 | +8 为成功标记 S，+16 无失败标记 F，a0=0 | 失败分支也 ebreak。应见 3 次 cause0 和后续 ECALL，检查 mepc、mtval、rd |
| lduse_fwd.S 21–139 | +0=S | 失败分支停在自环，另核对错误累积值和超时 |
| mret_status.S 10–59 | +8=S、+16 无 F，a0=0 | 状态栈与 8 次 ECALL 返回。失败也 ebreak |
| partial_store.S 14–35 | +0=A、+8=0xdeadbeef | 第二次写的地址仍在同一行，见下方路径复核 |
| pmem_stress.S 13–54 | +0=0、+8=1024 | a0 无条件清零。主存启动须明确使用 ptest |
| psram_burst.S 12–68 | +0 错误数为 0 | 两段各 32 B，末段 [0x8003ffc0, 0x8003ffe0)，非 4 MiB 末行。CPU 回读不保证已发生外部写突发 |
| residual_mret.S 8–25 | +8=S、+16 无 F | mepc 用地址写入，a0 不作统一成功码 |
| shift_fwd.S 7–15 | +0、+8 的低 32 位为 0、0x8000 | 64 位移位结果 0x0000800000000000。头注中的 +4 和 0x80000000 有误 |
| 另计 pboot，boot/boot.S 10–34、boot/psram_memtest.S 8–124 | 搬运后从 0x0f001000 执行，+0 错误数为 0 | `PB_N=0` 可不访问即报零错，非 8 倍数的末轮 64 位写会越过指定字节区间。先限定正值、边界及完整访问次数 |

S 为 0x600d000000000001，F 为 0xbad0000000000000。只读核对现场 `build/assert_*.log` 的 13 个旧日志，第 5–8 行的 SRAM 摘要与表中相应用例一致，另两例 inst_misaligned、mret_status 在这个目录的该模式下无同名日志。此检查没有重新建立运行身份，也不否定 [F0003](../../code_correctness_review/crp-f0003/README.md) 另存的 15 例历史记录。

**部分写测试没有构造第二次冷写。** RTL 1995–2002、2030–2054、2150–2179 的 D-cache 在 fence.i 写回时清 dirty、保留 valid。首个 sd 冷写后，+8 的 sw 仍应命中同一 32 B 行。现场 `build/assert_partial_store.log:86–125` 只有一组该行的读填充和随后写回。若要覆盖非零旧行的部分写分配，应先预置内存或确证冲突驱逐，再见 WR_MISS → WR_RELOAD → WR_ALLOCATE，比较所有被掩码保护的字节，并经驱逐重读。故意把分配时未写字节置零须被检出。

**主存模式要隔离指令和数据。** Makefile 109–117 和 tb_main.cpp 177–181 把同一 .text 装到 0x80000000。`cache_data` 恰好写该处，建议用默认 flash 执行。需要 ptest 时用 `pmem_stress` 的 0x80200000 数据区，避免写回污染程序。

<a id="checkers"></a>
## 4. 监视器和形式化实际能证明什么

[assert/](../../../../assert/) 的 12 个源文件共 16 个 module、18 处 bind、58 处 `$error(`。按源位置计，`make assert` 关闭 3 处，`make assert-cache` 不关闭。实例数、可触发性质数和命中次数另计。以下按检查表达式审阅，未执行负例。

| 文件与行号 | 需要在后续验证中补证的部分 |
|---|---|
| div_zero_check.sv 6–34，mdu_pair_check.sv 11–89 | 商、余数作为观察量却声明为 output，且余数拿完成时的 dividend 比。旧 `build/obj_dirA2/Vysyx_22040750___024root__0.cpp:1486–1502` 可见生成比较逻辑，不能推断历史必败。建议改为显式只读并在请求时存操作数。捕获检查以 valid 已出现为前提，另需覆盖丢 done、丢 capture 及高半乘积 |
| cache_bypass_check.sv 18–72，axi_protocol_check.sv 10–66 | 前者误纳 SRAM/MROM，漏 PSRAM/SDRAM，且以当前请求和状态同拍比较。后者用 DUT 的 mmio_process 分类并固定 arlen=3/0，无法独立检出分类错误。与 RTL 1922、2125–2128、3273、3389–3391 对照，需按已接受地址和实际行宽建立独立预期 |
| dcache_write_check.sv 21–38，ex_mem_check.sv 22–44 | 8 位计数取全 1 时即报错，此拍即使收到 ack 也会报。需定义 255 次等待后应答的边界。EX_MEM 检查 load/store 放行条件与 wstatus，尚不能区分 AMO 中间读应答和最终交付 |
| hazard_forward_check.sv 24–75，pc_fetch_check.sv 17–33 | 非零、有效和漏匹配检查不能完全排除虚假匹配。如有效 EX 的非零 rd 与 rs1 不同却误置 match，前递又按误配选 EX，现有条件可全部不报。取指检查满槽和 IF_valid，未比较每个请求地址、内容和序号 |
| csr_hazard_check.sv 28–63，csr_intr_check.sv 16–43 | MEPC 选择及有效 WB 陷入、事件互斥、32 位 tval 零扩展与 MIE 清零。需扩展高 VA、异常优先级、权限和重复消费。不能将现有 32 位假定沿用到 Sv39 |
| axi_crossbar_check.sv 19–45，slave_crossbar_check.sv 21–53 | 读通道保持、地址及 owner 互斥、响应有 owner。未证明 owner 必得应答、返回事务身份和无饥饿。面向多在途须按端口和 ID 建账并检查最后一拍 |

[formal/](../../../../formal/) 的 div、axiburst、icache、pipeline 四个 .sby 均在第 2–3 行指定 bmc，深度分别为 100、35、20、12。无独立 cover 任务。详见 [NCR-F0010–F0014](../../npc_correctness_review/u1/FORMAL_REVIEW.md)。

- `props_div.sv:34–65` 仅约束 signed -5/0，unsigned cover 与假设冲突。`props_axiburst.sv:87–175` 固定单次读和两端 ready，未规定必完成、恰四拍与唯一 last。`props_icache.sv:24–30,81–84,146–179` 是 128 B 实例、256 B 地址窗，关闭 fence.i，固定 ARREADY。两者的 AR 背压前件均无法触发。
- `trim_rtl.py:14–63,68–117` 各有 50 个探针声明及赋值，`props_pipeline.sv:97–123` 有 50 个同名连接。其 82–90 行指令模型使用未驱动的 I_pc_ready 而 DUT 接常 1。269–311 行不比较 store 效果，首个 wb_new 跳过参考 PC、写使能与写值检查，也没有直接比 rd。相同 PC 和指令的连续有效事件被内容去重。22–25、330–336 行前 8 拍复位，即使深探 20 也容纳不了 20 次计数。先统一握手和退休事件，独立给出首个及连续退休、停顿、重定向、异常的可达轨迹，再报告有界检查。
- `build/vsrc_fm.v` 和四个 `formal/<任务>/src/vsrc_fm.v` 现场 SHA-256 均为 `bd939193e1b85acd94682fe7611b7d5717f14a237ee39c372e462a92187f505a`。它们仍是旧模型，缺后续 mtval 改动。当前验证要重新配对裁剪源、完整 RTL、属性、约束、工具和日志。

<a id="bus"></a>
## 5. AXI 和 SDRAM 路径

- `tb_main.cpp:73–89,94–108,170–184` 在 flash 模式把镜像写到 high 偏移 0x100000，分配仅 0x220000，却接纳到 0x200000 字节镜像。**首个超界长度为 0x120001**，按地址访问首个高区越界点为 0x30120000。未映射地址还会别名到 low[0]，SDRAM 未独立建模。对应 NCR-F0006，须先核 0x120000/0x120001、窗口头尾和未知地址拒绝。
- `tb_axiburst.cpp:19–59,83–100,144–237` 有三读四写。读在执行容量保护前写入 out，第九拍可越过调用方的 8 元素数组。短返回后仍可能比较未初始化元素。mock 从端的 1 MiB 范围缺少索引保护，写入只处理同拍 AW 和 W 握手。对应 NCR-F0007，正常七例外补早 last、迟 last、过长、缺拍、分离 AW/W 与未知地址。
- [SDRAM 控制器回归](../../../../sdram/README.md) 的 `run.sh:7–17` 仅选入控制器和颗粒模型。`tb_sdram_ctrl.sv:45,119–129` 的 RREADY 常高，采到一拍后又等一个沿并进入下一循环再次等沿，连续两次有效交付时有漏采风险。`:189–197` 的 E 首次读结果被第二次读覆盖后才比较，首轮错误、次轮正确可漏报。B/C 逐拍同值也无法区分部分错序。超时和失败均用普通 finish。对应 NCR-F0005/F0009，须分别补逐拍记账、第一轮故意错值、错误退出和宽拆桥前后独立检查。

## 6. 建议的验收顺序

1. 在隔离证据目录冻结源清单、状态、每例成功条件和返回码。先让错误样本被拒，再逐一跑同版正常样本。功能通过、性能计数有效、工具终态三个结论分别出具。
2. 按下一项真正使用的能力补采证据。单核重点检查首退休、重复 PC、异常与不可撤销写。扩为多发射后，以 hart、单调序号、周期、槽位标识事件，覆盖同拍双写、较老异常压制年轻提交和回滚后重发。
3. 多核在每 hart 的架构流之外单列共享内存记录，跟踪请求、响应、失效、写入可见点和原子保留。用共享行冲突、并发原子、不同步读写与屏障对照检查协议不变量和允许结果，保存初始内存、仲裁序列、随机种子及最早分歧窗口。

以上均为建议的用户实施/验证入口，不改变已有业务停点和人工分工。
