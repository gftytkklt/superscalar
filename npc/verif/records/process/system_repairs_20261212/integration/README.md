# 最终整机实测与两批改动的边界

2026-12-12，工作区根目录 `/home/gftyt/ysyx-workbench`。**本次修复未暂存、未提交、未推送。** 分项报告中的早期模型用于定位，以下为最终组合。

## 一、仅接入已获授权的文档提交

原仓库 `.git` 只读，创建 `index.lock` 失败。以原 HEAD 作父版本，在独立库创建 `review-docs` 提交 `06158cad58f2298466dc1684e4341f6f50228372`。28 份 README 含原工作树五份差异和两个 U1 入口。先完成该提交，后修改代码。原分支仍在 `65edf6ce7b16cff8acd478bee0e564db6177d8be`。接入前原库 diff 会同时显示两批。

[增量包](../../../../../../tmp/system-docs-20261212/review.bundle) SHA-256 为 `46101d1999c21b4ed040448ed3529867946cba36cfbc8def235aa9d8bc88b722`，同目录有 `paths.txt` 和 `review.patch`。已核验依赖、提交树、反向补丁。另在一次性仓库演练以下接入方法，核对前后选取的 105 个文档和修复文件内容完全一致，索引无暂存差异。

仅在原仓库可写、仍处于上述父版本、索引为空且保留当前工作树时，在根目录执行。`--mixed` 只前移分支并把索引对齐到文档提交，保留磁盘上后续修复。任一条件失败都停止，不能改用 `--hard` 或覆盖检出。已接入就跳过。本次未在原库执行这一步。

```bash
test "$(git rev-parse HEAD)" = 65edf6ce7b16cff8acd478bee0e564db6177d8be &&
test "$(git branch --show-current)" = boot_linux &&
git diff --cached --quiet &&
git bundle verify ./tmp/system-docs-20261212/review.bundle &&
git fetch ./tmp/system-docs-20261212/review.bundle refs/heads/review-docs &&
test "$(git rev-parse FETCH_HEAD)" = 06158cad58f2298466dc1684e4341f6f50228372 &&
git reset --mixed -q FETCH_HEAD &&
git status --short --branch
```

另存 [am-kernels.patch](am-kernels.patch) 和 [ysyxSoC.patch](../fabric/ysyxSoC.patch)，两者均通过当前嵌套树反向 `git apply --check`。前者 SHA-256 为 `e29d672b73e568c14d3befc2cc0416ad82acef3953e34353348ee22ea8048436`。后者只含本批五文件差异，排除既有 R45 等改动。原地已修，不能重复应用。根仓库不会收录这两个库的源码增量，后续提交需分别核对。

## 二、最终整机

| 资产 | SHA-256 |
|---|---|
| 核 RTL | `176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531` |
| 开对拍、延迟比 4.5 的 NPC | `187dbad5a8e5eab191156084a8c706de04f563d94eb4a90b62ece58311cb71e9` |
| NEMU RV64 REF | `e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972` |
| 直通、不对拍的第二份 NPC | `d45aff4d32cd7bef0daed3183af98e71a6b5120e33eec3b20d9d686d765b70bc` |

- 全新副本构建，核对 `release/inputs.sha256` 所列 75 项 NPC 输入。CPU 批测 36 PASS，故意返回 1 的 `wrong` 单列 1 XFAIL。`am-kernels/tests/cpu-tests/Makefile` 从 `NPC_EXEC` 另存真实退出码，核对请求模式、初始化、唯一终态、双方 PC 与预期错误码。强制 `SIM_END=16` 跑 dummy，得到 ERROR 和非零 make 状态。见 `release/cpu.log` 与 `release-stop.log`。
- 用同一对 NPC 和 REF 再跑 P9，66 个原有 UI/UM 镜像、7 个 CPU 镜像通过，跳过 1 个。注错 PC 和 t0 均触发 DIFF ABORT 并返回 1。`release-p9/result.json` 含逐例哈希。另见[全新编译的三组 ISA](../runner/README.md)，结果存在重叠。
- 设置 SDRAM 堆 4 KiB 重编 mem-test。读写各 16,384，三项守恒通过，final 980,204 周期、321,712 次有效 WB。AXI 有 512 个读数据拍、0 个 B，本例不能证明 SDRAM 脏逐出。对 `release-sdram.log` 再跑 AMAT 工具，TMT 565,584，D MMIO 另计 7,158。双 rank 数据保持另见[控制器实验](../fabric/README.md)。
- 替换前核对上一级 `backups/` 与旧默认文件逐字节相同，保留原件。将实测 REF、配置戳和 NPC 依次放回 `nemu/build/riscv64-nemu-interpreter-so`、`npc/build/.build_cfg`、`npc/build/ysyxSoCFull`。未改 native 解释器、`.npc_config`、NEMU 原配置或旧 obj_dir。旧 obj_dir 不作本轮证据，其他参数调用 make 会触发重建。
- 默认路径复查 ABI、中断入口、宿主 13 项和构建计数 `1,1,2,3,3,4`。新编译 add 两端退出 PC 同为 `0x30000040`，EBREAK 296,547 周期，final 多一拍，计数三项通过。见 `installed.sha256` 与 `default-*.log`。二进制、日志、控制脚本和两份补丁均须单独保存。

## 三、交付前复核

按文档提交 `06158ca` 导出修复涉及的全部已有文件，在空目录应用 [root-all.patch](../changes/root-all.patch)，逐个比对 63 个已有文件和 27 个新增文件的字节及执行位，90 项一致。另检根目录及嵌套库 diff 空白、暂存区、两份嵌套补丁和现场副本。重新计算三组测试的模型与镜像哈希，核对各 67 项名单，两组 NPC 共用同一套镜像。132 个通过的 NPC 日志逐项重读唯一 EBREAK 周期及三项守恒，全部匹配结果表。P9 的 NPC、REF 哈希与当前默认文件一致。见本地 `roundtrip.log`、[逐文件哈希](../changes/sources.sha256)。

额外用最终构建的对象目录重跑 DPI 首尾与越界、短读、同拍 EBREAK 和 gotFinish 注入。模拟器拒绝坏输入，REF GOOD 和 RTL 异常结束同拍时，宿主仍按失败返回 1。见 `release-cpp.log`。

## 四、复测入口

从根目录执行。[模拟器记录](../simulator/README.md)另列 REF 重建和 ASan 实验。需具备现场 AM、CPU 与 riscv-tests 资产。使用副本隔离课程 Makefile 自动提交钩子。

```bash
set -eu
r=npc/verif/records/process/system_repairs_20261212
work=$(mktemp -d)
bin="$PWD/npc/build/ysyxSoCFull"
ref="$PWD/nemu/build/riscv64-nemu-interpreter-so"
sha256sum -c "$r/integration/installed.sha256"
python3 -B "$r/simulator/check_host.py"
python3 -B nemu/tests/m1_p9_ref.py --abi "$ref"
python3 -B - "$work" "$ref" "$bin" <<'PY'
import shutil, sys
from pathlib import Path
sys.path.insert(0, 'nemu/tests')
import m1_p9_ref as p
work, ref, binary = map(Path,sys.argv[1:])
shutil.copy2(ref, work/'ref.so')
p.regress(work,binary)
PY
bash "$r/integration/regress.sh" "$work/run" "$ref"
export AM_HOME="$work/run/abstract-machine" NPC_HOME="$work/run/npc"
export NEMU_HOME="$work/run/nemu" CCACHE_DIR="$work/run/ccache"
cpu="$work/run/am-kernels/tests/cpu-tests"
SIM_END=50000000 make -C "$cpu" ALL=mem-test ARCH=riscv64-npc \
  WITH_TRACE=0 PERF=1 PERF_R45=1 DIFF=1 BOOT_MODE=sdram-heap HEAP_SIZE=0x1000 run >"$work/heap.log" 2>&1
python3 -B npc/verif/perf/amat_report.py "$work/heap.log" sdram
if SIM_END=16 make -C "$cpu" ALL=dummy ARCH=riscv64-npc \
  WITH_TRACE=0 PERF=1 PERF_R45=1 DIFF=1 run >"$work/stop.log" 2>&1
then exit 1
fi
grep -F 'reach SIM_END' "$work/stop.log"
grep -F '[dummy] ERROR' "$work/stop.log"
```

下为同目录 `regress.sh` 全文，便于从 Markdown 归档恢复。

```bash
#!/usr/bin/env bash
# Run in a new work directory without the root course Makefile. No tracer.
set -euo pipefail
root=$(cd "$(dirname "$0")/../../../../../.." && pwd)
cd "$root"
run=$1
mkdir "$run"
run=$(realpath "$run")
export AM_HOME="$run/abstract-machine" NPC_HOME="$run/npc" NEMU_HOME="$run/nemu"
export CCACHE_DIR="$run/ccache"
mkdir -p "$NEMU_HOME/build" "$NPC_HOME/verif"
cp "$2" "$NEMU_HOME/build/riscv64-nemu-interpreter-so"
tar --exclude=build --exclude=.git -cf - abstract-machine am-kernels/tests/cpu-tests \
    npc/{Makefile,.npc_config,vsrc,csrc,verif/perf} npc/ysyxSoC/{perip,generated} | tar -C "$run" -xf -
(
  cd "$run"
  find npc -type f -print0 | sort -z | xargs -0 sha256sum > inputs.sha256
)
opts=(DIFF=1 WITH_TRACE=0 PERF=1 PERF_R45=1 VERILATOR="verilator -j 6")
make -C "$NPC_HOME" "${opts[@]}" build/ysyxSoCFull > "$run/build.log" 2>&1
bin=$NPC_HOME/build/ysyxSoCFull
ref=$NEMU_HOME/build/riscv64-nemu-interpreter-so
sha256sum "$bin" "$ref" > "$run/artifacts.sha256"
export SIM_END=50000000
RETIRE_TRACE="$run/retire.trace" CACHESIM_TRACE="$run/cache.trace" \
 "$bin" am-kernels/tests/riscv-tests/isa/npc/rv64ui-p-add.bin "$ref" > "$run/trace.log" 2>&1
make -C "$run/am-kernels/tests/cpu-tests" ARCH=riscv64-npc "${opts[@]}" run > "$run/cpu.log" 2>&1
tail -40 "$run/cpu.log"
```
