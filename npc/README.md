# npc — 自研 RISC-V64 处理器

[工程入口](../README.md) · [验证环境](verif/README.md) · [仿真操作](verif/docs/simulation/README.md) · [阶段与审阅记录](verif/records/process/project-history/README.md)

另有[独立乱序整数核](ooo/README.md)，见[目标架构](verif/docs/ooo/README.md)、[首阶段实测](verif/records/process/ooo-p1/README.md)、[裸核对拍](verif/records/process/ooo-p2/README.md)、[单核 A 程序验证](verif/records/process/ooo-p3/README.md)、[特权与陷入](verif/records/process/ooo-p3/priv/README.md)、[Sv39 地址翻译](verif/records/process/ooo-p3/sv39/README.md) · [单核平台与 OpenSBI](verif/records/process/ooo-p3/platform/README.md) · [单 hart Linux 验证](verif/records/process/ooo-p3/linux/README.md) · [双宽 RTL 与限宽对照](verif/records/process/ooo-p4/wide/README.md)。以下 SoC 说明对应原五级核。

`npc` 是“一生一芯”工程中的**单核、单发射、顺序执行 RV64 五级流水处理器**。
[核 RTL](vsrc/ysyx_22040750.v) 共 33 个模块，核通过自定义握手接口连接 I/D Cache（各 4 KiB、32 B 行、2 路），
以 AXI4 主接口接入 Chisel 生成的 `ysyxSoCFull`，访问 Flash、PSRAM、SRAM、SDRAM 和外设。
全系统仿真可选用 NEMU 参考模型对拍，比较范围见 §4.1。

- CPU 模块名 / 学号 ID：`ysyx_22040750`
- 指令集与权限：RV64IM 整数通路，M 扩展为多周期实现，已有部分 CSR、定时中断及 `fence.i` 路径。当前执行在 M 态，PC 和核对外地址为 32 位。S/U、Sv39 和完整异常仍是后续目标。
- 复位 PC：Flash 模式 `0x2FFFFFFC`（首取 `0x30000000`）；主存模式（`NPC_PMEM_BOOT`）`0x7FFFFFFC`（首取 `0x80000000`）
- 访存模型：AXI4（核内 64 位数据总线；cacheable 32B 突发 / MMIO 单拍）
- 常用开关：编译期 `DIFF/WAVE/WITH_TRACE/WITH_SDL`，运行期 `WAVE_ON`。延迟校准用 `PERF=1`，比例选项见 §4.1。
- AM 构建由 `BOOT_MODE/HEAP_SIZE` 选择布局与堆，见 [npc.mk](../abstract-machine/scripts/platform/npc.mk)。`CACHESIM_TRACE`、`RETIRE_TRACE` 和 `PERF_CTR_TRACE` 分别指定取指及数据请求、有效 WB 事件和计数器 CSV 的输出路径。

---

## 1. 目录结构

```
npc/
├── ooo/                     # 独立双宽乱序核、检查器和 PPA，入口 make -C npc/ooo wide ipc
├── vsrc/                    # RTL 源码
│   └── ysyx_22040750.v      # 处理器核：全部 33 个 module（五级流水 + 参数化 I/D Cache + AXI）
├── verif/                   # 验证环境与文档（结构与功能见 verif/README.md）
│   ├── README.md            # verif 目录结构/文件功能总索引（代码 + 文档区）
│   ├── docs/                # 活跃文档：PROJECT_OVERVIEW(入口)/DEBUG_WORKFLOW/RUN_GUIDE/VERIF_TESTS/
│   │                        #   WORKFLOW_POLICY/RISCV_TESTS_PLAN/ARCH_OPT_BACKLOG(+arch_opt/)
│   │                        #   + 历史阶段计划 B3_PLAN·STAGE_B3_CACHE_PERF·B4_PLAN·B4_Q7_PLAN
│   ├── records/             # 归档区：process/(按推进顺序的过程日志) + knowledge/(经验复盘)，见其 README
│   ├── Makefile             # 裸核微验证：all/run/fst/assert/assert-cache/formal/ptest/pboot/bins
│   ├── tb_main.cpp          # 裸核 AXI4 从端模型 + 时钟/复位，检查错误、超时与逐例写入签名（tb_signatures.h）
│   ├── tb_axiburst.cpp      # axiburst 专用 tb（配合 formal/axiburst.sby）
│   ├── tests/               # 汇编微测试 15 例：bug2_csr/bug3_div/bug4_fencei/cache_data/cache_region/
│   │                        #   fencei_cache/fencei_pipeline/lduse_fwd/partial_store/pmem_stress/
│   │                        #   psram_burst/residual_mret/mret_status/inst_misaligned/shift_fwd
│   ├── assert/              # 12 个 .sv，源码共 62 处 $error，编译配置与覆盖限制见 §5
│   ├── formal/              # SymbiYosys 有界检查：div.sby(boolector,100)/axiburst.sby(z3,35)/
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

- <a id="31-已修复level-id-cache-曾被完全旁路恒走-mmio-单拍"></a>[3.1 【已修复】Level-I/D Cache 曾被完全旁路，恒走 MMIO 单拍](verif/records/knowledge/npc-defects/README.md#issue-1)
- <a id="32-已修复csr-读写冒险连续同址-csr-操作会读到旧值并写坏-csr"></a>[3.2 【已修复】CSR 读写冒险：连续同址 CSR 操作会读到旧值并写坏 CSR](verif/records/knowledge/npc-defects/README.md#issue-2)
- <a id="33-已修复有符号除零负被除数商错误"></a>[3.3 【已修复】有符号除零（负被除数）商错误](verif/records/knowledge/npc-defects/README.md#issue-3)
- <a id="34-曾被怀疑经实验排除的项避免误判"></a>[3.4 曾被怀疑、经实验排除的项（避免误判）](verif/records/knowledge/npc-defects/README.md#issue-4)
- <a id="35-mret--trap-的-mpp-状态更新2026-10-18"></a><a id="csr-mret-mpp-20261018"></a>[3.5 MRET / trap 的 MPP 状态更新（2026-10-18）](verif/records/knowledge/npc-defects/README.md#issue-5)
- <a id="36-指令目标对齐异常f00032026-10-19"></a>[3.6 指令目标对齐异常（F0003，2026-10-19）](verif/records/knowledge/npc-defects/README.md#issue-6)

## 4. 仿真执行方法

- <a id="41-全系统仿真soc--可选-difftest"></a>[§4.1 全系统仿真与 difftest](verif/docs/simulation/README.md#soc)　`sim` 及其调用链涉及自动提交，执行前先读副作用说明。
- <a id="42-独立核微验证npcverif模块级微测试用"></a>[§4.2 独立核微验证](verif/docs/simulation/README.md#core)
- <a id="43-调试辅助"></a>[§4.3 调试辅助](verif/docs/simulation/README.md#debug)

## 5. 后续更完备验证的开发策略

[验证资产、历史实测与适用限制](verif/docs/verification-strategy/README.md)

- <a id="阶段-1补充测试载荷riscv-tests-已接入"></a>[阶段 1：补充测试载荷（riscv-tests 已接入）](verif/docs/verification-strategy/README.md#stage-1)
- <a id="阶段-2仿真断言与形式化有界检查和可达性"></a>[阶段 2：仿真断言与形式化（有界检查和可达性）](verif/docs/verification-strategy/README.md#stage-2)
- <a id="阶段-3接入-uvm-等验证流程候选"></a>[阶段 3：接入 UVM 等验证流程（候选）](verif/docs/verification-strategy/README.md#stage-3)
- <a id="阶段-4ci-与流程固化候选"></a>[阶段 4：CI 与流程固化（候选）](verif/docs/verification-strategy/README.md#stage-4)

## 6. 验证与调试文档索引（npc/verif/）

> 本文档（README）描述处理器架构与验证环境概览；**详细工作流、阶段任务与性能分析以
> `npc/verif/` 下文档为准**，按需查阅。

[验证与调试文档索引](verif/README.md#topics) · [项目总览](verif/docs/PROJECT_OVERVIEW.md) · [归档入口](verif/records/README.md)

> 注：`verif/` 下除各级 `README.md` 外的 md 文件被 `npc/.gitignore` 忽略（工作区本地文档，
> 不进 git 状态），按上面索引即可定位到各主题。

---

*RTL 文件：`npc/vsrc/ysyx_22040750.v`；验证环境与文档：`npc/verif/`；SoC：`npc/ysyxSoC/`。*
