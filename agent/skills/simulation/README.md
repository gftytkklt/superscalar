# NPC 仿真与验证命令

- **触发** 查阅或在授权范围内执行整机、裸核及调试操作。
- **输入** 原任务的验证范围，模型、镜像、REF 身份与配置，执行目录和允许的副作用。
- **交付** 按相应判据保留命令、日志、实际结果和未验范围。

先核对[权限与停点](../../../AGENTS.md)和[运行速查](../../../npc/verif/docs/RUN_GUIDE.md)。原 [NPC §4](../../../npc/README.md#4-仿真执行方法) 对应[根目录命令](#soc)，原 [verif §2](../../../npc/verif/README.md#2-快速命令) 对应[验证目录命令](#quick)。涉及自动提交的路径须先核实授权，无法隔离共享产物时串行处理。

## 4. 仿真执行方法

以下命令均从工作区根目录执行。全系统构建需要本地 SoC 生成物、Verilator、C++ 工具链和 `llvm-config`，Makefile 另指定 LLVM 12 头文件目录。编译客体需要 `riscv64-linux-gnu-*` 和相应链接脚本。启用 DIFF 前需核对 REF 动态库的来源、配置与接口。NVBoard 模式另需 SDL2、SDL2_image、SDL2_ttf 和引脚绑定工具。

<a id="soc"></a>
### 4.1 全系统仿真（SoC + 可选 difftest）

**执行前注意 Git 副作用。** [npc/Makefile](../../../npc/Makefile) 第 199–207 行的 `sim` 调用[根 Makefile](../../../Makefile) 的 `git_commit`，会尝试临时切换到 `tracer-ysyx`、暂存全树改动并自动提交，再切回工作分支和恢复索引。它还清理旧的 `npc/build/soc.vcd`。由 `test_prog run`、AM 的 NPC `run` 和 `perf` 进入 `sim` 也有此行为。只构建模型或直接运行已有二进制可避开这条自动提交路径。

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
- **对拍与判定**：仿真中在有效 WB 对应的上升沿比对该步 PC 和执行后的 GPR。MMIO 标记会跳过 REF 执行并同步 PC/GPR。当前接口不直接核对 CSR、特权态或内存。检查完整日志，要求自检签名正确、自然结束并有 GOOD，无 BAD、DIFF ABORT、超时或看门狗停止。宿主成功返回 0，BAD、DIFF ABORT 或 RTL 异常结束返回 1，输入或依赖错误返回 2，主动 SIM_END 返回 3。受控停止的交互程序按指定里程碑另判。已补宿主头文件依赖和 `DEBUG_AXIDLY` 指纹，旧问题，见 [NCR-F0015–17](../../../npc/verif/records/process/npc_correctness_review/u1/HOST_BUILD_REVIEW.md)。
- **性能**：`make -C npc perf` 固定 microbench 的 `mainargs=test HEAP_SIZE=0x400000 WITH_TRACE=0 PERF=1`，建议另显式指定 `WAVE=0`。APB 和 AXI 延迟模型默认 r=3.5，`PERF_R426=1` 选 4.25，`PERF_R45=1` 选 4.5，后者优先。默认比例下的 [18,318,000 周期 / 1,352,016 个 WB 事件](../../../npc/verif/records/process/RTL_STD_MODELS_FINAL.md) 是历史样本。比较前应配对模型、镜像、布局、校准比例和停止条件。
- **NVBoard 演示**：`make -C npc/test_prog run PROC=gpio_demo.c WITH_SDL=y SIM_END=1000000000` 也进入 `sim`。引脚见 `npc/constr/ysyxSoCFull.nxdc`。限时退出只用于观察演示。

<a id="core"></a>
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

- 普通模式首取 `0x30000000`。主存模式将同一 Flash 链接产物的 .text 装到 `0x80000000`，仅适用于能在该布局运行的用例。普通模式已校正 Flash 后备范围和镜像边界，历史问题见 [NCR-F0006](../../../npc/verif/records/process/npc_correctness_review/FINDINGS.md)。
- `tb_main.cpp` 在正常结束后按 [tb_signatures.h](../../../npc/verif/tb_signatures.h) 核对每例预期和实际写入，禁止仅凭 finish 或初始零值放行。`all` 汇总子目标的失败。复测可用独立 `BUILD` 目录。
- 现有用例（15 个，见 [VERIF_TESTS](../../../npc/verif/docs/VERIF_TESTS.md) §1）：`bug2_csr`(CSR 冒险)、`bug3_div`(除零)、
  `bug4_fencei`(fence.i)、`cache_data`/`cache_region`/`fencei_cache`/`partial_store`/
  `pmem_stress`(缓存路径)、`psram_burst`(PSRAM 32B burst)、`residual_mret`(MEPC 前递)、`mret_status`(MPP/MIE 状态栈)、`inst_misaligned`(目标对齐/mtval/共享trap)、
  `fencei_pipeline`(SMC+fence.i 反例)、`lduse_fwd`(load→use 前递)、`shift_fwd`(移位结果消费)。

<a id="debug"></a>
### 4.3 调试辅助

下列文件和目录以 `npc/` 为基准。

- 波形：`soc.gtkw`（全系统）、`verif/build/<用例>.fst`（微验证）；
- RTL 为单文件，`module` 内部信号可直接在 GTKWave 树内逐层展开；
- 性能分析脚本（`verif/perf/`）：`amat_report.py`（AMAT/TMT）、`trace_locality.py`（局部性）、
  `trace_compress.py`（trace 压缩）、`ctr_trace_plot.py`（计数器曲线）；cachesim 见
  `verif/cachesim/README.md`，SDRAM 定向回归见 `verif/sdram/`。

<a id="quick"></a>
## 2. 快速命令

以下从 `npc/verif` 执行。裸核按用例核对写入签名，SDRAM 和 ISA 入口会传播失败。SoC `sim` 含课程自动提交钩子，隔离回归详见[整机证据](../../../npc/verif/records/process/system_repairs_20261212/integration/README.md)。

```bash
make run T=cache_data        # 裸核单例，含结果签名
make                         # 裸核全部 15 例
make fst T=cache_data        # 裸核 + FST 波形
make ptest T=pmem_stress      # 主存模式（0x80000000 boot）
make assert                  # 断言回归（12 个断言源文件，assert-cache 含 bug1 检查）
make formal                  # 形式化四件
TARGET=npc DIFF=0 ./riscv_tests_run.sh      # riscv-tests 67 例（NPC 自校验）
make -C ../ perf             # SoC 性能：microbench test（历史 r=3.5 记录 18,318,000/1,352,016）
cd sdram && ./run.sh         # SDRAM AXI 定向回归
```

[验证环境与判据](../../../npc/verif/README.md) · [复测与清理](../retest/README.md)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
