# ISA 批测、失败传播和周期校验

按[原误判](../../system_review_20261212/verification/README.md#rvcycles)复查 NCR-F0002、F0003。原 66 行结果和旧日志保留，复测在全新目录编译运行。以下从根目录操作。

## 修改和判据

- [build](../../../../riscv_tests_build.sh) 和 [环境适配](../../../../riscv_tests_patch_env.py) 在临时副本处理头文件和 NPC 链接脚本。支持初始版和已适配版，拒绝残缺的 PASS/FAIL。原上游头在 XLEN 不匹配时走 PASS，固定 RV64 测试改走 BAD。显式指定的测试名必须存在，`RVTEST_OUT` 可覆盖单独构建的输出目录。
- [shell 入口](../../../../riscv_tests_run.sh) 将返回状态交给 [Python 批测](../../../../riscv_tests_run.py)。按独立 54 条 UI 和 13 条 UM 名单核对源码、ELF 和平坦镜像。只允许带理由跳过 `rv64ui-p-ma_data`，否则必须全部运行。每批生成 `manifest.json`，含模拟器、可选 REF、头文件、逐例源码、ELF 和 bin 哈希。指定日志目录须为空，拒绝覆盖旧表。
- 开对拍前，调用 [P9](../../../../../../nemu/tests/m1_p9_ref.py) 对指定 REF 做 ABI 与中断向量见证。核对真实模式、初始化端口、DUT 与 REF 的唯一终态及数值 PC。超时、ABORT、错误退出、冲突终态均阻止整批成功。NEMU 独立执行。批测拒绝多例共写同一波形或 trace。
- NPC 功能通过后另核性能。只取唯一 EBREAK 窗口的周期。要求 final 周期加一、两处 WB 数相同、三项守恒各成功一次且日志完整。性能失败单独计 `PERF_INVALID` 并使批次非零。NEMU 不产生 NPC 性能结果。

## 本次实测

| 执行组 | 模型 SHA-256 前缀 | PASS / SKIP | FAIL / TIMEOUT / UNDET | 性能无效 | add 的 EBREAK 周期 |
|---|---|---:|---:|---:|---:|
| release-nemu | c64535dc | 66 / 1 | 0 / 0 / 0 | 不适用 | 不适用 |
| release-off，直通，DIFF=0 | d45aff4d | 66 / 1 | 0 / 0 / 0 | 0 | 67,291 |
| release，延迟比 4.5，DIFF=1 | 187dbad5，REF e43d0863 | 66 / 1 | 0 / 0 / 0 | 0 | 296,547 |

三个目录的跳过项均为未实现数据错位异常的 `ma_data`。两组 NPC 的 add 均为 534 次取指交付、508 次有效 WB、480 次 I-cache 命中、54 次缺失。原表的 480 是命中数。两个模型的延迟设置不同，不能据此归因 DIFF 的开销。P9 使用已存在的另一套镜像，统计有重叠，不累加。

```bash
set -eu
r=npc/verif/records/process/system_repairs_20261212
work=$(mktemp -d)
export CCACHE_DIR="$work/ccache" SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
python3 -B "$r/runner/check_runner.py"
TARGET=nemu DIFF=0 LOGDIR="$work/nemu" npc/verif/riscv_tests_run.sh
make -C npc BUILD_DIR="$work/off" DIFF=0 WITH_TRACE=0 PERF=0 \
  VERILATOR="verilator -j 6" "$work/off/ysyxSoCFull"
TARGET=npc DIFF=0 SOC_BIN="$work/off/ysyxSoCFull" LOGDIR="$work/off-results" \
  npc/verif/riscv_tests_run.sh
TARGET=npc DIFF=1 MAXCYC=4000000 SOC_BIN="$PWD/npc/build/ysyxSoCFull" \
  REF_SO="$PWD/nemu/build/riscv64-nemu-interpreter-so" LOGDIR="$work/on" \
  npc/verif/riscv_tests_run.sh
```

以上第三组依赖[经过复核的默认模型](../integration/README.md)。显式指定 `SOC_BIN`，避免其他构建配置替换默认文件。交叉编译器为 `riscv64-unknown-elf-gcc`，使用现场的 riscv-tests 和 env 子库。

## 反向实验

1. [6 组自动测试](check_runner.py)全部符合预期，覆盖 14 种矛盾终态、10 种失真性能输入、缺用例、非法跳过、头文件残缺或重复适配。用真实编译产物配合伪 NEMU 先报 GOOD 后报 ABORT，66 例全失败，批次非零。旧目录、已有输出文件和错误输出路径均拒绝。
2. 将 `REF_SO` 指向本批 `backups/riscv64-nemu-interpreter-so`，开 DIFF 后在 ABI 检查读到 IRQ PC `0x80000004`，期望 `0x80001000`，整批在跑首例之前停止。见本地 `old-ref/ref-abi.log`。
3. 在临时副本把适配器 `CHECK_XLEN` 的 `bgez a0, 1f` 反转为 `bltz`，只编译 npc add，用直通模型执行，得到 `HIT BAD TRAP`，PC `0x30000040`，返回 1。再从 env 子库 HEAD 提取未适配头文件运行原适配器，add 镜像与当前适配头逐字节相同，SHA-256 为 `9787edff677a2071ced9d8a556f8e316ec4b23ca72a97e92164d431f535b1fd2`。
