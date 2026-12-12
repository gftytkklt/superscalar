# NPC 裸机探针修正和复测

2026-12-12 · [补改计划](../plan/README.md) · [原始反例](../../system_regression_20261212/periph/README.md) · [逐文件来源](origins.tsv) · [完整差异](test_prog.patch) · [逐次结果](outcomes.tsv) · [原始证据](evidence.zip)

**原 31 个程序在 GCC 13.3 默认 `-O2` 下全部构建。直通和 R45 各有 29 个程序正常退出，另外 2 个循环演示均达到预期引脚行为。** 两种配置均用 DIFF=1。每次正常结束须满足返回码 0、DUT 与 REF 各一次 GOOD 且退出 PC 相同、三项 PERF-CHECK 成功、无 ABORT 或提前结束。GPIO 和 VGA 只有达到指定时限、返回 3 且独立观测通过才接受，未计为 GOOD。

## 位置、原因和改动

[裸机目录](../../../../../test_prog/) 共修改 19 个 C 文件及一个小写 makefile，新增一个共用头文件。其余 12 个 C 文件和公共链接脚本保持不变。

| 位置 | 原因与修复 |
|---|---|
| [makefile](../../../../../test_prog/makefile) 第 28–51 行 | 原 objcopy 只取 `.text`，丢掉 7 个程序的 `.srodata` 或 `.srodata.cst8`。改为提取装载镜像，仅去除 `.eh_frame`，核对复位入口 `_start=0x30000000`。增加只构建的 `image` 目标，原默认 `run` 仍先构建再仿真。此处没有新增通用 C 运行时或 `.data` 初始化。 |
| 15 处 `_start` 和 `run` | 仅裸汇编引用的静态函数被优化删除，原来在 `ebreak` 前还会强制清零 a0。采用现有裸机入口约定，导出 `long run(void)`，让 ABI 将实际返回值交给 a0。逐项比较操作结果，错误返回非零。涉及下列三组及 `regression`。 |
| `cache_soc`、`memtest_soc`、`sram_probe` | 比较读回和组合值。多宽度内存测试以局部错误计数判定，保留完成标记。 |
| `flash_data_probe`、`flash_inst_probe`、`flash_probe` | 强制执行真实字节访存，校验小端拼字和复位指令。原偏移 0x1c0 超出镜像，向该地址单独链接固定值 `0x78563412`，防止零填充值混过比较。 |
| `psram_c64`、`psram_dt`、`psram_evict`、`psram_lw`、`psram_mix`、`psram_p64`、`psram_probe`、`psram_wb` | 检查 32/64 位结果、地址相关模式及回读状态。混合覆盖的高 32 位来自地址 +4，故原注释的全零异或预期有误。回写首个失败索引可为零，错误出口一律非零，并保留故障槽。 |
| [regression.c](../../../../../test_prog/regression.c) 第 14–81 行 | 先核验算术结果再复用 SRAM，检查访存、CSR 和字操作。保留写 `0xcafebabe` 紧接读 MEPC 的指令，以及随后写 MEPC 紧接 MRET 的路径。按 IALIGN=32 核对 `0xcafebabc` 和 mcause = −6。内联 MRET 显式声明 a0 和内存影响。 |
| [psram_asm64.c](../../../../../test_prog/psram_asm64.c) 第 4–18 行 | 原程序将 64 位读数当作退出码。现先逐个比较 a0、a1 的完整读数和 s2、s3 的期望，再设退出码 0 或 1。 |
| [char-test.c](../../../../../test_prog/char-test.c) 第 4–14 行 | 原复位入口写入字符 A 后直接返回，缺少调用者与终止指令。现设置栈，调用写字符函数，随后以 a0 返回值执行 EBREAK。 |
| [clint_probe.c](../../../../../test_prog/clint_probe.c)、[mtime_probe.c](../../../../../test_prog/mtime_probe.c)、[mtime.h](../../../../../test_prog/mtime.h) | 低位和高位各读一次会跨越 32 位进位。改为高、低、高三次 32 位读，高位变化就重试，覆盖 0x0200bffc 与 0x0200bff8。第二个程序还检查 16 次读数严格递增。 |

## 来源核查

[2026-10-22 NCR-U1 清单](../../npc_correctness_review/u1/runner_coverage.tsv)、[本次审阅前快照](../../system_review_20261212/inventory/worktree-before.tsv.gz)、[上次回归清单](../../system_regression_20261212/periph/inputs.json)与本轮动手前备份，原 31 个 C 文件及 makefile 的 SHA-256 四列逐项相同。入口、镜像、读值兼作退出码、计时器进位等缺陷至少在 10 月 22 日已存在。该目录由 `npc/.gitignore` 第 29 行忽略，现有 Git 历史不足以定位首次引入提交。

根仓库 `65edf6c` 的 `npc/csrc/util/probe.cpp` 第 29 行已有 a0 非零判 BAD 的契约。此前宿主修正将错误传给进程返回码，暴露了既有探针问题。上下轮 RTL 的 CLINT、MEPC 反例另用**完全相同的旧镜像**重放，不能用更改探针预期解释其消失。

## 实验和反例

[输入校验值](inputs.json)记录修复前 R45 `187dbad5`、补改后 R45 `8ba8e068`、直通 `61b38026` 和相同 RV64 REF `e43d0863`。共留存 147 次仿真，含两模型 62 次正式运行、38 次同 RTL 只读观测、32 次新旧交叉定位、7 次对照和另 8 次进位验证。真实重放采用分批执行，交付脚本重新构建的 31 份程序、两份观察模型和全部对照镜像均与实际输入逐字节相同。

- **CLINT 和 MEPC**。原始镜像在修复前模型上分别达到 2,000,000 半周期仍未结束、或在 0x300002c8 返回 `cafebabe` 与参考 `cafebabc` 不符。新探针在旧模型仍复现，MEPC 失败地址变为 0x300002e8。两种新模型对两版镜像均正常结束。观察端核对每笔 AR/R，正常两次计时共六次读，16 次采样共 48 次读。SRAM 偏移 0x88 实际为 `0xcafebabc`，后续状态和完成标记均匹配。
- **跨进位反例**。[roll.c](roll.c) 写入 `mtime=0xfffffff9` 后立即读，老式低、高各一次的 `torn` 在直通与 R45 均拼出 `0x1fffffffd`，判 BAD。共用新函数在相同初值触发一次重读，两组高低高握手后得到 `0x1000004e1` 和 `0x100001571`。这组测试依赖本次工具链与模型时序，重放时还会断言实际触发重读。
- **防止空验证**。旧 `psram_wb` 仅提取代码，写 16,384 项后只读一项就报 GOOD。把新镜像同样截到代码段，读一项即 BAD。完整新镜像写读各 16,384 项，SRAM 签名 `0xffffffffdeadbeef`。新 Flash 常量探针 4 次字节读和 1 次字读，删常量或删定址种子均 BAD。分别将两条 PSRAM 汇编存储的源寄存器改为 x0，两例都 BAD。正确镜像在退出前观察到 `0x9234567800000000` 和 `0x1122334455667788`。
- **内存与外设**。`memtest_soc` 覆盖 8/16/32/64 位共 30,720 次写及同量读，错误数 0，完成标记 `0x4d45534d`。另核对 SRAM 各槽、SDRAM 读写数、R45 长测试的 AXI 延迟等式、UART 发送字符及位宽、空闲 RX 和 PS/2。`min`、`triv_probe` 仅验启动和退出。未模拟人工按键。
- **循环演示**。两模型在 4,500,000 半周期内观察到单灯及数码管轮转。14,000,000 半周期内，640×480 渐变帧缓冲 307,200 像素零差异，直通与 R45 分别有 8、5 个完整输出帧匹配。这里检查复位释放后的 RTL 引脚。复位期间的采样与最终接收图像见 [NVBoard 验证](../board/README.md)。
- **判据反测**。额外篡改日志副本的握手、高位、访问次数、Flash 值、VGA、PSRAM 读数、UART 位宽、GPIO 轮转，八例均被[签名检查拒绝](reject.log)。

## 复测与保留

在工作区根目录执行。依赖本地的旧回归记录及其镜像包、修复前宿主、当前 REF 和现有工具链。构建脚本使用独立副本和明确目标，探针只用 `make image PROC=文件名.c`，不触发课程自动提交。

```bash
set -eu
f=npc/verif/records/process/system_followup_20261212
w=$(mktemp -d)
python3 -B "$f/integration/models.py" "$w/models"
python3 -B "$f/probes/run_probes.py" --out "$w/results" --jobs 4 \
  --before "$f/integration/backups/ysyxSoCFull" \
  --fast "$w/models/fast/ysyxSoCFull" --r45 "$w/models/r45/ysyxSoCFull"
```

仅复核保存的 147 份日志、镜像、返回码及判据可执行下列命令。

```bash
f=npc/verif/records/process/system_followup_20261212
w=$(mktemp -d)
unzip -q "$f/probes/evidence.zip" -d "$w"
python3 -B "$f/probes/run_probes.py" --out "$w" --check-logs
```

[复测入口](run_probes.py) 复用既有的进程启动与退出解析。[观察器](observe.h) 仅在隔离副本的宿主读取引脚和内部信号。`obs` 对应 R45，`fobs` 对应直通。`old-*` 表示旧程序，其中 Flash 常量和 PSRAM 回写使用上次有完整常量的镜像，`*_legacy` 为原先只提取代码段的对照。预期失败逐项检查具体错误，不以进程失败本身判通过。

完整差异包 SHA-256 为 `f444395d3b32823bccf60fd26616527f90aa4138d89d95bc32af2ea8d2629844`。已在独立修改前副本应用差异，生成的 33 个文件均与工作树相同，反向检查也通过。证据包含前后源文件、构建日志、镜像、反汇编、运行日志、校验表和脚本，SHA-256 为 `bbc42b91b6862aa170e680279ad0e7a8d39de5c5cc3ba3b75471aa5ced72c7b3`。原探针目录、差异包、压缩包及数据表受现有忽略规则影响，需要随本地记录一并保留。
