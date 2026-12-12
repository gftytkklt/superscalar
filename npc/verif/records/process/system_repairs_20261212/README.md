# 现有 RISC-V 系统修复与验证报告

2026-12-12 · [本轮计划](plan/README.md) · [改动文件清单](changes/README.md) · [复测与文档提交接入](integration/README.md) · [修复前审阅](../system_review_20261212/README.md)

**已修复四类核心错误、双 rank 末拍串写和多处验证误报。修复保留在工作树，等待用户确认，未暂存、未提交。** CLINT 另有两种访问在 1,200 拍内无响应，未改访问语义。以下给出通过、预期失败和未覆盖边界，结果不自动改变原有业务验收。

第一批 28 份文档在独立库先提交为 `06158ca`。原库 `.git` 只读，原分支仍在 `65edf6c`。[提交包](../../../../../tmp/system-docs-20261212/review.bundle)只含文档。文件清单以文档提交为差异起点，便于单独审阅后续修改。

## 修改位置与可重复实验

各行首列链接包含复现条件、命令、判据和局限。以下路径均相对工作区根。

| 位置 | 实际改动 | 如何检验 |
|---|---|---|
| [核 RTL](core/README.md) · `npc/vsrc/ysyx_22040750.v` | 仅当执行级可接收时锁存 CSR 重定向，冲掉旧取指。中断替代 EBREAK 时不提前结束。只旁路真实可写 CSR，FENCE.I 等在途读完成并撤销旧槽重取 | 每项用两档应答延迟，复核跳转目标、寄存器、计次、退出原因与自改代码。旧核 22 项全失败，修后 22/22。仅去掉 EX 接收条件的版本恰有 2 项撤销中断反例，其他 20 项通过 |
| [SDRAM 与 AXI](fabric/README.md) · `npc/ysyxSoC/perip/{sdram,amba}`、`soc/SoC.scala`、`npc/verif/sdram` | rank 随命令寄存，维护命令发两个 rank。修正两处 R 方向、握手后宽度、RID、半拍响应合并和 TB 逐拍检查。Scala 容量改 128 MiB | 原 0xa4008000 开始的突发覆盖 0xa000801c，旧脚本仍返回 0。修后控制器 A–I、独立 64→32 桥、现有生成模块直通与延迟配置通过。故意破坏 E 第一轮或制造超时，均失败 |
| [模拟器](simulator/README.md) · `npc/Makefile`、`npc/csrc`、`nemu/tests/m1_p9_ref.py`、`nemu/tools/spike-diff/difftest.cc` | 结束后读取 PC，区分 GOOD、错误、无效输入和限时，修 MROM 后备、构建依赖、Spike 配置生命周期。用已有正确源码重建旧 NPC 与 REF | 13 组宿主检查，退出码 0/1/2/3。旧 REF 的 IRQ PC 错被拦截，重建 REF 通过 37 个注入向量。Spike 的 ASan 栈生命周期反例修后通过 |
| [批量 ISA](runner/README.md) · `npc/verif/riscv_tests_*` | 私有适配头、固定完整名单、识别旧库和矛盾终态。分开保存功能结论与 EBREAK 周期 | NEMU、直通 NPC、延迟 NPC 开对拍各 66 PASS，均只跳过 ma_data。6 组判据测试通过，伪 GOOD 后接 ABORT 的 66 项全判失败，反转 XLEN 分支得到 BAD |
| [整机](integration/README.md) · `am-kernels/tests/cpu-tests/Makefile` 和已重建的默认两端 | 分离 make 与模拟器退出状态，核对对拍模式、初始化、PC 和 wrong 的预期失败 | CPU 36 PASS + wrong 1 XFAIL，提前截止 dummy 失败。P9 73 PASS + 1 SKIP，独立破坏 PC 或 t0 都触发对拍中止。4 KiB SDRAM 堆读、写各 16,384 次 |
| [裸核、断言与形式化](verification/README.md) · `npc/verif/Makefile`、`tb_*`、`tests`、`assert`、`formal` | 逐例核对写入覆盖和值，检查装载和 AXI 边界。修正旁路域、取指 ready、首笔 WB、写目标和陷入检查，补可达性任务 | Flash、PMEM、两档断言各 15/15，逐项删签名写入均被拒。共 69 组命令判定符合预期，含 40 组应失败。BMC 深度 100/35/20/12，四组通过，12 个 cover 可达。反转 rd 断言，第 9 步出现反例 |
| [计数与性能工具](performance/README.md) · `npc/verif/perf`、`npc/csrc/{trace.cpp,util/probe.cpp}` | 修正取指、流水、分类守恒与访存握手、在途延迟、MMIO，增加有效 WB 导出，校验 7 个分析器的输入 | 109 份正例接纳，3 个预期错误和 20 份注错日志拒收。直通 add 为 67,291 周期，480 是 I 命中数。延迟比 4.5 的 add 为 296,547 周期，同为 534 次取指、508 次有效 WB |
| [缓存模拟](software/README.md) · `npc/verif/cachesim` | 限定支持的行长和组数，用被逐出行地址计价，固定跨容量参照点 | 7 档 615 组中剔除 337 个不支持的组合，保留 278 组，逐档同旧版有效子集核对。30 个非法输入拒收。add 回放 480 命中、54 缺失，匹配 RTL |
| [运行软件和 Linux 验收](software/README.md) · `nemu/tests/m1_p8_*`、`npc/verif/linux/boot` | 调度测试按现有 99∶1 策略检查，启动测试验证目录与脚本内容，归档成功再发布 PASS | 301 次调度检查，改错比率触发失败。现有单 hart NEMU 镜像两组路径均到 BusyBox，11 项身份核对，4 组 PTY 检查通过。缺目录、脚本或归档配置均拒收 |

## 与 NCR 首轮问题的对应关系

- F0001、F0004、F0006–F0008 对应裸核结果、边界、构建；F0002–F0003 对应 ISA 名单与终态；F0005、F0009 对应 SDRAM 判错与宽拆路径。
- F0010–F0014 对应形式化和断言。其中可达性只证明指定例子在当前约束内能发生。限深验证没有给出一般活性结论。
- F0015–F0016 对应宿主及其构建。F0017 已核对当前模型身份和对拍判错，PC/GPR 以外的副作用仍有盲区。F0018 已更新现行说明。此为[首轮发现](../npc_correctness_review/README.md)的补充证据，未宣告 NCR 全审完成。

## 未解决、待裁决与复测边界

1. **CLINT 应答**。`0x02004000` 的 LD 正常。`0x02004004` 的 LWU 涉及 mtimecmp 高半字，`0x02004008` 的 LD 在当前单 hart 映射未实现。两者均仅见一次 AR，1,200 拍无 R，旧版和最终版一致。需先定高半字是否支持，以及未映射读写的返回值、写副作用和错误终态。当前 CLINT 到核没有精确错误响应通路，未替用户新增“读零写忽略”约定。
2. **物理地址图**。已同步两个 Scala 源副本，未重新生成 Chisel。现用生成物仍可能将 `0xa8000000`、`0xe0000000` 等别名路由至 SDRAM。合法范围的样本通过不证明越界隔离。需确定非法地址策略并复核重生成后的路由。
3. **验证边界**。未实现数据错位异常，三组均显式跳过 `ma_data`。SoC 默认带 `--noassert`，断言结果来自裸核配置。有效 WB 含陷入，不能直接等同架构退休。对拍未逐笔覆盖 MMIO、CSR 或全部内存副作用。未重建 Linux 镜像、未启动 NPC Linux、未运行综合或 STA，未重测长期性能基线。
4. **后续工作**。本次按已实现行为纠错。全盘容量、缺源、A/Sv39、事件接口、多核一致性及开发路线仍按[原审阅](../system_review_20261212/README.md)处理。Linux M2-P1、NCR/LPR 原审批状态不变。本批待缺陷裁决和用户确认，未进入下一开发阶段。
