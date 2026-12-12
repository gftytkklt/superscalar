# NPC 裸机回归与引脚观测

2026-12-12 · [补测计划](../plan/README.md) · [原始 31 个程序](../../../../../test_prog/) · [复测脚本](run_probes.py) · [只读监视器](observe.h) · [逐次结果](outcomes.tsv) · [日志与镜像](evidence.zip)

**两个旧版 SDRAM 失败在新模型上消失。三个真实故障仍可复现，包括两处 mtime 高半字读挂起和一次 MEPC 对拍差异。** 原测试入口还会漏编函数、丢失常量并掩盖错误退出。以镜像和签名分开核对结果。

## 新旧模型和覆盖

原程序源码保持不变。旧 NPC 为修复前备份 `a9a2f8b7`，新 NPC 为 `187dbad5`，同为 DIFF=1、PERF=1、PERF_R45=1、无波形、无 NVBoard。两边共用当前 RV64 REF `e43d0863`。观察模型 `761d4088` 复用新模型的 RTL 对象，只在独立宿主副本读取状态。见[输入哈希](inputs.json)。旧模型的端口、终态 PC 和错误返回码有已知缺陷，只按日志对照原始行为。新模型逐例核对真实退出状态、初始化端口、DUT 与 REF 终态和性能三项检查。MMIO 仍有跳过策略，另用自校验或引脚、存储签名核实。

| 31 个原程序的实测分组 | 旧 NPC | 新 NPC | 依据 |
|---|---:|---:|---|
| GOOD 终态 | 22 | 24 | 含下述编译回退，只统计每个程序一次。7 个常量相关程序须另看完整镜像 |
| PC/GPR 对拍中止 | 3 | 1 | 旧版多两个 SDRAM 反例，MEPC 差异两版均在 |
| 读后挂起 | 2 | 2 | CLINT 的两种拆读程序，末笔有 AR 无 R |
| 返回值与数据共用 a0，DUT 报 BAD | 1 | 1 | `psram_asm64` 寄存器读数正确，未计 GOOD |
| 有限观测后主动截断 | 3 | 3 | 字符写入、GPIO 轮转、VGA 填屏。成功观测的事件另列，未计 GOOD |

原始 [makefile](../../../../../test_prog/makefile) 的编译参数可直接链接 16 个程序，其中新版 10 个 GOOD。另 15 个在 GCC 13.3 的 `-O2` 下出现 `undefined reference to run`，静态函数只被裸汇编调用。仅为这些测试副本增加 `-fkeep-static-functions`，15 个都能链接，新版 14 个 GOOD、1 个 MEPC ABORT。原 makefile 未修改。单看 24 个 GOOD 会漏掉装载错误。

### SDRAM 反例

| 原载荷 / 镜像 SHA-256 前缀 | 旧 NPC，同一镜像 | 新 NPC | 新版 EBREAK 周期 |
|---|---|---|---:|
| `sdram_rank_probe` / `862b66cb` | PC `0x30000074`，a5 期望 `0x11110807`，读到另一 rank 的 `0x22220807` | 同一偏移读回正确，8,192 读及 8,192 写，7,936 个 AXI R 拍、960 个 B | 7,453,789 |
| `sdram_ext_probe` / `19c545a4` | PC `0x30000100`，a2 期望 `0x7`，读到 `0x807` | 四区间各 16 KiB 通过，16,384 读和 16,384 写，16,128 个 AXI R 拍、1,984 个 B | 14,785,416 |
| `sdram_probe` | 三个数据字自校验通过 | 三个数据字自校验通过 | 36,523 |

两项旧失败均打印 DIFF ABORT 却退出 0。新模型同址读回日志可见 `0xa0002018` 的 64 位数据为 `0x1111080711110806`。两项扩展实验的 AXI 等式违例和 burst mismatch 均为 0。实际生成顶层中的跨 rank 写回得到验证，仍未排除合法区间之外的译码别名。

### 现存缺陷与单变量对照

- `clint_probe`、`mtime_probe` 先读 `0x0200bff8`，再读 `0x0200bffc`。新模型只读记录依次出现 AR、R、AR，随后在 `SIM_END=100000` 前没有第二次 R，宿主返回 3。只把读取函数改成一次 64 位 LD 的载荷在两版均正常退出。新模型前者验证两个值递增，后者输出 16 个严格递增的时间戳。与[既有 0x02004004 和 0x02004008 发现](../../system_repairs_20261212/core/README.md)同类，本次未改变访问语义。
- `regression` 把 `0xcafebabe` 写入 MEPC，PC `0x300002c8` 的读回值分别是 DUT `0xcafebabe` 与 REF `0xcafebabc`。在写和读之间插入 12 条 NOP 后 PC `0x300002f8` 仍有相同差异，故不能只靠改变旁路优先级解决。将写入值改成四字节对齐的 `0xcafebabc` 后两版均通过，观测到末项 `0x41`。对应 [NPC CSR](../../../../../vsrc/ysyx_22040750.v) 的 `MEPC: mepc <= I_wr_data` 和 [NEMU](../../../../../../nemu/src/isa/riscv64/reg.c) 的 `value & ~3ull`。后续修订应联查连续读、延后读、MRET 及前递。同一测试另有注释将写入的 -6 误写为 -5，实际值为 -6。
- `psram_asm64` 在 EBREAK 时 a0/a1 仍分别为 `0x9234567800000000`、`0x1122334455667788`，对拍无差异。REF 打印 GOOD，宿主报 BAD，修复版退出 1。加比较后用独立状态码退出的定位载荷在两版均 GOOD。
- `char-test` 原始入口发出 A 后执行 ret，未提供合法返回目标或 EBREAK，达到 50,000 半周期时主动停止。仅将尾部改为清零 a0 后 EBREAK 的副本在两版均通过。

### 防止镜像导致假通过

原 objcopy 只提取 `.text`，七个 ELF 还使用 `.srodata` 或 `.srodata.cst8`。分别在同一副本保留常量再次运行两版，对新模型额外重放两类镜像并比较最终 SRAM、寄存器及访存数。对四类错误终态之外的载荷做功能判断时，使用保留常量且核过签名的结果。

| 源程序 | 仅 .text | 保留常量后的证据 |
|---|---|---|
| `flash_data_probe` | 直接加载的字是 0，仍报 GOOD | SRAM 偏移 0xa08 的低字为 `0x78563412` |
| `psram_dt`、`psram_mix` | 首个标记分别变为 0 | 标记 `0x1111111111111111`、`0x2222222222222222` 恢复。mix 再按两次 32 位覆盖的实际大小端计算 16 个异或值，不能套用注释的全零预期 |
| `psram_p64`、`psram_probe` | 第二个 64 位模式变为 0 | 分别核对拆分的六个字和完整五个 64 位值，均含 `0x9234567812345678` |
| `psram_evict` | 填充常量丢失，驱逐路径仍可能通过 | 恢复 `0x5555555555555555` 的填充，强制驱逐后签名 `0xffff0000` |
| `psram_wb` | 写 16,384 项后只读 1 项，失败槽为 0，却报 GOOD | 写读各 16,384 项，签名 `0xffffffffdeadbeef`。EBREAK 从 11,944,600 周期变成 18,923,672 周期 |

另核对 `cache_soc`、`sram_probe`、`psram_c64`、`psram_lw` 的逐字 SRAM 内容。`memtest_soc` 执行 8/16/32/64 位四轮，PSRAM 读写各 30,720 项，错误数为 0 且有完成标记 `0x4d45534d`。`flash_inst_probe` 与镜像头逐字节比较。`flash_probe` 读取的偏移 0x1c0 超出原文件，故另把该处填为四个已知字节，验证读回和小端字。`min` 与 `triv_probe` 只验证最小启动及退出。

### 外设与展示程序

- `gpio_probe` 校验读写及空闲拨码。`gpio_demo` 在 4,500,000 半周期内观察 LED 单灯从 1 到 0x400，低有效数码管段码随 `12345678` 轮转并返回该序列。无窗口，未注入人工拨码。
- `ps2_probe`、`uart_rx_probe` 检查空闲输入。`uart_tx_probe` 观察到 UART FIFO 字符 A，串行输出翻转相对拍为 0、16、32、112、128、144，对应 16 拍每位的 0x41。原始和额外等待 256 条 NOP 的载荷结果一致。
- `vga_probe` 检查像素覆盖与读回。`vga_fill` 截至 14,000,000 半周期，640×480 帧缓冲的 307,200 个像素全部符合渐变公式。复位释放后对有效区的 RGB、有效信号与同步信号逐拍检查，5 个完整输出帧匹配。这里检查 RTL 输出端，独立的 [NVBoard 接收端检查](../nvboard/README.md)包含复位期间的采样行为，不能由此推导接收端也正确。

## 如何复测

以下在工作区根目录执行，依赖原探针、原 makefile、链接脚本、两份 NPC 以及新 REF。用新路径生成匹配的观察对象。显式目标跳过课程自动提交。脚本中 `MAKE=:` 仅替代测试 makefile 的最后一次递归 sim，所有宿主独立调用。

```bash
set -eu
r=npc/verif/records/process/system_regression_20261212/periph
work=$(mktemp -d)
export CCACHE_DISABLE=1
make -C npc BUILD_DIR="$work/model" DIFF=1 WITH_TRACE=0 PERF=1 PERF_R45=1 \
  VERILATOR="verilator -j 4" "$work/model/ysyxSoCFull"
python3 -B "$r/run_probes.py" --obj "$work/model/obj_dir" --out "$work/results" --jobs 4 --reproduce
```

`--reproduce` 要求本次各项成功、异常和负对照按记录出现。普通模式保留已知故障的非零退出，避免将问题重现视作系统全部通过。若只需独立生成 GPIO、VGA 的原始镜像，以下命令可直接使用。

```bash
set -eu
work=$(mktemp -d)
mkdir -p "$work/npc/test_prog" "$work/npc/scripts"
cp npc/test_prog/{makefile,gpio_demo.c,vga_fill.c} "$work/npc/test_prog/"
cp npc/scripts/linker-soc.ld "$work/npc/scripts/"
export NPC_HOME="$work/npc" CCACHE_DISABLE=1
make -C "$NPC_HOME/test_prog" MAKE=: PROC=gpio_demo.c run
make -C "$NPC_HOME/test_prog" MAKE=: PROC=vga_fill.c run
sha256sum "$NPC_HOME"/test_prog/build/*.bin
```

GPIO 与 VGA 镜像 SHA-256 前缀为 `d5e69a02`、`958c38be`。本机分批启动 62 次基础新旧对照、14 次含常量重测、16 次新旧定位载荷、46 次只读重放，共 138 次。复测脚本重建的镜像和观察模型与实际运行版本逐字节一致，统一判据重新读取全部日志。`pre/post` 为原始两端，`data-pre/data-post` 为常量重测，`obs` 为完整程序只读观测，`text-obs` 为仅代码段的观测。另在日志副本注入错误像素数、错误 Flash 签名、错误 UART 位宽、BAD 终态、虚假 CLINT 返回，[五项负控](negative.log)均拒绝。

原始记录包包含 138 份运行日志与返回码、编译日志、反汇编、镜像和判据脚本。SHA-256 为 `f6c3b6da4850c035298b0e13cc5ac79c378cb989a200bb45e49de891eb7401ca`。压缩包及输入清单等为本地忽略资产，单独的根仓库提交不含这些输出。
