# NPC 验证资产与候选策略

沿用 [NPC 说明](../../../README.md)的原小节编号。文内 §3.1 对应[缓存旁路复盘](../../records/knowledge/npc-defects/README.md#issue-1)。

## 5. 后续更完备验证的开发策略

以下区分已有资产、历史运行结果和后续建议。当前 15 个汇编源文件只表示可枚举的用例数量。参阅[验证索引](../../README.md)与 [NCR 判据复核](../../records/process/npc_correctness_review/FINDINGS.md)。

| 资产 | 相关历史记录 | 适用限制 |
|---|---|---|
| 裸核与断言 | [2026-10-19 F0003](../../records/process/code_correctness_review/crp-f0003/README.md#parallel-mtvec-result-20261019) 逐例核对普通 RESULT 15/15，`assert` 15/15 | 关闭 cache 旁路检查，未重跑 `assert-cache` 或 formal。2026-09 的 13 例以及后来 14 例属于早期批次 |
| riscv-tests | [2026-09-23 NPC 报告](../../records/process/RISCV_TESTS_RESULT_npc.md) 66 PASS、1 SKIP，DIFF=0 | 仅 rv64ui/rv64um 的 -p 变体，跳过 ma_data，未包含 A。复用前核对[枚举与终态问题](../../records/process/npc_correctness_review/u1/RUNNER_REVIEW.md) |
| 断言与有界检查 | [S6 历史批次](../../records/process/RTL_STD_MODELS_S6.md) 13 例普通、两种断言配置及四个形式入口 | 旧模型、深度及检查条件仅对当时的结果有效，详见阶段 2 |

<a id="stage-1"></a>
### 阶段 1：补充测试载荷（riscv-tests 已接入）

- 保留已有用例。后续可引入 `riscv-arch-test` 和独立结果签名。
- 自研/引入随机指令流生成器（约束 PC-跳转、寄存器依赖、访存对齐等），跑长随机回归；
- 补齐边界用例：非对齐读写、乘除溢出（`INT64_MIN/-1`）、除零两种符号、CSR 组合与
  mret/ecall 连续、定时中断抢占、多周期指令后跟 load-use 等；
- 早期 cache 恒旁路已修复（见 §3.1），可在此基础上补充更密的命中/未命中/替换/脏写回/fence.i 序列用例；
- 将这些并入 `npc/verif`，形成可重复的回归套件。

<a id="stage-2"></a>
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

[形式环境核对](../../records/process/npc_correctness_review/u1/FORMAL_REVIEW.md)记录了旧裁剪产物缺少较新的 MRET、cause 0 和 mtval 更新。采信前须重新配对生产源、裁剪模型、性质、环境与日志并证明关键检查确有触发。`props_dcache.sv` 没有配套 .sby 入口。

<a id="stage-3"></a>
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

<a id="stage-4"></a>
### 阶段 4：CI 与流程固化（候选）

- 先统一清单、签名、终态和自动提交策略。用故意失败、零用例、超时、GOOD 后报错证明 CI 可以拒绝异常结果。
- 接入 CI（本地 make + git hook 或 GitLab/GitHub Actions）：每次修改 RTL 后自动跑
  「verif 微用例 + 全系统 difftest + 随机回归 + 断言」，失败即阻断合入；
- 归档每次回归的对象二进制与波形，便于回归定位。
