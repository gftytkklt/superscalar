# NPC 历史缺陷复盘

沿用 [NPC 说明](../../../../README.md)的原小节编号。文内 §5 对应[验证策略与证据限制](../../../docs/verification-strategy/README.md)。

## 3. 历史缺陷与修复

> §3.1–3.3 为早期定向修复，§3.5–3.6 为 2026 年 10 月增量。历史通过数只对应当时的模型、用例和判据，证据使用限制见 §5。下文 RTL 行号按 `65edf6c` 核对。

<a id="issue-1"></a>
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
  同期补齐 SRAM 存储（`ysyx_22040750_sram_behav`×8）和 fence.i 脏行回写、I-cache 失效路径。跳转到修改后的代码与[直接顺序执行被修改的下一条](../../process/system_review_20261212/core/README.md#fence-next)需要分别验证。
- **验证**：`cache_data`/`cache_region`/`fencei_cache`/`partial_store`/`pmem_stress`/`psram_burst`
  曾用于定向回归。历史 `assert-cache` 结果受 [NCR-F0013](../../process/npc_correctness_review/FINDINGS.md) 的地址分类问题限制。

<a id="issue-2"></a>
### 3.2 【已修复】CSR 读写冒险：连续同址 CSR 操作会读到旧值并写坏 CSR

- **根因**：早期 `csr_foward` 只取译码时快照 `ID_EX_csr`（旧值），而非更新后的在飞值。
- **证据（当时）**（`bug2_csr.S`）：`csrw mepc,0x12345678` 后紧跟 `csrr t1,mepc` 得 `t1=0`；
  且该 `csrr` 用旧值把 `mepc` 从 `0x12345678` 改回 0。
- **修复**：新增 `ysyx_22040750_csr_foward`（`ysyx_22040750.v:1438–1468`），按
  `I_csr_wen_EX/MEM/WB` 门控，按 EX→MEM→WB→ID 的顺序选择同址值。[MIP 与零源纯读](../../process/system_repairs_20261212/core/README.md)另有定向实验，旁路仅采信真实 CSR 写。
- **验证**：`bug2_csr` 微测试 + `csr_hazard_check.sv` 断言均 PASS。

<a id="issue-3"></a>
### 3.3 【已修复】有符号除零（负被除数）商错误

- **根因**：早期 `radix2_div` 除零时 `current_q=1`、`abs_quotient` 填全 1，负被除数经
  `q_flag` 取反得商 `+1`，而 RV64 规范要求 `DIV x,neg,/0 = -1(全F)`。
- **证据（当时）**（`bug3_div.S`）：`div a2,-5,0` → `0x1`（规范 `-1`）；`rem a3,-5,0` → `-5`。
- **修复**：新增 `div_zero` 寄存器（`ysyx_22040750.v:4119–4126`），
  `quotient = div_zero ? {64{1'b1}} : ...`（`:4170`，被除数符号无关，覆盖负被除数），
  余数保持被除数。
- **验证**：`bug3_div` 微测试 + `div_zero_check.sv` 断言 + `formal/div.sby` 历史通过。后者仅对固定向量 -5/0 做深度 100 的有界检查。

<a id="issue-4"></a>
### 3.4 曾被怀疑、经实验排除的项（避免误判）

- `sltw` 符号扩展问题：`sltw` 并非 RV64I 合法指令（不存在 word 类有符号比较），gcc 直接拒绝
  汇编，ALU 的 slt 路径只作用于 64 位 → 不成立。
- `EX_MEM_reg.mem_rd_en` 时序上的"多余读"：实测 `mem_rd_en` 在请求拍（IDLE 且 `mem_ready=1`）
  即经 `rd_handshake` 清零，数据返回前早已复位，load→store 事务日志中无多余 AR → 不成立。

<a id="csr-mret-mpp-20261018"></a>
<a id="issue-5"></a>
### 3.5 MRET / trap 的 MPP 状态更新（2026-10-18）

F0046恢复时发现：DUT的MRET保留MPP，REF清MPP，随后读mstatus使difftest失败。已修复MRET清MPP、恢复MIE/置MPIE，并在旧MPP非M时清MPRV；当前M态trap保存MPP=M，保证连续trap/return一致。
这是[F0046的DUT依赖修复](../../process/code_correctness_review/crp-f0046-f0048-f0050/README.md#dut-repair-20261018)，未找到对应的独立既有缺陷编号；与bug2_csr、residual_mret的前递根因不同。新增mret_status微测试覆盖，原反例及8次trap/return均通过SoC difftest。
本次只补状态字段更新，未实现低特权执行/权限检查，不代表M3或Linux启动能力完成；原三项缺陷的编号与历史验收不变。

<a id="issue-6"></a>
### 3.6 指令目标对齐异常（F0003，2026-10-19）

无C/IALIGN32时，JAL/JALR及taken branch的错位目标通过原ecall的csr_intr/mtvec重定向、三段流水载荷和WB有效提交链路报告cause0/原PC/mtval，抑制故障指令的链接寄存器写回。新增mtval(0x343)，ecall/ebreak/timer的tval置0；not-taken分支不触发该异常。译码按控制转移指令类别提前读/前递mtvec，不等待错位/分支结果；错位只控制最终目标选择，仍支持在飞mtvec写入前递。

仅补当前M态/32位PC地址域的最小闭环，不代表完整M3特权/委托或数据异常能力。并行准备优化后，同配方STA估算420.232MHz（原版399.074MHz），仍未达500MHz，详见记录。`inst_misaligned.S`保留精简回归；完整双端/流水/真实消费者及模型身份见[F0003记录](../../process/code_correctness_review/crp-f0003/README.md#parallel-mtvec-result-20261019)。
