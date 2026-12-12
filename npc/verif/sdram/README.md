# verif/sdram —— SDRAM AXI 控制器定向回归

现行 `run.sh:7–17` 以 32 位 AXI BFM 直驱 `sdram_top_axi`、控制器和颗粒模型，适合定位读返回与数据损坏。脚本没有编入 `axi64to32.v`。下面保留 P-D 的两条历史根因，其中第 2 条须由含宽拆桥的独立测试或 SoC 路径验证。

## P-D 历史根因与当前覆盖边界

1. **突发读背靠背**（`sdram.v` 读输出）：READ 每 2 chip cycle 一次，旧的
   "预取+保持 2 cycle" 实现会被下一拍命令清掉 `rd_pend` → `arlen>0` 的读每隔
   一拍返回 0。受害面：可缓存 SDRAM 的 32B refill（bf/15pz 数据错）、
   axi64to32 拆出的 2 拍 64bit MMIO 读（`ld` 高半字丢失）。
   修复：CAS 流水线（`RD_DELAY=2`，逐拍无缝衔接）。
2. **FIXED 单拍宽拆**（`axi64to32.v`）：dcache MMIO 的 `ld/sd` 是
   size=3、len=0、burst=FIXED 的 64bit 单拍；拆成两拍 32bit 时若沿用 FIXED，
   从端两拍落同一地址 → 高半字覆盖低半字（`sd` 后 `ld` 得 0）。
   修复：宽拍拆分强制 INCR（`out_arburst/out_awburst = wide ? 2'b01 : in_*`）。

## 运行

```bash
cd npc/verif/sdram && ./run.sh
```

覆盖：A 突发写+单读 / B 单写+突发读 / C 单写+单读 / D 突发写+突发读 /
E 写-读-写-读交替 / F 16 拍长突发 / G 跨 512 列行边界。期望 `[TB] ALL PASS`。

> 说明：TB 内含 `#150000` 等待（控制器上电初始化 100us：CKE/PRECHARGE/REFRESH/LMR）。
> `sdram.v` 的 `SDRAM_MODEL_DBG` 宏（默认关）可打印颗粒侧 ACT/WR/RD/PRE 逐命令现场。

## 2026-12-12 静态复核与验收限制

- `run.sh` 会清理 obj_dir。现有 `tb_sdram_ctrl.sv:143–147,213–215` 在超时、出错和成功时均调用 `$finish`。必须同时检查构建和仿真状态、A 到 G 七个场景、唯一 `[TB] ALL PASS`，并拒绝 MISMATCH、FAILURES 和 GLOBAL TIMEOUT。日志检查本身无法补齐下列覆盖缺口。
- `in_rready` 恒为 1，但 `do_read` 在记录一拍后又等一个上升沿，下一次循环再等一次，见第 45、119–129 行。若从端连续两个周期交付，第二拍可能已被接受却未采样。B/C 使用重复数据，E 在第二次写读前没有检查第一次读回，见第 165–197 行。当前检查还未核对 RLAST、响应码与返回 ID。
- 建议按每拍握手记录序号和数据，逐笔比较两轮读结果，补连续返回、随机停顿、错拍、缺拍和故意错值。另在宽拆桥前输入 size=3、len=0 的 64 位 FIXED 读写，桥后检查 size=2、len=1、INCR、地址与字节掩码，并核对重组及唯一完成响应。以上为待执行回归。
- 见[静态验证附录](../records/process/system_review_20261212/verification/README.md#bus)和 [NCR-F0005/F0009](../records/process/npc_correctness_review/FINDINGS.md)，本轮无新仿真结果。
