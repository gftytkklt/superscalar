# 裸核修正与独立反例

2026-12-12 · [补改计划](../plan/README.md) · [改前整机反例](../../system_regression_20261212/periph/README.md) · [本次整机核验](../integration/README.md)

## 位置与判断依据

下列行号对应本次 [RTL](../../../../../vsrc/ysyx_22040750.v)。本轮开始时已有未提交修复，前后对照使用本轮开始时的实际文件。保留[首批宿主和原 22 项](../../system_repairs_20261212/core/core_edges.cpp)。

| 模块与位置 | 旧实现为何会错 | 实现与复验 |
|---|---|---|
| D-cache 第 1799、1822、1963、2130 行 | 在读数据无效的空拍，RLAST 仍可能是 1。旧式会提前启动脏行写回和 SRAM 读，还可能提前取消 MMIO 数据路径 | 使用已有 rd_x_done。读事务活动且 RVALID 与 RLAST 同时有效才完成，本版 RREADY 固定为 1。独立断言另外检查 RREADY。保留 fence.i 和 MMIO 写启动条件及 B 应答策略 |
| I-cache 第 3265、3422 行 | 单拍非缓存取指在无效的末拍标志下提前关闭 MMIO 路径，后续可能取错数据源 | 仅实际完成读事务时退出。SRAM 的两个 32 位位置分别读到 00200593 和 00100513 |
| CLINT 第 599–602、630、639 行 | 整个地址和 64 位寄存器首地址比较，导致偏移 4 的已映射请求没有读响应，写时也未选中寄存器 | 按 8 字节寄存器译码，读仍由 LSU 取相应字节，写仍遵守 WSTRB。mtimecmp 和 mtime 的高 32 位读写恢复，局部写保持其他字节。该行为限当前核的合法总线访问，不扩展跨界非对齐访问 |
| MEPC 第 1179–1183、1199、1554、1569 行 | 旧实现透传原值。仅改 CSR 存储仍会让紧邻的读或 MRET 看到未对齐的旁路值 | 在 EX 形成转发值之前及软件写入和陷入保存点清零低两位。适用当前 IALIGN=32 且不支持 C 的实现。其它 CSR 保持原语义 |

[Arm AMBA AXI 规范 A3](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf#page=43)用 VALID 与 READY 定义传输，LAST 说明传输在突发中的位置。[RISC-V 特权规范 MEPC](https://docs.riscv.org/reference/isa/v20240411/priv/machine.html)规定只允许四字节对齐的实现中，读出的低两位为零，包括 MRET 隐式读取。核实过本地 [NEMU CSR 写入](../../../../../../nemu/src/isa/riscv32/reg.c)和[陷入写入](../../../../../../nemu/src/isa/riscv32/system/intr.c)，两处清低位均来自 4dc1046。riscv64 源目录指向 riscv32。保持参考模型不变。

历史追查中，af7e672 已见 CLINT 绝对地址比较和 MEPC 原样写入。D-cache 早期不安全末拍条件、后续通道拆分及首次能重现的组合分开列于 [RT 记录](../rt/README.md)。65edf6c 时问题已存在，尚不能由首次出现某个信号名反推首次出现整机挂起的提交。

## 实验

- [原 22 项](logs/after-prior.log)在改前改后均通过。包括 MTIP 撤销、陷入和退出选择、MIP、MEPC 及自修改代码。外存两档延迟均运行。
- [新增 20 项](logs/after-new.log)由[补充宿主](edge_cases.cpp)驱动。每档各 10 项。mtimecmp 检查 LW、LWU、LD、SB、SH、SW 及掩码，AR/R 为 5/5。mtime 主动制造低位进位，高位从 321 变为 322（十六进制），AR/R 为 4/4。MEPC 低两位遍历 0–3，写后立即与延迟读、CSRRSI 和 MRET 均符合预期。[改前](logs/before-new.log)两处计时器均为 1/0，随后 MEPC 断言在读到 103、期望 100 时终止。未将未运行的旧子项计为失败。
- [回填对照](refill.sv)把三个地址放入同一组，在各拍间插入 RVALID=0、RLAST=1 的间隙，延迟五拍给 B。旧版[提前触发 SRAM](logs/before-refill.log)。修后[读替换、写替换](logs/after-refill.log)各一笔 AW、四拍 W、一笔 B，两个 MMIO 读均保持。另将修后源码仅一处 wr_issue 改回旧条件，独立[写回检查器](../../../../assert/dcache_write_check.sv)在 R=011 时[命中反例](logs/mutation.log)。[单拍取指](ifetch.sv)在[旧版](logs/before-ifetch.log)丢失路径，[新版](logs/after-ifetch.log)两次均正确。
- [bug2_csr](../../../../tests/bug2_csr.S) 改写入值为 0x1234567b，读回签名仍为 0x12345678。[独立前递检查](../../../../assert/csr_hazard_check.sv)对期望值清低两位。原验证框架 [69 项控制检查](logs/verif.log)均符合预期，含普通、主存、断言、含缓存旁路断言四档各 15 项，以及 div、axiburst、icache、pipeline 的 BMC 和 cover。均为有界验证。原始日志见[整机及裸核日志](../integration/raw-logs.zip)。
- **未映射空洞仍未解决**。[改前](logs/before-mapping.log) 0x02004004 与 0x02004008 均在 1200 周期内只有 AR。[改后](logs/after-mapping.log) 0x02004000 和 0x02004004 均在 40 周期内完成，0x02004008 仍无 R。原诊断程序对此返回 2。脚本另验合法地址成功，保留诊断输出。尚无未映射访问的返回值或异常处理裁决。

## 复跑

在仓库根运行。选择空目录，避免覆盖现有记录。首条测试包含旧的未映射探查，已映射地址和 42 项功能结果独立判断。

```bash
f=npc/verif/records/process/system_followup_20261212/core
v=$PWD/npc/vsrc/ysyx_22040750.v
w=$(mktemp -d)
bash "$f/edges.sh" "$v" "$w/edges"
bash "$f/refill.sh" "$v" "$w/dcache"
bash "$f/refill.sh" "$v" "$w/icache" ifetch
(cd npc/verif && TMPDIR="$w" python3 -Bu test_verif.py --formal)
```
