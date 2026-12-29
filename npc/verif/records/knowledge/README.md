# records/knowledge —— 经验性归档（案例复盘 / 方法论 / 性能分析）

> 可复用的"怎么做/为什么"：独立成篇的经验文档 + 指向过程文档中方法论章节的**经验地图（按阶段排序）**。
> 过程时间线见 [`../process/README.md`](../process/README.md)；入口总览见
> [`../../docs/PROJECT_OVERVIEW.md`](../../docs/PROJECT_OVERVIEW.md)。
> **状态图例**：✅ 有效 ｜ ⚠️ 部分结论已被取代（保留工具/方法价值，见对应权威文档）｜ 📦 跨平台旧案

## 1. B3 性能链（按阶段）

| 文件 | 阶段 | 主题 | 要点 | 状态 |
|---|---|---|---|---|
| `B3_STAGE2_PERF_ANALYSIS.md` | 阶段2 | 性能剖析 + Amdahl 瓶颈分析（microbench test） | **计数器手册 + PERF-CHECK 自检**（decode==retire==exu、cat_sum==decode、deliver−decode≈bubble）+ P4 修法（按请求拍计数替代 held-valid 按拍）。可信旧结论：dcache 读缺失 3.21%/写 15.47%、SRAM 端到端≈9cyc | ⚠️ 旧 IPC/延迟数字已被阶段5/7 校准口径取代（`../process/B3_STAGE5_PERF.md`、`B3_STAGE7_RECALIB_PERF.md`） |
| `B3_CACHESIM_ANALYSIS.md` | 阶段3 | cachesim 参数化 DSE（8KB/整颗 SRAM 约束） | 工具 `npc/verif/cachesim/`（C++）、trace 导出（`CACHESIM_TRACE`）、未校准 `RegionCost` 初值；瓶颈在固定 MMIO（UART printf）与单次缺失代价 | ⚠️ 旧结论"几何最优仅 +3.5%、几何非瓶颈"已被 E1 校准推翻（16B 块 −13.2%，见 `../process/B3_STAGE8_PE_CACHESIM_DIFF.md`）；保留工具约束与旧模型记录 |
| `APB_PSRAM_HANDSHAKE_DEBUG.md` | 阶段4 | 控制器 IP 状态机握手调试（E1c/E1d 暴露的重触发 bug） | 从机状态机只在「新请求握手上升沿」触发、不能拿持续电平当事件；两种失效（回 IDLE 重读、组合触发器 mr_rd 洪水）+ 检测法（trigger/done 1:1、写→读一致性小模型）+ 修复范式（prev 构造 new_access 单脉冲 + stb=penable） | ✅ |
| `SDRAM_AXI_BURST_DEBUG.md` | P-D | SDRAM AXI 突发链"伏击双 bug"案例复盘 | ①跨级对账同窗口/同口径/握手沿采样（"写拍 4160 vs 986"为探针窗口假象）；②颗粒模型读输出必须支持背靠背（CAS 流水线，RD_DELAY=2）；③64→32 宽拆 FIXED 必须改 INCR；④脱离 SoC 最小复现 + pin 级打印 + 状态扫描 VCD + 固定回归 TB | ✅（过程数据以 `../process/B3_STAGE8_PD_DEBUG.md` §7 为准） |
| `MEM_PIPELINE_OPT.md` | 阶段I 时点 | 访存流水线性能分析与优化方向 | 架构分析/瓶颈定位/浪费点 W1–W10/优化方向 A1–A5、M1–M6——支撑"NEMU+NPC 双端 Linux + 持续性能优化"的方法底座 | ⚠️ §1 架构现状（SDRAM 在 APB、axiburst 含 SDRAM）已被 P-D 的 AXI4SDRAM+bus 直连更新（见 `B3_STAGE8_PD_DEBUG.md`）；浪费点/方法仍有效 |

## 2. 工具入门（可独立于阶段查阅）

| 文件 | 主题 | 要点 | 状态 |
|---|---|---|---|
| `FORMAL_VERIFICATION_NPC.md` | 形式化验证入门（SymbiYosys+Yosys+SMT/sby+z3/btormc） | assume/assert/cover 三角色、bmc/cover 两模式、depth/mode/solver 参数、REF-vs-DUT 等价思想、完整编译链、五大坑 + div/axiburst/icache 三案例（§10 含选型对比） | ✅ |
| `SYNTHESIS_STA_NPC.md` | 逻辑综合与 STA 入门（yosys+ABC+iEDA/yosys-sta） | 面积/频率来源、gen_synth_rtl.py→make syn sta 全流程逐参数、yosys.tcl 白话、平坦 vs 层级、八大坑（**库不可比**/SRAM 黑盒/端口名等）、面积优化手法总览 | ✅ 数字速查以过程记录为准（`../process/B3_STAGE8_AREA_N45.md`、`B3_STAGE8_PA_A1.md`：A1 后 **118,805.71μm² / 426MHz**） |

## 3. 工程方法

2026-12-29 · [单宽热循环与取指供给](../process/ooo-p4/README.md#ipc)。相同循环入口之间取完整窗口，保留回跳及空拍，用 AXI 轨迹排除回填影响。按每拍接收量和请求间隔检查供给上限，另用依赖链和限宽对照区分瓶颈。

2026-12-24 · [Linux 中断重入与串口交互](../process/ooo-p3/linux/README.md#timer)。用比较值生效时刻、陷入恢复 PC 和退休进度识别定时中断占满执行时间。分别核对主机送入、客体读到的字节、终端回显与命令执行结果。

2026-12-24 · [取指同步与固件交接](../process/ooo-p3/platform/README.md#fence)用同一地址的两次执行、外部 RAM 写回和 Sv39 零物理页映射检查 FENCE.I。结合固件传参、比较器、陷入和恢复 PC 验证定时服务。

2026-12-24 · [Sv39 页表访问与原子别名](../process/ooo-p3/sv39/README.md#alias)分别核对页表读写、指令访存和脏行写回。验证地址别名时只改变 SC 的地址寄存器，核对两条页表路径、最终物理地址和写入次数。

2026-12-24 · [陷入与中断检查](../process/ooo-p3/priv/README.md#interrupts)区分无设备对拍和 CLINT 电平测试。核对中断恢复 PC、进入和返回的首条指令，以及 AMO 等待期间的读写和退休顺序。

2026-12-24 · [原子操作的访存检查](../process/ooo-p3/README.md#atomic-events)按指令区分缓存接受、读写完成、单次退休和外部写回。失败 SC 也要查权限，AMO 的中间读响应不能放行退休。

2026-12-24 · [裸核对拍与断点预取](../process/ooo-p2/README.md#联调发现)记录零地址预取抢占共享读通道的复现和隔离方法。核对 CPU 访存与物理脏行写回时，分开记录程序序事件和总线握手。

2026-12-24 · [新核验证与除法器优化](../process/ooo-p1/README.md)给出区分完成与退休、用错误注入检验签名、按相同 ROB 深度比较周期和映射结果的方法。

| 文件 | 主题 | 要点 | 状态 |
|---|---|---|---|
| `CPU_STD_MODELS.md` | CPU 标准设计范式与实例（P1 弹性寄存器/P2 多周期握手/P3 请求响应解耦/P4 仲裁所有权/P5 事件悬挂） | 范式统一式与判据 + 本设计范例（dnpc pending、S1.5 AX/X、OPT-19 AW/W 等）+ 候选"现状→偏差→结论"对照 + **全流程落地记录**（S1~S7+B1，8 commit，新增 8 监视器 48 条 bind 断言） | ✅ 任务完成（2026-09-23） |
| `LONG_SIM_PROC_MGMT.md` | 长仿真进程管理与安全终止（P-G/P-E 长跑经验） | `pkill -f <pattern>` 会自杀（匹配 shell 自身）→ 用 `pgrep/pkill -x` 或 `pkill -f '[y]syx...'`；长跑 `setsid` 脱离进程组；前置保险：`SIM_END`、总线看门狗、探针 cap、**启动前查镜像大小**（linker 错→GB 级镜像空转） | ✅ |

## 4. 跨平台旧案

| 文件 | 主题 | 要点 | 状态 |
|---|---|---|---|
| `rtthread-stackoverflow-debug.md` | RT-Thread 栈溢出（NEMU 平台，2026-08-19） | 现象→定位→验证→修复完整链路；根因=main 线程栈溢出破坏对象链表（klib printf 2048 缓冲），非 NEMU bug | 📦 与 `../process/STAGE_F_RTTHREAD_PROMPT.md` 起的 NPC/PSRAM 线无关 |

## 5. 经验地图（指向过程文档中的方法论章节，按阶段排序）

> 过程文档以时间线为主，其方法/教训章节可直接按下表定位查阅，无需通读全文。

| 主题 | 出处 | 一句话要点 |
|---|---|---|
| cache 掩码/时序/PSRAM/SRAM wmask 等硬件经验 | `../../docs/DEBUG_WORKFLOW.md` §3 | 活跃文档，硬件坑汇总（现行参考） |
| 计数器正确性：held-valid 按拍污染 vs 按请求拍 | `B3_STAGE2_PERF_ANALYSIS.md` 附录 A/D + §1 | `O_cpu_rvalid` 可保持多拍 → 按拍计数被放大 ~9×；改为"请求拍 + FSM 有边界计时"；PERF-CHECK 是运行时判据 |
| 动态指令数不是跨配置不变量（时变轮询归因法） | `../process/B3_STAGE7_RECALIB_PERF.md` §2.1 | 外设轮询（UART LSR）次数随 CPU/外设相对速度变化：retire 差=每轮询迭代指令数×轮询次数差；跨配置只比 IPC/cycles |
| 提频收益 vs 访存等待的 Amdahl 饱和模型 | `../process/B3_STAGE7_RECALIB_PERF.md` §4 | r=f_CPU/f_APB 下 T(α)=U/α+M·α，吞吐天花板 1/(1−p_mem)；p_mem>0.5 时先降访存占比再提频 |
| 跨配置比较必须声明时间口径（PERF 总周期 ≠ 程序窗口） | `../process/B3_STAGE8_PC_AMAT_LAYOUT.md` §1/§5 | `PERF[final] cycles` 含 boot；`.text` 搬 SDRAM 场景纯 kernel −31% 但端到端 +24.8% → 结论必须两口径并列 |
| 「逐行译码写」generate 模式的面积陷阱 | `../process/B3_STAGE8_AREA_N45.md` §4.1 | `generate for(i) assign hit[i]=(i==idx)` 让工具复制 N 份比较器；应改直接索引写/共享译码器；同族：FF 寄存器堆索引读 mux 树 |
| 全链路逐环验证 / 哨兵法 / 双实现对照归因 | `../process/ONSCRIPTER_NAVY_NATIVE_DEBUG.md` §8 | 各环一次性采样打印快速二分；写后回读区分"写失败"与"写后被覆盖"；参考实现 vs 目标实现对照是最可靠归因手段 |
| fb 转储分界判据 / "透明窗口"逻辑锁 | `../process/ONSCRIPTER_NAVY_NATIVE_DEBUG.md` §9.2 | `cp /proc/<pid>/fd/<memfd:fb>` 做像素统计是"游戏→fb"与"fb→屏"的分界判据；不透明帧缓冲与"透出桌面"逻辑不相容 |
| 静态符号表 ≠ 动态导出 | `../process/ONSCRIPTER_NAVY_NATIVE_DEBUG.md` §9.5 | `nm`（.symtab）的 GLOBAL 符号对动态链接器不可见；劫持类结论必须 `nm -D`/`LD_DEBUG=bindings` 实证 |
| 双侧对照打印验证自研层语义 | `../process/ONSCRIPTER_FIX_PLAN.md` 阶段 B | 自研库是否"语义合规"：与参考实现同打印点跑同样本对齐调用序列 |
| 差分调试锁定"被替换层" | `../process/ONSCRIPTER_FIX_PLAN.md`（用户裁决） | 两世界唯一差异层=被替换层，应优先锁定；复用层测出问题既不可修也解释不了参考侧正常 |
| NEMU MMU 断言的定位法 | `../process/ONSCRIPTER_RISCV_NEMU_PORT.md` §2 | 断言前打印 pc/ra/vaddr/satp → addr2line 落到源码行 → 反推调用链 |
| 控制通路标准范式落地（P1~P5）与等价性铁律/断言纪律 | `../process/RTL_STD_MODELS_FINAL.md` §3 | 范式让位于承载性行为（单拍握手对 posedge 采样不可见）；逐格真值表核对；跨拍断言组合信号同沿延迟采样；检查非侵入（bind 监视器） |
| Kconfig 修改静默失效 | `../process/ONSCRIPTER_RISCV_NEMU_PORT.md` §3 | 直接 sed `.config` 不触发 `autoconf.h` 重生成，须 `conf --syncconfig Kconfig` |
| 晚到判断从串行CSR准备改为并行候选、最终选择 | [F0003时序技巧与路径图](../process/code_correctness_review/crp-f0003/README.md#timing-technique-20261019) | 按指令类别提前读/前递mtvec，错位只控制最终next-PC选择；同时消除地址和读覆盖两条晚到依赖，保持前递/有效提交，完整FF→FF看icache终点；同配方399→356→420MHz估算 |
| 解释器性能：区分host热点与guest负载 | [NEMU/nanos实测](../process/code_correctness_review/crp-f0016/README.md#performance-result-20261019) | 固定guest指令+wall/CPU、低开销host PC与(satp,pc)采样；后台忙循环/OPL合成/逐像素写入叠加无TLB翻译成本；dummy音频不省guest合成，纹理提交次数不等于完整帧FPS |
| 宿主访存优化：复用同次访问已验证结果 | [NEMU优化/实测](../process/code_correctness_review/host-perf-20261019/README.md#performance-result) | 保留hooks/MTRACE/MMIO与跨页预检，仅消除同次访问重复工作；不用翻译缓存改变PTE立即可见性。固定CPU交错before/after提升14–15%，用真实消费者验证保持语义 |

## 2026-12-12 经验地图补充

- [如何识别过期的 REF 和 NPC 宿主](../process/system_review_20261212/simulator/README.md#elf-pair)给出哈希、符号、调用点和复验条件。
- [同一日志中的命中次数、半周期与处理器周期](../process/system_review_20261212/verification/README.md#rvcycles)及[缓存模型和 STA 复核](../process/system_review_20261212/performance/README.md)说明如何划分采样窗口、校准范围和配置身份。
- [多核验证路线](../process/system_review_20261212/roadmap/README.md)区分退休、访存可见和一致性事件。
- [脏行回写和非法末拍反例](../process/system_followup_20261212/core/README.md)将总线时序、独立断言与负控对应。[SDRAM 探针对账](../process/system_followup_20261212/perf/README.md)同时检查主端行、从端逐拍和地址窗口。
- [API 与调用端复核](../process/system_followup_20261212/ons/README.md)用源码重编结果验证用户事件边界，另见[裸命令与路径查找](../process/system_followup_20261212/navy/README.md)。
- [RT 引导单变量对照](../process/system_regression_20261212/compare/README.md)用同一镜像、两种延迟和总线握手记录定位无效 RLAST 引发的重复回写。
- [VGA 逐点复核](../process/system_regression_20261212/nvboard/README.md)将管脚输出、接收器计数与离屏帧区分，复现复位采样造成的十像素偏移。


## NPC 缺陷复盘索引

[历史缺陷、修复与已排除项](npc-defects/README.md)沿用 [NPC §3](../../../README.md#3-历史缺陷与修复) 编号。[验证策略与证据限制](../../docs/verification-strategy/README.md)保留原 §5 口径。
