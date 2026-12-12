# SDRAM 控制器与 AXI 宽拆桥定向回归

从工作区根目录运行，需 Bash、Verilator 与 C++ 构建工具。脚本为每次运行创建并清理独立临时目录，不读写本地 `obj_dir`。构建、仿真或日志判定失败时返回非零。

```bash
cd npc/verif/sdram
./run.sh
```

正常结果同时满足退出码 0、唯一的 `[BRIDGE] ALL PASS` 与 `[TB] ALL PASS`、A 到 I 各运行一次且无错误标记。以下两项单独运行，预期均为**非零**退出，分别验证 E 首次读回和超时能使回归失败。

```bash
./run.sh +inject_e_first
./run.sh +inject_timeout
```

## 常规覆盖

[宽拆桥 TB](tb_axi64to32.sv) 使用可控的 32 位目标端，向 `axi64to32` 送入 64 位单拍 FIXED 事务。检查拆为两拍 32 位 INCR、地址、数据与字节掩码、末拍、响应 ID 和低半拍的错误传播。包含 AW 握手后改变地址载荷、W 先到、窄写高半字、数据与返回通道停顿。

[控制器 TB](tb_sdram_ctrl.sv) 直驱 32 位 `sdram_top_axi` 和颗粒模型，等待 150 µs 完成初始化。下降沿驱动，上升沿逐次记录握手，逐拍比较读数据、RLAST、ID 和响应码。检查未发起请求的返回、管理命令广播和连续 R 握手。需要逐命令追踪时，可给颗粒模型定义 `SDRAM_MODEL_DBG`。

| 场景 | 检查 |
|---|---|
| A–D | 突发写单读、单写突发读、单写单读、突发写突发读。每个字使用不同数据 |
| E | 同址写、读、重写、重读，两轮分别核对 |
| F | 16 拍突发 |
| G | 自 0xa00007fc 跨 512 列边界，保持在同一 4 KiB 页内 |
| H | 0xa0008000 和 0xa4008000 交替访问，两个 rank 的同位置必须保持各自的 8 个字 |
| I | 偏移 32 MiB 与容量末尾 32 字节，先停顿再释放 RREADY，并用固定种子的伪随机序列继续施加背压 |

## 适用边界

P-D 曾修复颗粒模型中相邻 READ 清除待返回数据的错误，现使用延迟两拍的 CAS 流水线。另一个历史错误是 64 位单拍沿用 FIXED，导致拆出的两拍指向同址。宽拆桥现对拆分后的宽拍使用 INCR。两个 TB 分别覆盖对应边界。

常规脚本不依赖生成顶层。生成的 AXI4SDRAM 模块连同延迟模块、宽拆桥、控制器和颗粒的独立实验见[修复与复测记录](../records/process/system_repairs_20261212/fabric/README.md)。本组只覆盖读写各单笔在途，未验收多 ID 并发、完整 Xbar 译码、核内缓存逐出或板级时序。[原静态检查](../records/process/system_review_20261212/verification/README.md#bus)和 [NCR-F0005/F0009](../records/process/npc_correctness_review/FINDINGS.md) 保留当时结论，相关审阅状态不由本组回归更新。
