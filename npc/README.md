# npc — 自研 RISC-V64 处理器

> **2026-12-12 现有系统修复** · [本次补改、原因及复测](verif/records/process/system_followup_20261212/README.md) · [原回归发现的反例](verif/records/process/system_regression_20261212/README.md) · [首批修改与实验](verif/records/process/system_repairs_20261212/README.md)。本批修复已确认并提交，见[提交回执](verif/records/process/README.md#system-repair-commit-20261212)。Linux M2-P1 保持设计讨论停点。

> **当前主线（2026-10-21）**：CRP既有批准范围已确认并[关闭提交65edf6c](verif/records/process/code_correctness_review/repair-status/final-20261021/README.md#closure-20261021)；109修复验收通过、6延期/Partial、2能力移交、2无需实施闭合，原未测限制保留。用户要求回到Linux启动主线；M1已交接，[M2计划v0.2](verif/docs/LINUX_M2_PLAN.md)已获用户确认，P1已Start / Active（设计讨论）。唯一下一入口见[TASK_QUEUE / Linux Next](../.agent/TASK_QUEUE.md#linux-next)；下方各日期的CCR/CRP状态保留历史截面。

> **2026-12-12 静态核对**：[全项目审阅](verif/records/process/system_review_20261212/README.md) · [核心与异常反例](verif/records/process/system_review_20261212/core/README.md) · [缓存、互连与地址边界](verif/records/process/system_review_20261212/fabric/README.md) · [多核超标量乱序候选路线](verif/records/process/system_review_20261212/roadmap/README.md)。本轮未重跑仿真、形式化或 STA，路线不改变 M2-P1 停点。

`npc` 是“一生一芯”工程中的**单核、单发射、顺序执行 RV64 五级流水处理器**。
[核 RTL](vsrc/ysyx_22040750.v) 共 33 个模块，核通过自定义握手接口连接 I/D Cache（各 4 KiB、32 B 行、2 路），
以 AXI4 主接口接入 Chisel 生成的 `ysyxSoCFull`，访问 Flash、PSRAM、SRAM、SDRAM 和外设。
全系统仿真可选用 NEMU 参考模型对拍，比较范围见 §4.1。

- CPU 模块名 / 学号 ID：`ysyx_22040750`
- 指令集与权限：RV64IM 整数通路，M 扩展为多周期实现，已有部分 CSR、定时中断及 `fence.i` 路径。当前执行在 M 态，PC 和核对外地址为 32 位。S/U、Sv39 和完整异常仍是后续目标。
- Linux主线：M1 NEMU/REF已交接；[M2 A扩展六Phase计划](verif/docs/LINUX_M2_PLAN.md) v0.2已确认，P1设计讨论已开始（2026-10-21），人工RTL/验证、AI设计审查，NPC A实现尚未开始。
- 复位 PC：Flash 模式 `0x2FFFFFFC`（首取 `0x30000000`）；主存模式（`NPC_PMEM_BOOT`）`0x7FFFFFFC`（首取 `0x80000000`）
- 访存模型：AXI4（核内 64 位数据总线；cacheable 32B 突发 / MMIO 单拍）
- 常用开关：编译期 `DIFF/WAVE/WITH_TRACE/WITH_SDL`，运行期 `WAVE_ON`。延迟校准用 `PERF=1`，比例选项见 §4.1。
- AM 构建由 `BOOT_MODE/HEAP_SIZE` 选择布局与堆，见 [npc.mk](../abstract-machine/scripts/platform/npc.mk)。`CACHESIM_TRACE`、`RETIRE_TRACE` 和 `PERF_CTR_TRACE` 分别指定取指及数据请求、有效 WB 事件和计数器 CSV 的输出路径。

---

## 1. 目录结构

独立CCR：[P10最终报告](verif/records/process/code_correctness_review/FINAL_REPORT.md) **Completed（按用户两缺源验收豁免闭合）**；12,663/12,665身份按声明深度已审，2项缺源仍未审，未解释差集0。119项为审阅时问题总数（H13/M79/L27、5CQ）；当前修复状态见页首 CRP 导航；[最终问题](verif/records/process/code_correctness_review/FINAL_FINDINGS.md)、[覆盖](verif/records/process/code_correctness_review/COVERAGE.md)、[证据](verif/records/process/code_correctness_review/EVIDENCE_INDEX.md)、[修复/回归建议](verif/records/process/code_correctness_review/REPAIR_AND_REGRESSION.md)。[P10收尾/提交回执](verif/records/process/code_correctness_review/P10.md#p10-final-approval-20261017)记录的是当时的只读审阅，后续修复范围以[关闭台账](verif/records/process/code_correctness_review/repair-status/README.md)为准。


```
npc/
├── vsrc/                    # RTL 源码
│   └── ysyx_22040750.v      # 处理器核：全部 33 个 module（五级流水 + 参数化 I/D Cache + AXI）
├── verif/                   # 验证环境与文档（结构与功能见 verif/README.md）
│   ├── README.md            # verif 目录结构/文件功能总索引（代码 + 文档区）
│   ├── docs/                # 活跃文档：PROJECT_OVERVIEW(入口)/DEBUG_WORKFLOW/RUN_GUIDE/VERIF_TESTS/
│   │                        #   WORKFLOW_POLICY/RISCV_TESTS_PLAN/ARCH_OPT_BACKLOG(+arch_opt/)
│   │                        #   + 历史阶段计划 B3_PLAN·STAGE_B3_CACHE_PERF·B4_PLAN·B4_Q7_PLAN
│   ├── records/             # 归档区：process/(按推进顺序的过程日志) + knowledge/(经验复盘)，见其 README
│   ├── Makefile             # 裸核微验证：all/run/fst/assert/assert-cache/formal/ptest/pboot/bins
│   ├── tb_main.cpp          # 裸核 AXI4 从端模型 + 时钟/复位，检测错误与超时，未统一检查用例签名
│   ├── tb_axiburst.cpp      # axiburst 专用 tb（配合 formal/axiburst.sby）
│   ├── tests/               # 汇编微测试 15 例：bug2_csr/bug3_div/bug4_fencei/cache_data/cache_region/
│   │                        #   fencei_cache/fencei_pipeline/lduse_fwd/partial_store/pmem_stress/
│   │                        #   psram_burst/residual_mret/mret_status/inst_misaligned/shift_fwd
│   ├── assert/              # 12 个 .sv，源码共 62 处 $error，编译配置与覆盖限制见 §5
│   ├── formal/              # SymbiYosys 有界检查：div.sby(z3,100)/axiburst.sby(z3,35)/
│   │                        #   icache.sby(boolector,20)/pipeline.sby(boolector,12，历史另测 20)
│   │                        #   + props_*.sv + trim_rtl.py（props_dcache.sv 为残留：dcache.sby 已移除）
│   ├── perf/                # 性能/看门狗探针 10 个（perf_counters/dcache_stats/icache_stats/apbdly_check/
│   │                        #   axidly_check/axiwatch/sdramprobe/sdramcore_probe/pmem_probe/dcache_axi_probe）
│   │                        #   + 分析脚本 7 个（amat_report/trace_locality/trace_compress/ctr_trace_plot/
│   │                        #   branchsim/b4_quant_eval/store_path_analysis）
│   ├── cachesim/            # 参数化 cache 模拟器（C++，读 CACHESIM_TRACE 做 DSE 与 RTL 对账）
│   ├── sdram/               # 直接驱动 32 位 SDRAM 控制器的 7 例 TB，未经过 axi64to32
│   ├── sta/                 # 综合/STA：gen_synth_rtl.py + yosys-sta 结果（result*/）+ probe/ 部件探针
│   ├── linux/               # dtb、initramfs 与 NEMU 启动入口，NPC Linux 启动待实现
│   └── boot/                # 裸机探针启动代码：boot.S / psram_memtest.S
├── scripts/                 # menuconfig.py（生成 .npc_config）；linker-soc.ld/linker-sram.ld 为本地文件（未入库）
├── csrc/                    # C++ 仿真侧
│   ├── soctest.cpp          # Verilator 主循环（波形/复位/时钟/difftest）
│   ├── trace.cpp            # DPI 落点：CACHESIM_TRACE（访存 trace）/ PERF_CTR_TRACE（计数器 CSV）
│   └── util/                # difftest、probe(DPI)、memory(映像装载)
├── ysyxSoC/                 # Chisel 生成的 SoC（ysyxSoCFull + perip）：
│   │                        #   perip/amba/{apb_delayer,axi4_delayer,axi64to32}.v；
│   │                        #   perip/sdram/{sdram.v,sdram_top_axi.v,sdram_top_apb.v}
├── test_prog/               # 本地 SoC 冒烟/探针程序及 makefile，根仓库未跟踪
├── constr/ysyxSoCFull.nxdc  # NVBoard 引脚绑定（WITH_SDL=y）
├── build/                   # Verilator 仿真二进制与默认 VCD 路径，三个波形开关见 §4.1
├── soc.gtkw                 # 全系统波形视图（GTKWave）
├── Makefile                 # 全系统构建/运行（DIFF/WAVE/WITH_TRACE/WITH_SDL/PERF 等）
├── .npc_config              # menuconfig 持久化配置（BOOT_MODE/HEAP_SIZE/DIFF/...）
└── (mill/playground/build.sc 为 Chisel 工程模板残留，可忽略)
```

## 2. RTL 架构

```
ysyx_22040750 (vsrc/ysyx_22040750.v)
├── cpu_core_e        (IF_ID/ID_EX/EX_MEM/MEM_WB 共享 pipe_ctrl_slice)
│   ├── pc_e / npc_e      # PC 寄存器与下一条 PC 计算(snpc/jal/jalr/csr/fence.i)
│   ├── stall_unit_e      # 停顿控制(load-use、多周期M/D、中断冲刷)
│   ├── forward_unit_e    # 数据前递(EX/MEM/WB -> ID)
│   ├── csr_foward_e      # CSR 前递
│   ├── decoder_e         # 译码(imm/控制字/dnpc_sel/csr 操作)
│   ├── alu_e             # ALU 顶层
│   │   ├── gpr_alu_e     # 整数运算 + booth_mul_serial(串行乘) + radix2_div(基2除)
│   │   └── csr_alu_e     # CSR 值运算(direct/set/clr)
│   ├── gpr_e             # 寄存器堆(32×64)
│   ├── mem_ld_e/mem_sd_e # 访存字节对齐/符号扩展
│   ├── csr_e             # CSRs(mstatus/mie/mtvec/mepc/mcause/mtval/mip/satp) + 定时中断
│   └── timerintr_e       # 在途陷入和禁中断 CSR 写抑制定时中断
├── cache_e            (# icache/dcache 与 AXI crossbar)
│   ├── icache_e       # 指令缓存(2路组相联 4KB/32B)
│   ├── dcache_e       # 数据缓存(同上, 支持写回)
│   └── crossbar_e     # AXI 读通道(AR/R)双主仲裁
├── slave_crossbar_e   # 地址分流：CLINT、本地突发拆分器、外部总线
├── sram0…sram7        # I/D Cache 行存储
└── clint_e            # CLINT(mtime/mtimecmp -> mtip 定时中断)
```

- **流水线**：经典 IF/ID/EX/MEM/WB 五级；`IF_ID/ID_EX/EX_MEM/MEM_WB` 流水寄存器带 valid/allowin
  握手。load-use 在 EX/MEM 相关期间阻塞，WB 可前递，等待长度还受存储响应影响。乘除法**多周期**执行并由
  `alu_out_valid` 反压流水。
- **访存**：cpu_core 以握手接口（`pc/mem_addr/rvalid/...`）连缓存；缓存内部转 AXI4。I 缓存只用
  AR/R 通道，D 缓存同时用 AW/W/B（写响应）通道；读通道经 `axi_crossbar` 仲裁后上总线。
- **异常/中断**：ECALL、EBREAK、定时中断及已实现的指令目标错位（cause 0）走陷入路径，MRET 返回。仿真仅在非气泡有效 WB 命中 EBREAK 且原因为 3 时退出。见[中断和自修改代码复测](verif/records/process/system_repairs_20261212/core/README.md)。CLINT 支持 mtime、mtimecmp 的 64 位访问与高低 32 位访问。未映射地址响应仍待定义。[分字读写与 MEPC 验证](verif/records/process/system_followup_20261212/core/README.md)。
- **Cache（B3）**：`icachectrl`/`dcachectrl` 的**行位宽与几何已参数化**（`WAY_W/WAY_LANES/LANE_W`，
  E4.1）。默认配置仍固定 2 路、替换逻辑及顶层 SRAM 组织，控制器的缓存突发长度按 `WAY_LANES-1` 计算。修改几何时须核对顶层和总线伙伴，见 `verif/docs/STAGE_B3_CACHE_PERF.md` §2。
- **SoC 侧**：`ysyxSoC/soc/SoC.scala` 直接实例化 `AXI4SDRAM`。本地两份 Scala 声明已校正为 128 MiB，现有控制器和双 rank 模型按 128 MiB 组织，生成顶层的路由还宽于此范围。不同地址层次见[互连审阅](verif/records/process/system_review_20261212/fabric/README.md)。
  `perip/amba/apb_delayer.v`（APB 延迟校准，由 `PERF_DELAY` 门控）、`axi4_delayer.v`
  （AXI 延迟校准）、`axi64to32.v`（64→32，宽拍拆分时强制 INCR）；颗粒模型
  `perip/sdram/sdram.v` 读输出为 CAS 流水线（支持背靠背读；P-D 双根因见 records）。

## 3. 历史缺陷与修复

> §3.1–3.3 为早期定向修复，§3.5–3.6 为 2026 年 10 月增量。历史通过数只对应当时的模型、用例和判据，证据使用限制见 §5。下文 RTL 行号按 `65edf6c` 核对。

### 3.1 【已修复】Level-I/D Cache 曾被完全旁路，恒走 MMIO 单拍

- **根因**：`dcachectrl` 与 `icachectrl` 中 `mmio_flag` 曾被无条件置真（早期
  `assign mmio_flag = (I_cpu_rd_req || I_cpu_wr_req);` 等），FSM 内 `if(mmio_flag) → MMIO_*`
  先于 `rd_hit/rd_miss/wr_*` 判定，命中/缺失分支**结构上不可达**。
- **证据（当时）**：全系统波形 `cache_e.icache_e.current_state` 全程仅出现
  `IDLE/MMIO_AR/MMIO_RD`；`dcache` 仅出现 `IDLE/MMIO_AR/MMIO_AW/MMIO_RD/MMIO_WR`。
- **影响（当时）**：取指/访存退化为总线单拍，cache/tag/写回/fence.i 全为死电路，IPC 极低。
- **修复**：`mmio_flag` 恢复为**按地址区间判定**（`ysyx_22040750.v:2125–2128、3389–3391`），可缓存区 =
  PSRAM `[0x80000000,0x80400000)` + flash `[0x30000000,0x40000000)` + SDRAM
  `[0xa0000000,0xa8000000)`，其余走未缓存单拍。此处为缓存分类，实际 Flash 后备容量为 16 MiB，不能按可缓存区大小分配。
  同期补齐 SRAM 存储（`ysyx_22040750_sram_behav`×8）和 fence.i 脏行回写、I-cache 失效路径。跳转到修改后的代码与[直接顺序执行被修改的下一条](verif/records/process/system_review_20261212/core/README.md#fence-next)需要分别验证。
- **验证**：`cache_data`/`cache_region`/`fencei_cache`/`partial_store`/`pmem_stress`/`psram_burst`
  曾用于定向回归。历史 `assert-cache` 结果受 [NCR-F0013](verif/records/process/npc_correctness_review/FINDINGS.md) 的地址分类问题限制。

### 3.2 【已修复】CSR 读写冒险：连续同址 CSR 操作会读到旧值并写坏 CSR

- **根因**：早期 `csr_foward` 只取译码时快照 `ID_EX_csr`（旧值），而非更新后的在飞值。
- **证据（当时）**（`bug2_csr.S`）：`csrw mepc,0x12345678` 后紧跟 `csrr t1,mepc` 得 `t1=0`；
  且该 `csrr` 用旧值把 `mepc` 从 `0x12345678` 改回 0。
- **修复**：新增 `ysyx_22040750_csr_foward`（`ysyx_22040750.v:1438–1468`），按
  `I_csr_wen_EX/MEM/WB` 门控，按 EX→MEM→WB→ID 的顺序选择同址值。[MIP 与零源纯读](verif/records/process/system_repairs_20261212/core/README.md)另有定向实验，旁路仅采信真实 CSR 写。
- **验证**：`bug2_csr` 微测试 + `csr_hazard_check.sv` 断言均 PASS。

### 3.3 【已修复】有符号除零（负被除数）商错误

- **根因**：早期 `radix2_div` 除零时 `current_q=1`、`abs_quotient` 填全 1，负被除数经
  `q_flag` 取反得商 `+1`，而 RV64 规范要求 `DIV x,neg,/0 = -1(全F)`。
- **证据（当时）**（`bug3_div.S`）：`div a2,-5,0` → `0x1`（规范 `-1`）；`rem a3,-5,0` → `-5`。
- **修复**：新增 `div_zero` 寄存器（`ysyx_22040750.v:4119–4126`），
  `quotient = div_zero ? {64{1'b1}} : ...`（`:4170`，被除数符号无关，覆盖负被除数），
  余数保持被除数。
- **验证**：`bug3_div` 微测试 + `div_zero_check.sv` 断言 + `formal/div.sby` 历史通过。后者仅对固定向量 -5/0 做深度 100 的有界检查。

### 3.4 曾被怀疑、经实验排除的项（避免误判）

- `sltw` 符号扩展问题：`sltw` 并非 RV64I 合法指令（不存在 word 类有符号比较），gcc 直接拒绝
  汇编，ALU 的 slt 路径只作用于 64 位 → 不成立。
- `EX_MEM_reg.mem_rd_en` 时序上的"多余读"：实测 `mem_rd_en` 在请求拍（IDLE 且 `mem_ready=1`）
  即经 `rd_handshake` 清零，数据返回前早已复位，load→store 事务日志中无多余 AR → 不成立。

<a id="csr-mret-mpp-20261018"></a>
### 3.5 MRET / trap 的 MPP 状态更新（2026-10-18）

F0046恢复时发现：DUT的MRET保留MPP，REF清MPP，随后读mstatus使difftest失败。已修复MRET清MPP、恢复MIE/置MPIE，并在旧MPP非M时清MPRV；当前M态trap保存MPP=M，保证连续trap/return一致。
这是[F0046的DUT依赖修复](verif/records/process/code_correctness_review/crp-f0046-f0048-f0050/README.md#dut-repair-20261018)，未找到对应的独立既有缺陷编号；与bug2_csr、residual_mret的前递根因不同。新增mret_status微测试覆盖，原反例及8次trap/return均通过SoC difftest。
本次只补状态字段更新，未实现低特权执行/权限检查，不代表M3或Linux启动能力完成；原三项缺陷的编号与历史验收不变。

### 3.6 指令目标对齐异常（F0003，2026-10-19）

无C/IALIGN32时，JAL/JALR及taken branch的错位目标通过原ecall的csr_intr/mtvec重定向、三段流水载荷和WB有效提交链路报告cause0/原PC/mtval，抑制故障指令的链接寄存器写回。新增mtval(0x343)，ecall/ebreak/timer的tval置0；not-taken分支不触发该异常。译码按控制转移指令类别提前读/前递mtvec，不等待错位/分支结果；错位只控制最终目标选择，仍支持在飞mtvec写入前递。

仅补当前M态/32位PC地址域的最小闭环，不代表完整M3特权/委托或数据异常能力。并行准备优化后，同配方STA估算420.232MHz（原版399.074MHz），仍未达500MHz，详见记录。`inst_misaligned.S`保留精简回归；完整双端/流水/真实消费者及模型身份见[F0003记录](verif/records/process/code_correctness_review/crp-f0003/README.md#parallel-mtvec-result-20261019)。

## 4. 仿真执行方法

以下命令均从工作区根目录执行。全系统构建需要本地 SoC 生成物、Verilator、C++ 工具链和 `llvm-config`，Makefile 另指定 LLVM 12 头文件目录。编译客体需要 `riscv64-linux-gnu-*` 和相应链接脚本。启用 DIFF 前需核对 REF 动态库的来源、配置与接口。NVBoard 模式另需 SDL2、SDL2_image、SDL2_ttf 和引脚绑定工具。

### 4.1 全系统仿真（SoC + 可选 difftest）

**执行前注意 Git 副作用。** [npc/Makefile](Makefile) 第 199–207 行的 `sim` 调用[根 Makefile](../Makefile) 的 `git_commit`，会尝试临时切换到 `tracer-ysyx`、暂存全树改动并自动提交，再切回工作分支和恢复索引。它还清理旧的 `npc/build/soc.vcd`。由 `test_prog run`、AM 的 NPC `run` 和 `perf` 进入 `sim` 也有此行为。只构建模型或直接运行已有二进制可避开这条自动提交路径。

```bash
export NPC_HOME="$PWD/npc" NEMU_HOME="$PWD/nemu" AM_HOME="$PWD/abstract-machine"

# 只构建模型。make -C npc menuconfig 可选，写入 npc/.npc_config，命令行参数优先
make -C npc default DIFF=1 WITH_TRACE=1 WAVE=1 WITH_SDL=0

# 已有并核实探针映像和 REF 时，直接运行模型，显式指定波形路径
WAVE_ON=1 WAVE_FILE="$PWD/npc/build/soc.vcd" \
  ./npc/build/ysyxSoCFull "$PWD/npc/test_prog/build/ps2_probe.bin" \
  "$NEMU_HOME/build/riscv64-nemu-interpreter-so"
```

下列两种调用均进入自动提交路径，按实际需要任选其一。第一种会编译自检探针并运行，第二种直接复用现有 Flash 镜像。该探针假定 PS/2 输入空闲，关闭 NVBoard。

```bash
make -C npc/test_prog run PROC=ps2_probe.c DIFF=1 WITH_SDL=0 WITH_TRACE=1 WAVE=1 WAVE_ON=1
make -C npc sim IMG="$PWD/npc/test_prog/build/ps2_probe.bin" DIFF=1 WITH_SDL=0 WITH_TRACE=1 WAVE=1 WAVE_ON=1
```

- **波形**：`WITH_TRACE=1` 打开 Verilator 追踪支持，`WAVE=1` 编译宿主 VCD 逻辑，`WAVE_ON=1` 运行时写出波形。默认路径相对运行目录为 `build/soc.vcd`。按上升沿采样，`WAVE_DIV` 控制抽样，`WAVE_START/WAVE_END/SIM_END` 使用半周期计数。
- **对拍与判定**：仿真中在有效 WB 对应的上升沿比对该步 PC 和执行后的 GPR。MMIO 标记会跳过 REF 执行并同步 PC/GPR。当前接口不直接核对 CSR、特权态或内存。检查完整日志，要求自检签名正确、自然结束并有 GOOD，无 BAD、DIFF ABORT、超时或看门狗停止。宿主成功返回 0，BAD、DIFF ABORT 或 RTL 异常结束返回 1，输入或依赖错误返回 2，主动 SIM_END 返回 3。受控停止的交互程序按指定里程碑另判。已补宿主头文件依赖和 `DEBUG_AXIDLY` 指纹，旧问题，见 [NCR-F0015–17](verif/records/process/npc_correctness_review/u1/HOST_BUILD_REVIEW.md)。
- **性能**：`make -C npc perf` 固定 microbench 的 `mainargs=test HEAP_SIZE=0x400000 WITH_TRACE=0 PERF=1`，建议另显式指定 `WAVE=0`。APB 和 AXI 延迟模型默认 r=3.5，`PERF_R426=1` 选 4.25，`PERF_R45=1` 选 4.5，后者优先。默认比例下的 [18,318,000 周期 / 1,352,016 个 WB 事件](verif/records/process/RTL_STD_MODELS_FINAL.md) 是历史样本。比较前应配对模型、镜像、布局、校准比例和停止条件。
- **NVBoard 演示**：`make -C npc/test_prog run PROC=gpio_demo.c WITH_SDL=y SIM_END=1000000000` 也进入 `sim`。引脚见 `npc/constr/ysyxSoCFull.nxdc`。限时退出只用于观察演示。

### 4.2 独立核微验证（npc/verif，模块级/微测试用）

在不编译 SoC、不依赖 NEMU 的前提下，用 Verilator 直接编译 CPU 核本身，配一个自写的
AXI4 内存模型（`tb_main.cpp`）直接驱动取指/访存，适合写定向微用例。

`tb_main.cpp` 的从端模型按 Verilog 分层事件队列建模：每个仿真步 = 一次 posedge eval +
一次 settle eval；从端将组合输出与寄存器更新分开，AR 请求延迟一拍给
rvalid、wdata 接收后延迟一拍再给 bvalid，全部握手驱动、无启发式退避。

```bash
make -C npc/verif run T=bug2_csr
make -C npc/verif fst T=bug2_csr     # npc/verif/build/bug2_csr.fst
make -C npc/verif ptest T=cache_data # 主存模式
make -C npc/verif all                # 遍历 tests/*.S，逐例检查日志
```

- 普通模式首取 `0x30000000`。主存模式将同一 Flash 链接产物的 .text 装到 `0x80000000`，仅适用于能在该布局运行的用例。普通模式已校正 Flash 后备范围和镜像边界，历史问题见 [NCR-F0006](verif/records/process/npc_correctness_review/FINDINGS.md)。
- `tb_main.cpp` 在正常结束后按 [tb_signatures.h](verif/tb_signatures.h) 核对每例预期和实际写入，禁止仅凭 finish 或初始零值放行。`all` 汇总子目标的失败。复测可用独立 `BUILD` 目录。
- 现有用例（15 个，见 [VERIF_TESTS](verif/docs/VERIF_TESTS.md) §1）：`bug2_csr`(CSR 冒险)、`bug3_div`(除零)、
  `bug4_fencei`(fence.i)、`cache_data`/`cache_region`/`fencei_cache`/`partial_store`/
  `pmem_stress`(缓存路径)、`psram_burst`(PSRAM 32B burst)、`residual_mret`(MEPC 前递)、`mret_status`(MPP/MIE 状态栈)、`inst_misaligned`(目标对齐/mtval/共享trap)、
  `fencei_pipeline`(SMC+fence.i 反例)、`lduse_fwd`(load→use 前递)、`shift_fwd`(移位结果消费)。

### 4.3 调试辅助

- 波形：`soc.gtkw`（全系统）、`verif/build/<用例>.fst`（微验证）；
- RTL 为单文件，`module` 内部信号可直接在 GTKWave 树内逐层展开；
- 性能分析脚本（`verif/perf/`）：`amat_report.py`（AMAT/TMT）、`trace_locality.py`（局部性）、
  `trace_compress.py`（trace 压缩）、`ctr_trace_plot.py`（计数器曲线）；cachesim 见
  `verif/cachesim/README.md`，SDRAM 定向回归见 `verif/sdram/`。

## 5. 后续更完备验证的开发策略

以下区分已有资产、历史运行结果和后续建议。当前 15 个汇编源文件只表示可枚举的用例数量。参阅[验证索引](verif/README.md)与 [NCR 判据复核](verif/records/process/npc_correctness_review/FINDINGS.md)。

| 资产 | 相关历史记录 | 适用限制 |
|---|---|---|
| 裸核与断言 | [2026-10-19 F0003](verif/records/process/code_correctness_review/crp-f0003/README.md#parallel-mtvec-result-20261019) 逐例核对普通 RESULT 15/15，`assert` 15/15 | 关闭 cache 旁路检查，未重跑 `assert-cache` 或 formal。2026-09 的 13 例以及后来 14 例属于早期批次 |
| riscv-tests | [2026-09-23 NPC 报告](verif/records/process/RISCV_TESTS_RESULT_npc.md) 66 PASS、1 SKIP，DIFF=0 | 仅 rv64ui/rv64um 的 -p 变体，跳过 ma_data，未包含 A。复用前核对[枚举与终态问题](verif/records/process/npc_correctness_review/u1/RUNNER_REVIEW.md) |
| 断言与有界检查 | [S6 历史批次](verif/records/process/RTL_STD_MODELS_S6.md) 13 例普通、两种断言配置及四个形式入口 | 旧模型、深度及检查条件仅对当时的结果有效，详见阶段 2 |

### 阶段 1：补充测试载荷（riscv-tests 已接入）

- 保留已有用例。后续可引入 `riscv-arch-test` 和独立结果签名。
- 自研/引入随机指令流生成器（约束 PC-跳转、寄存器依赖、访存对齐等），跑长随机回归；
- 补齐边界用例：非对齐读写、乘除溢出（`INT64_MIN/-1`）、除零两种符号、CSR 组合与
  mret/ecall 连续、定时中断抢占、多周期指令后跟 load-use 等；
- 早期 cache 恒旁路已修复（见 §3.1），可在此基础上补充更密的命中/未命中/替换/脏写回/fence.i 序列用例；
- 将这些并入 `npc/verif`，形成可重复的回归套件。

### 阶段 2：仿真断言与形式化（有界检查和可达性）

`npc/verif/assert/` 有 12 个 .sv 文件，去注释共 62 处 `$error` 调用。源码计数不能代表触发覆盖率。两种断言目标均按单例签名及进程退出码汇总。整机默认使用 `--noassert`，与此处的裸核断言环境分开。

```bash
make -C npc/verif assert        # CACHE_CHECK_OFF，关闭 cache 旁路检查
make -C npc/verif assert-cache  # 包含旁路检查，地址分类见 NCR-F0013
```

`make -C npc/verif formal` 调用 Yosys、SymbiYosys、Z3 和 Boolector。四个入口分别做有界检查和覆盖可达性检查，独立保存本次输出。通过范围仅限当前裁剪、环境约束和深度。

| 任务 | 配置深度 / 求解器 | 实际检查边界 |
|---|---|---|
| div | 100 / Boolector | 固定 -5 除零向量，检查结果 valid 时的商和余数 |
| axiburst | 35 / Z3 | 固定单次读重组，未覆盖完整写通道与任意反压 |
| icache | 20 / Boolector | 128 B 小实例的受限读透明性，关闭 fence.i |
| pipeline | 12 / Boolector | 取指 ready 已连接，受限子集按有效 WB 事件逐笔核对，包含首退休、目的寄存器与目标错位，另跑 cover。历史深度 20 保留原口径 |

[形式环境核对](verif/records/process/npc_correctness_review/u1/FORMAL_REVIEW.md)记录了旧裁剪产物缺少较新的 MRET、cause 0 和 mtval 更新。采信前须重新配对生产源、裁剪模型、性质、环境与日志并证明关键检查确有触发。`props_dcache.sv` 没有配套 .sby 入口。

### 阶段 3：接入 UVM 等验证流程（候选）

CPU 类同步设计的 UVM 化要点：

1. **平台骨架**：以 `ysyx_22040750` 为 DUT，包一层 `dut_wrapper`；两侧分别挂
   AXI slave agent（内存侧响应 DUT 的主接口，仿真存储/外设）与"程序注入/观测"agent；
2. **事务/序列**：定义 `InstItem / MemTrans` 等 transaction；Sequence 负责指令流生成
   （定向段 + 随机段）；Driver 通过 interface（clocking block）驱动；Monitor 采样
   有效 WB 事件（PC、指令、GPR 写端口、陷入原因）与 AXI 事务。多发射时按 hart 和提交槽保序，不把执行完成当成退休。
3. **参考模型与 Scoreboard**：将已配对的 NEMU 或经验证的 Spike 适配器封装成 `ref_model`（即 difftest 的
   UVM 化），Scoreboard 按每个 hart 的程序序比对退休结果和陷入事件，并独立校验总线事务
   （地址/掩码/突发长度、cache 状态机可达性）；
4. **Sequence 库**：`reset_seq / smoke_seq / random_seq / csr_seq / cache_seq /
   isr_seq`；用 `uvm_objection/phase` 管理 run 阶段，failure 通过 `report catcher`
   汇总；
5. **覆盖率**：functional covergroups（指令类型、冒险组合、cache 状态跳转、CSR/中断）、
   配合 code coverage 收敛，收敛门限后结题。

> 选择模拟器前用最小工程验证所需的 SystemVerilog/UVM、DPI、覆盖率和调试能力。保留现有 C++ 定向测试入口。此处未验收任何 UVM 组合。

### 阶段 4：CI 与流程固化（候选）

- 先统一清单、签名、终态和自动提交策略。用故意失败、零用例、超时、GOOD 后报错证明 CI 可以拒绝异常结果。
- 接入 CI（本地 make + git hook 或 GitLab/GitHub Actions）：每次修改 RTL 后自动跑
  「verif 微用例 + 全系统 difftest + 随机回归 + 断言」，失败即阻断合入；
- 归档每次回归的对象二进制与波形，便于回归定位。

---

## 6. 验证与调试文档索引（npc/verif/）

> 本文档（README）描述处理器架构与验证环境概览；**详细工作流、阶段任务与性能分析以
> `npc/verif/` 下文档为准**，按需查阅。

| 文档 | 内容 | 进度 |
|---|---|---|
| [全项目审阅](verif/records/process/system_review_20261212/README.md)与[候选路线](verif/records/process/system_review_20261212/roadmap/README.md) | 2026-12-12 基线、证据边界、后续多核超标量乱序核及验证计划 | 静态核对，未启动开发 |
| [项目总览](verif/docs/PROJECT_OVERVIEW.md) | **项目整体介绍（入口）**：组件地图、阶段 A–K 进度总表、文档索引、快速开始、关键事实 | ✅ 现行 |
| `verif/docs/RUN_GUIDE.md` | **运行速查**：cpu-tests/am-tests/microbench/rt(PSRAM+SDRAM)/test_prog/npc sim/verif 的编译运行命令 + 参数 + 常见坑 | ✅ 现行 |
| `verif/docs/DEBUG_WORKFLOW.md` | 权威验证链路、数据逐级定位法、波形/编译开关管理（DIFF/WAVE/WITH_TRACE/WITH_SDL）、LDS/BOOT_S 链接启动、程序启动流程、硬件经验 | 现行，持续更新 |
| `verif/docs/VERIF_TESTS.md` | 测试体系（verif 微测试/断言/形式化；运行命令见 RUN_GUIDE） | 现行 |
| `verif/docs/B3_PLAN.md` | **B3 阶段**：分阶段计划与完成状态（阶段 1–7 ✅；**阶段 8 P-A~P-H 全部完成**，E4 落地按用户裁决暂停） | ✅ 结案 |
| `verif/docs/STAGE_B3_CACHE_PERF.md` | B3 讲义必做题全清单 → 现状映射（34 项）+ P-A~P-H 任务计划表 + §2 参数化分析 | ✅ 全部有产出/豁免 |
| `verif/docs/B4_PLAN.md` | **B4 阶段（已结档）**：讲义 36 项现状映射 + Q1–Q7 阶段表；结档证据见 `records/process/B4_Q7_CLOSE.md` | ✅ 结档 |
| `verif/docs/ARCH_OPT_BACKLOG.md` + `arch_opt/` | **架构优化总台账**：OPT-01~19 收益/状态/决策日志 + 各专题子文档（时序/几何/微架构/前端/布局/ISA） | ✅ 现行 |
| `verif/docs/RISCV_TESTS_PLAN.md` | **riscv-tests 引入计划与 R-1~R-5 状态**（NPC 历史 `66 PASS/0 FAIL/1 SKIP`）；结果表 `records/process/RISCV_TESTS_RESULT_{npc,nemu}.md` | ✅ 完成 |
| `verif/docs/WORKFLOW_POLICY.md` | 开发推进工作流政策（计划先行/阶段停点/留档/上下文管理与交接） | ✅ 现行 |
| `verif/cachesim/README.md` | cachesim 用法/配置/成本模型/对账口径（P-E E1 历史样本对账） | ✅ 现行 |
| `verif/records/README.md` | **归档入口**：process/knowledge 分区说明 + 工具链状态 + 2026-09-21 结构化重构记录 | ✅ 现行 |
| `verif/records/process/README.md` | 过程日志索引：**按项目推进顺序**（访存→外设→B3 阶段1–8（P-A~P-H 计划→结果→附件）→ONScripter→环境）+ 权威/快照/被取代表 | ✅ 现行 |
| `verif/records/knowledge/README.md` | 经验索引：B3 性能链（含被取代标注）/工具入门/工程方法/跨平台旧案 + 按阶段经验地图 | ✅ 现行 |
| `verif/records/process/STAGE_H_ONWARDS_TASKS.md` | 讲义阶段 H–K 的任务定义与实现路径 + 完成记录 | H–J5 ✅；K 🔶（ChipLink 结构保证） |
| `verif/records/knowledge/MEM_PIPELINE_OPT.md` | 访存流水线性能分析与优化方向（方法论/浪费点清单；**架构现状已按 P-D 更新为 AXI SDRAM**） | 审计完成；P-D/P-F 已落地部分方向 |
| `verif/README.md` | verif 目录结构与文件功能总索引 + **调试技术目录（用途/用法/产物/详见）** + 输出行速查 + 使用约定 | ✅ 现行 |

> 注：`verif/` 下除各级 `README.md` 外的 md 文件被 `npc/.gitignore` 忽略（工作区本地文档，
> 不进 git 状态），按上面索引即可定位到各主题。

---

*RTL 文件：`npc/vsrc/ysyx_22040750.v`；验证环境与文档：`npc/verif/`；SoC：`npc/ysyxSoC/`。*

2026-10-22独立NPC审阅：[NCR计划](verif/docs/NPC_CORRECTNESS_REVIEW_PLAN.md)与[U1结果](verif/records/process/npc_correctness_review/README.md)已落档；首轮范围/身份/判据实审完成、整体Partial，未实施修复，不改变M2-P1。

2026-10-22：[Linux前置审阅LPR-U1](verif/records/process/linux_prerequisite_review/README.md)已落档依赖、证据、裁决与阶段清单；整体Partial，无实现或新动态验收，M2-P1保持Active。
