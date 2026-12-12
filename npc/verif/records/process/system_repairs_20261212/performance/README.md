# 单核性能计数与分析工具复测

2026-12-12，按[修复计划](../plan/README.md)处理[审阅中的性能问题](../../system_review_20261212/performance/README.md)第 2、4 节及第 3 节计价口径。覆盖单核探针、DPI 导出、七个 Python 分析器和共用读取器。缓存枚举、用例驱动及架构行为由相邻记录说明。以下结果用于验证计数和工具，未重定性能基线、启动架构优化或重跑 STA。

## 修正与边界

| 位置 | 缺陷与修正 |
|---|---|
| [perf_counters.sv](../../../../perf/perf_counters.sv) | 原检查允许冲刷数量偏小，还会在 EXU 不符时输出相等。改在有效 `simend` 上按实际尾部占用检查三组守恒。解码数等于 WB 数加 EX、MEM 的非气泡槽，EXU 数等于 WB 数加 MEM 槽，译码类别之和等于解码数。取指交付等于解码、气泡、FENCE.I 丢弃与仍在 `pc_e`、IF_ID 的槽数之和。R/W、地址区域及计时从 `I_mem_ready` 握手开始，旧笔完成可与新笔接受同拍。新增普通外设读、SDRAM 和 flash 写计数。 |
| [icache_stats.sv](../../../../perf/icache_stats.sv)、[dcache_stats.sv](../../../../perf/dcache_stats.sv) | 避免连续命中或连续同类 miss 被新请求覆盖。I 计至响应，D 缺失和 MMIO 计至缓存重新可接收。分别给出在途数与完成样本的周期和。脏回写仅在对应写缺失完成后纳入分区拆分，防止未完成开销使填充均值下溢。 |
| [dcache_axi_probe.sv](../../../../perf/dcache_axi_probe.sv) | 原探针在数据拍重读实时地址并过滤掉 0xa1 以上的 SDRAM。现锁存读写地址，按实际数据握手逐拍加 8，LAST 后重启，覆盖 0xa0000000 至 0xa7ffffff。每方向超过 20,000 拍会标明截断。只适用当前单笔、64 位缓存行突发和同源 AW/W 发起约束，未验证多 ID、窄拍或乱序响应。 |
| [trace.cpp](../../../../../csrc/trace.cpp)、[soctest.cpp](../../../../../csrc/soctest.cpp) | 仅配置环境变量时打开对应输出。`CACHESIM_TRACE` 仍为 F/R/W，新增独立 `RETIRE_TRACE`，按与 DiffTest 相同的有效上升沿 WB 事件输出 `F 32位十六进制PC`，保留相邻同址事件。打开、写入或关闭失败以及与输入镜像、REF 或另一 trace 重名时退出 2。请使用独立新路径，已有普通输出文件按写模式打开。 |
| [amat_report.py](../../../../perf/amat_report.py) | 拒收失败标记、缺项、重复终态、计数不守恒、分区总和矛盾及无有效延迟检查的日志。仅认有模拟时间戳的 DUT GOOD，NEMU GOOD 不代替 DUT。要求一个仿真和完整新字段，旧日志、含预期 BAD 的用例和直通延迟违例不进入该报告。只有 APB 事务而 AXI 无流量可通过，不表示覆盖了 SDRAM。 |
| [b4_quant_eval.py](../../../../perf/b4_quant_eval.py)、[branchsim.py](../../../../perf/branchsim.py)、[store_path_analysis.py](../../../../perf/store_path_analysis.py) | 校验取指和 WB 为不同文件、WB 地址能在对应 32 位 objdump 中找到且按序出现在取指流中。分支模型从当次流求气泡，提供 `--perf-log` 时核 WB 数、终止 PC 与取指请求数后才估算加速与 IPC。方向无法确定时拒绝估算。写请求多于或少于可配对的 WB store 都报错，去掉猜测 sw，零写入返回 n/a。 |
| [trace_reader.py](../../../../perf/trace_reader.py)、[trace_locality.py](../../../../perf/trace_locality.py)、[trace_compress.py](../../../../perf/trace_compress.py)、[ctr_trace_plot.py](../../../../perf/ctr_trace_plot.py) | 严格检查读取范围内的 F/R/W、八位地址与行结束符，过滤和限制行数单列。压缩与通用压缩器的往返错误均非零退出。`PERF_CTR_TRACE` 及控制台进度在下一上升沿更新前采样，分别对应累计完成的 10 万和 500 万整数倍周期。原进度标签重复显示 4,999,999。绘图检查表头、单调性和类别总数，支持单点和短窗口，IPC 仅覆盖最后快照以前。 |

`PERF[ebreak]` 使用终止沿更新前周期并含当次 WB。`PERF[final]` 多一个周期，WB 不变，AMAT 报告用后者。取指 AMAT 用完成命中周期和加完成缺失周期和，再除完成请求数。缺失已经按全程计时，直接加命中延迟会重复计价。TMT 用 I 缺失、D 读缺失、D 写缺失三个周期原值求和，已包含回写。D MMIO 单列，D 命中时长未记录。各项与流水可重叠。译码分类里的 branch 按控制字重定向归类，条件分支方向另按指令编码统计。

## 复测方法与证据

在仓库根运行，已有编译器、Verilator、NumPy、Matplotlib 和 GNU RISC-V objdump。脚本在临时目录构建独立探针或调用现成仿真器，无项目自动提交步骤。第二条使用本轮隔离集成构建的 `DIFF=1 WITH_TRACE=0 PERF=1 PERF_R45=1` 产物，替换为对应临时目录中的实际路径。不要加 `python -O` 运行测试驱动。

```bash
rec=npc/verif/records/process/system_repairs_20261212/performance
python3 -B "$rec/probe_smoke.py"
python3 -B "$rec/tool_smoke.py" /tmp/ysyx-final-1212/release/npc/build/ysyxSoCFull "$rec/../integration/ref.so"
python3 -B npc/verif/perf/amat_report.py "$rec/../integration/release-sdram.log" sdram
```

[独立探针实验](probe_smoke.py)先 lint 实际 RTL 与 bind，再在临时目录用定向驱动替换 bind。Verilator 5.050 通过。正例 deliver=4、decode=1、bubble=0、discarded=1、tail=2。多交付一条或额外注入一个气泡时，各只触发一次 `PERF-CHECK FAIL fetch`。另验证以下项目。

- I 连续 3 命中收齐 3 个样本。D 连续读缺失、连续写缺失、连续 MMIO 各两笔，握手前保持请求没有增加记录。输出 R 两条、W 四条。完成的写缺失计 3 拍，其中回写 2、填充 1，未结束的回写没有改变分区均值。
- 读地址先握手、写地址与首拍同握手，随后令实时地址归零。DCR 依次记录 a1000020、a1000028，DCW 记录 a7000040、a7000048。100 个 CSV 整窗和两次控制台累计标签 5M、10M 均通过。
- 同一 WB PC 连续输出两次，没有去重。未配置 trace 时可运行。缺失父路径、三路分别指向 `/dev/full`、两个输出同名、覆盖输入六个负例均退出 2。

[工具与真实 SoC 实验](tool_smoke.py)用 `rv64ui-p-add` 同时导出三路数据，实跑四种写失败均退出 2。单次正例接纳，20 个负例全部被拒，含 GOOD 后失败、不同终止原因、整次拼接、重复 final、丢字段、错误计数和错误延迟。取指/WB 对齐、分支与零写入统计、三种图形/数据输出、空及单点/两点/重复周期 CSV、合成 sw 配对和缺失/多余写、错流及坏记录均符合预期。向解码器和通用解压器分别注错，即使被测命令加 `-O` 也均以 2 退出。

| 实测输入 | 结果 |
|---|---|
| rv64ui-p-add | final 296,548 周期，WB 508。F 534 中命中 480、缺失 54，I 缺失总和 296,004，AMAT 555.21。WB 508 条均按序匹配。条件分支 75 条，taken 21、not-taken 54，JAL 1，与 SV 相同。模型按一拍估 22 个气泡，实际 bubble 24，另有 2 个尾槽，不能将 26 个未匹配槽全算作误预测。 |
| rv64ui-p-sw | final 308,040 周期，WB 588，40 条 W 与 40 条 store 对齐。全是 SRAM 直写，cacheable 模型写命中、缺失均为 0。 |
| rv64ui-p-fence_i | 477 个交付等于 357 个解码、116 个气泡、2 次丢弃和 2 个尾槽之和。 |
| CPU mem-test | final 21,251,747 周期，WB 2,572,464，进度标签为 5M、10M、15M、20M。I miss 21 中有 1 笔在途。TMT 17,915,177，D MMIO 另计 7,158。 |
| SDRAM heap 集成日志 | final 980,204，I 完成缺失 20、在途 1，D 写缺失 128。D 写缺失总和 455,883，比 3561×128 多 75 拍，验证截断均值不宜反推总和。TMT 565,584，D MMIO 另计 7,158。AXI 512 个 R 拍且无 B，不据此认定写回覆盖。 |

工具实验所用 SHA-256 由脚本启动时打印。最终复测 RTL 为 `176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531`。SoC 为 `187dbad5a8e5eab191156084a8c706de04f563d94eb4a90b62ece58311cb71e9`，REF 为 `e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972`，add 镜像为 `e5b8bf7273b1b9e6f069a51a8ae1ced6cea6ffe2f305522131752a18ffc3d1a8`。不依赖保留旧临时产物，上述实验可在同配置重建后重跑。

另以 `parse_log` 读取集成已有日志。P9 和 CPU 均复核了最终 RTL 与上一轮的逐项结果，接纳判定、周期、WB、取指交付、I 在途缺失、TMT 和 D MMIO 总和一致。样本表中的 SDRAM 单例来自先前独立集成日志。[最终整机](../integration/README.md)另重跑该例和 AMAT，计数一致。P9 的 66 条 ISA、7 条 CPU 均接纳，GPR 与 PC 两个 DIFF ABORT 均拒收。CPU 套件 36 条正例接纳，预期 BAD 的 wrong 拒收，与用例驱动判定其负控成功并存。加上 SDRAM 单例，本地 `samples.tsv` 保留 113 个输入摘要及判定，部分程序重复，不是 113 个独立功能场景。该表和集成日志属于默认忽略的生成物，提交不代表备份。

## 剩余限制

PERF-CHECK 由分析器判定，不能只靠仿真器退出码。日志解析也不能代验外层进程退出码、镜像与构建身份。WB 事件含陷入，不能用作严格架构 instret。PC 贪心对齐无法排除同址事件混淆或等长错流，store 宽度仍按反汇编顺序近似，不覆盖自修改或合法取消。启发式、预测和 RAW 模型均非实测加速。尾窗未补齐，短仿真没有 CSV 数据行时应改看 final。多核、压缩指令、多发射、多笔在途、总线次序重排和一致性事件仍需独立事件标识及新判据。
