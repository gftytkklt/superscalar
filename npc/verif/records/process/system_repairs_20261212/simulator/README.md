# NPC 宿主与参考模型修复实测

> 本页的 38f56bce 是首轮集成模型。中断等待边界补正后，最终 NPC 187dbad5 与 REF e43d0863 重新完成宿主、整机与注错试验，见[最终集成记录](../integration/README.md)。

2026-12-12。按[本轮修复计划](../plan/README.md)复核[静态审阅](../../system_review_20261212/simulator/README.md)、[NCR-F0015 至 F0017](../../npc_correctness_review/u1/HOST_BUILD_REVIEW.md#ncr-f0015)。本页记录本次真实运行，保留历史审阅当时的结论。全套 CPU、ISA 和默认文件更换记录由[集成结果](../README.md)汇总。

## 模型身份

下表为实验输入的 SHA-256。原始文件取自修复前的本地默认路径，实验使用副本。运行与编译在独立目录完成。

| 文件 | SHA-256 |
|---|---|
| 旧 NPC | `a9a2f8b7b76fe71149ad493feea44b3e4dcaad632578af8691ffd0ecc9274595` |
| 旧 NEMU REF | `2ae21a862cbd667658efbb8bf465df9d2e197cb84e777ab925fe86adef4f79ce` |
| 当前 RV64 REF，隔离构建后用于集成 | `e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972` |
| 中间 SoC，DIFF 开，PERF 关，宿主先行验证 | `260ffba7d24ce556d3015c23fee87a742bbdab4b53463a1d830c531c75c85589` |
| 集成 SoC，DIFF、PERF、PERF_R45 开，WAVE、WITH_TRACE、WITH_SDL 关 | `38f56bce5f15fc4d7b66d309ba7ea046e614c1884119243a94bc2b1c4f0e1576` |
| 同轮 DIFF、PERF 均关 | `47db7e64670b1d28b94cbd671b3d8bba78aa7b2b6883f87f10fbe06d45680780` |
| 集成 P9 另行构建的 REF | `ffd30532beede1fee0938cfd1325080e59444dc7dd562dfc4cc7f0945e0d3b30` |

两份新 REF 使用 `riscv64-ref_defconfig`。`ref.config`、`ref.autoconf.h` 和 `.text` 逐字节相同，代码段 SHA-256 为 `f0d14c0a54a7a0a2d2bbc22ccb728c5f3e5210611fa838b4200ee3ed83fd83d6`。ELF 内含不同编译时间、构建目录和 build ID。native 配置及可执行文件哈希仍与[审阅基线](../../system_review_20261212/simulator/README.md#elf-pair)一致。

## 复现结果和修复位置

| 触发条件 | 原版观测 | 修复后观测 |
|---|---|---|
| `dummy` 与 `wrong` | 两次初始化端口样本为 1831563962、692671162，宿主报告 PC `0x300000bc`、REF 为 `0x300000c0`。GOOD 与 BAD 都返回 0 | DIFF 开时端口恒为 0，两端 PC 都为 `0x300000c0`。GOOD 返回 0，BAD 返回 1。DIFF 关也正确区分 |
| 读 MROM 首、尾字，按位或后用 a0 退出 | 空指针，SIGSEGV，shell 状态 139 | 两个字都为 0，PC `0x30000014`，DIFF 开关两种模型均返回 0 |
| 对 `rv64ui-p-add` 单独翻转比较包 PC 或 t0 的 bit 2，两侧共用新 REF 与故障包装库 | 两次首条指令均打印 DIFF ABORT 却返回 0 | 在 `0x30000000` 分别报告 PC 或 t0 差异，均返回 1，无宿主成功标志 |
| `SIM_END=2` 或不存在的镜像 | 前者返回 0，后者仍进入 DIFF 初始化并可因限时返回 0 | 主动停止返回 3，缺文件返回 2。另用原地跳转循环验证运行中限时，`t=20000` 返回 3 |
| 伪造同拍 EBREAK 与 Verilator 结束标志 | 历史代码在 DPI 内先报告终态，未对旧模型注入此例 | 将集成模型对象重新链接，仅包装 `sim_end`，先触发原回调再置 `gotFinish(true)`。REF 已报 GOOD，宿主无 HIT 终态，返回 1。此例检验分支优先级，未触发真实总线看门狗 |
| 旧库注入 M 机器定时中断 | P9 新判据读到 PC `0x80000004`，没有到 `0x80001000`。CRP-F0116 独立见证在 `0x80000080` 注入，下一条加 2，标记为 258 | 新库直接到处理函数，执行加 1，读取 mepc 为中断返回地址。另复测 37/37 通过，含 M/S/U、委托开关、直接/向量入口、IRQ 5/9、异常 9 和单独 IRQ 7 |
| Spike 初始化函数返回后访问 MMU 配置 | ASan 在 `mmu.h:279` 报 `stack-use-after-return`，指向 `difftest.cc:105` 的 cfg | 配置与模拟器同寿命，ASan 通过。对齐读写往返通过，错位 load/store 分别抛出预期异常，原数据保持不变 |

- `npc/csrc/util/probe.cpp` 的 DPI 回调只记结束请求。`npc/csrc/soctest.cpp` 在上升沿求值及差分检查后，核对有效 WB、EBREAK 指令和 a0，最后统一结束。仅正常 GOOD 可返回 0。调试限时返回 3，不能据此裁定 RT 或 Linux 是否抵达阶段观察点。
- `npc/csrc/util/memory.cpp`、`npc/csrc/include/memory.h` 固定 16 MiB flash 未装载尾部及 4 KiB 未编程 MROM 为零，与当前 REF 一致。镜像路径、大小、实际读取、文件结束和关闭均检查。DPI 按小端读完整字，flash 用字节偏移，MROM 用对齐后的物理地址。短读注入、预填非零后的整个尾部以及末尾合法字均验证。非法偏移 `0xfffffd` 和 `0x1000` 均返回 2。
- `npc/csrc/util/difftest.cpp` 用即刻解析检查加载结果、六个必要符号与明确的 `void (*)(int)` 调用。宿主源码此前已传 0，`nemu/src/cpu/difftest/ref.c` 源码此前也已写回异常入口 PC。两项旧产物差异通过重建消除。符号检查本身无法证明 ABI 或语义兼容。
- `nemu/tests/m1_p9_ref.py` 增加 `--npc`、实测文件哈希、真实中断处理程序和对照判据。检查固定 67 项 UI/UM 的源码名与镜像名、唯一豁免项、DIFF 开启、初始化端口、正例双端同 PC 终态、负例错误类型及退出码。禁止在 Python 优化模式下跳过断言。中间及集成模型各通过 66 项 ISA 与 7 项 CPU，按原清单跳过 `rv64ui-p-ma_data`，另两项注错均被检出。
- `nemu/tools/spike-diff/difftest.cc` 将模拟器借用的 cfg 改为静态常量。用本地已有 Spike 静态库测试。归档中 socketif 用旧 Boost 编译，测试仅在临时目录按现有头文件重编该对象并优先链接。ASan 开启栈返回检查、关闭泄漏检查。未更换默认 Spike 库，也未验收整套 Spike 对拍。

## 构建依赖

`npc/Makefile` 将本地宿主头和 Makefile 加入顶层依赖，`DEBUG_AXIDLY` 加入配置戳，默认包含路径从当前 NPC 目录解析，增加可覆盖的 `NPC_EXEC` 供 CPU runner 单独捕获进程状态。

[check_host.py](check_host.py) 用临时模拟编译器只计构建调用次数。顺序为首建、重复、只碰 `memory.h`、只开 `DEBUG_AXIDLY`、重复、只碰 Makefile。旧版累计 `1,1,1,1,1,1`，新版 `1,1,2,3,3,4`。另在集成模型副本用真实 Verilator 5.050 运行如下对照。保留原始时间戳及配置，`make git_commit= default 'VERILATOR=verilator -j 5' PERF=1 PERF_R45=1 WITH_TRACE=0 DIFF=1 WITH_SDL=0 WAVE=0 DEBUG_AXIDLY=0`，后两次把最后一个参数改为 1。四次均运行 dummy，均为 GOOD 且 PC 相同。

| 唯一变化 | 当次实际构建次数 | 模型 SHA-256 前 16 位 | 实测 |
|---|---|---|---|
| 无 | 0 | `38f56bce5f15fc4d` | 复用 |
| 仅副本 common.h 中绿色 ANSI 码 `1;32m` 改 `0;32m` | 1 | `8925f3527c39733e` | 输出颜色码同步改变 |
| 仅打开 DEBUG_AXIDLY | 1 | `860bbdd08e360ecf` | 命令含 `+define+DEBUG_AXIDLY` |
| 无 | 0 | `860bbdd08e360ecf` | 复用 |

## 根目录复测

使用现有依赖、匹配的 DIFF=1 无波形非 SDL 模型和生成对象。使用新的对象目录，原默认 obj_dir 可能仍是历史产物。`check_host.py` 共 13 项，含缺参、空路径、缺失/空/超长镜像、打不开的库和缺符号库。`check_cpp.py` 的 model 分支用 [check_memory.cc](check_memory.cc) 和链接包装测试，spike 分支编译 [spike_cfg.cc](spike_cfg.cc)。P9 使用新目录，不带 `--install`。

```bash
set -e
suite=npc/verif/records/process/system_repairs_20261212/simulator
model=npc/build/ysyxSoCFull
ref=nemu/build/riscv64-nemu-interpreter-so
python3 -B "$suite/check_host.py" --npc "$model" --ref "$ref"
scratch=$(mktemp -d)
export CCACHE_DIR="$scratch/ccache"
make -C npc BUILD_DIR="$scratch/model" DIFF=1 WITH_TRACE=0 PERF=1 PERF_R45=1 \
  VERILATOR="verilator -j 6" "$scratch/model/ysyxSoCFull"
python3 -B "$suite/check_cpp.py" model --obj "$scratch/model/obj_dir" --ref "$ref"
python3 -B "$suite/check_cpp.py" spike
python3 -B nemu/tests/m1_p9_ref.py --abi "$ref"
python3 -B nemu/tests/m1_p9_ref.py --npc "$model" --out "$(mktemp -d)/p9"
```

37 例沿用 [CRP-F0116](../../code_correctness_review/crp-f0116/README.md) 本机夹具。复制其 `local/real.py` 到新临时目录，用 `python3 -B <副本> before <旧库绝对路径>` 及 `python3 -B <副本> final <新库绝对路径>` 运行。原始见证与同轮日志保留在本目录 `local/`，含 `pair.log`、`host-final.log`、`abi-*.log`、`real-*.log`、`spike-old.log`、`cpp-*.log`、`base/changed/debug/again` 对应构建与运行日志。按原有忽略规则仅本机可见。

**边界**。本次未更改 33 字 ABI、MMIO 跳过策略、异常/CSR 逐条观察、RVE 与历史 AM 配置。中断验证通过 REF 公共接口直接注入，普通 NPC 仍按 PC/GPR 对拍。未验证 SDL/波形的所有参数组合、第三方依赖和工具链变化能否自动触发重建。历史模块、原子访问设备的准入与副作用契约、架构扩展仍按原计划处理。
