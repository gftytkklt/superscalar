# 裸核验证纠错与实测

2026-12-12。本单元对应[修复计划](../plan/README.md)、[原微测、检查器与总线审阅](../../system_review_20261212/verification/README.md#micro)。仅处理已有验证路径，未改变 NCR、M2 或 LPR 的审批状态。

## 复测与版本

在仓库根目录执行以下命令。脚本按需复制源到新建临时目录，输出路径见首行。所有负控只改临时副本，原始源码与历史仿真目录不参与写入。日志保存在该目录的 `logs/`，模型与形式化轨迹在 `build/`。`ulimit` 仅作用于子 shell，可防止故意触发 Verilator 断言时产生 core 文件。

```bash
(cd npc/verif && ulimit -c 0 && python3 test_verif.py --formal)
```

- [复测脚本](../../../../test_verif.py)逐条检查退出码及预期失败原因。省略 `--formal` 可跳过两次求解。各控制组有的包含 15 个子用例，有的是一次构建或一个错误输入，组数不能作 ISA 覆盖率。本次共 69 组命令，29 组成功，40 组按预期被拒，脚本整体退出 0。
- [结果摘要与原始摘录](evidence/README.md)保存程序清单、仿真终止时标、失败样本、形式化任务与哈希。时标 `t` 含复位，单位是本裸核 TB 循环次数，不能直接与 SoC 半周期或 PERF 窗口比较。
- 对照版为 `65edf6c` 的代码，文档快照 `06158ca` 不变更原代码。原 RTL SHA-256 为 `beab7992c594cd0ba32cfc56cc15a787c4355f4660c84954d7052398bf4e5e74`。首轮修复 RTL `2e16f173` 通过四档各 15 例与四组 BMC/cover，另测反转断言与还原。核心修订 MTIP 边界后在新目录重新构建，以下以最终 RTL `176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531` 为准。实际裁剪输入 `vsrc_fm.v` 为 `603b25a4ac053d65addffdf41f36e6b475ec4d493948ec959c506287e567fb4a`。
- 工具为 GNU Make 4.3、Python 3.12.3、Verilator 5.050 rev `v5.050-60-g3d2421f3b`、C++ 和 riscv64-linux-gnu-gcc 13.3.0、GNU ld 2.42、SBY v0.68、Yosys 0.33、Z3 4.8.12、Boolector 3.2.4。未安装工具。需要本地的 `npc/scripts/linker-soc.ld` 和 `linker-sram.ld`，哈希见证据页。仅有 Git 快照时须检查这两个本地文件是否在场。

## 已复现的误判

在仅将 Verilator 并行度改为 4 的原版隔离副本，`make -s all TESTS=missing` 子命令报找不到 `missing.bin`，外层却返回 0。将 `tests/inst_misaligned.S` 首个 `li s0, 0` 改为 `li s0, 1`，强制进入自检失败路径。旧 `make -s run T=inst_misaligned` 打印 `0x0f000000+ 16 : 0xbad0000000000000`、`RESULT: PASS`，退出 0。

本轮在 [Makefile](../../../../Makefile) 增加回归清单检查、失败传播和依赖更新。在 [tb_main.cpp](../../../../tb_main.cpp) 和 [tb_signatures.h](../../../../tb_signatures.h) 按程序检查结束条件、写入覆盖、值、失败槽和适用的 a0。未登记镜像、无有效结束、异常结束、空或过长镜像、未知地址、错误 WLAST 均应失败。大地址区按实际映射分配 17 MiB，镜像仍限 2 MiB。早期分配仅 0x220000 字节，镜像起点在偏移 0x100000，自 0x120001 字节起会越界。未在旧模型上触发越界写。

| 复测组 | 结果与判据 |
|---|---|
| `make all`、`make assert`、`make assert-cache`、逐项 `make ptest T=<name>` | 各自 15/15，均校验完整名称与签名。错误 ebreak 使这四个入口及 `make run` 均返回 2 |
| 逐例删除成功路径最后一次写入 | 15/15 个错误镜像均被模型拒绝，返回 1。包括 `bug3_div` 的 +24 期望为零且实读仍为零，但从未写入 |
| 错误值与控制输入 | 将 `cache_data` 的第二个数减 1、单独污染 `inst_misaligned` 的 a0、`VTB_MAXT=1`、非法超时、空清单和未知签名均失败 |
| 装载与地址 | 0x120000、0x120001、0x200000 字节的填充镜像通过，0 和 0x200001 被拒。未映射的 0x50000000 被拒 |
| `make pboot` | 默认 256 字节及 `PB_N=8` 均写回零错误。默认回归在 0x0f001000 观察到写入及读请求。`PB_N` 为 0、7、4194312 均拒绝 |
| 构建 | 普通与 PMEM 模型、断言、AXI、镜像、pboot、裁剪目标补充源清单、Makefile、适用工具路径与版本、镜像链接脚本和参数的指纹。改变 linker-soc.ld 内容后把 mtime 改到 1970 年，仍触发重新生成镜像 |
| 额外定向复核 | 在另一份副本中给 `bug2_csr.S` 的 `_start` 后插入 `li t4, <地址>` 和 `ld t5, 0(t4)`。0x2ff00000、0x30120000、0x30fffff8 通过，0x31000000 拒绝。原程序 `make fst pfst T=bug2_csr` 两次均通过并生成 FST |

普通批次首错退出，两个断言批次汇总失败。单例调试仍使用 `make run T=<name>`。不同回归可传入不同 `BUILD` 目录，包括绝对路径。额外定向复核独立于脚本的组数。

## 调整测试刺激和检查器

- `cache_data`、`cache_region`、`lduse_fwd` 和 `partial_store` 将低位的 PSRAM 测试数据移至 0x80100000 一带，避免覆盖 PMEM 启动代码。`partial_store` 先用非零模式写满缓存行并回写，再用两个同组异 tag 地址驱逐，部分写后再次回写、驱逐、读回。0x80100000 行首的读请求出现在 t=103、421、708，四个 8 字节槽依次为 `1122334455667788`、`11223344deadbeef`、`1122334455667788`、`1122334455667788`。`psram_burst` 第二行改为 0x803fffe0，覆盖 4 MiB 末行。
- [断言目录](../../../../assert/) 12 个文件、15 个 module、18 处 bind、60 处 `$error`。常规 `assert` 屏蔽 cache 旁路的 3 处。`assert-cache` 全开。cache 检查按已接受请求的地址独立分类并在次拍看状态，AXI 长度由行宽得出。前递判定同时查误匹配和漏匹配。除零端口改为只读，保存请求的被除数。乘除检查有界完成、阻塞时的捕获和完整 128 位积。临时反转除零商的判据后仅 `bug3_div` 报错，恢复后 15/15。
- B 应答计数按超过 256 个未应答周期报错。独立取 `dcache_write_check.sv` 中的模块，去掉 bind，`verilator --binary --timing --assert --top top deadline.sv dcache_write_check.sv` 下复位 3 拍后保持 `b_pend=1`、`wr_issue=0`，等待 256 拍。下一拍 `b_ack=1` 通过，继续为 0 则触发 `B response pending >256 cycles`。未将监视器的等待上限当作真实设备的延时规格。
- [AXI 模块 TB](../../../../tb_axiburst.cpp) 在写出数组前查容量，每拍校验 RLAST，传输短缺时不再读取未初始化值。从端独立保存 AW 和 W，在同时、先地址、先数据三种顺序间轮换。三读四写全部通过，12 次下游写入完成。早 last、迟 last、缺少读拍、1 MiB 地址窗外读均被拒绝，还原后通过。

## 形式化与适用范围

[formal/](../../../../formal/) 四组配置分别以 BMC 和 cover 启动，输出保存在新建目录。更换为现场裁剪 RTL，避免引用历史构建。`pipeline` 从同一取指握手供给指令，按每拍有效 WB 计数，比较首条、连续及重复 PC、指令、写使能、rd、值、错位目标的 cause/tval，并在固定一拍返回的存储夹具中核对 load/store 与退休的对应关系、地址、写掩码和有效数据。首条不能跳过。参考 PC 自 0x30000000 起步，限于 mtvec 复位且不写 CSR 的子集。

| 任务 | 有界深度 | 可达性目标 |
|---|---:|---|
| div | 100 | 有符号 -5/0 完成 |
| axiburst | 35 | AR 背压、四拍读完成 |
| icache | 20 | AR 背压、有效请求返回 |
| pipeline | 12 | 首次写寄存器、至少三次提交、相邻提交、重复 PC、目标错位、store、load |

四组 BMC 通过，独立 cover 任务的 12 个目标均可达。详情见[证据](evidence/README.md)。错误注入将 `assert (wb_rd == rd)` 临时改为不等，在第 9 步产生反例，make 返回 2。样例只覆盖特定深度和约束。形式化流水线采用合法 RV64I 子集、无中断、8 字节对齐数据访问，load 按地址纯函数返回，未验证 store 之后的内存可见性。I-cache 仅缩小实例且不含 FENCE.I。裸核 TB 的内存窗口不等价于 SoC 的全部设备与译码，未独立建模 SDRAM。单例签名也不验证全部执行路径、所有断言触发或多核一致性。
