# 全树清点和证据复核方法

2026-12-12 · [返回总报告](../README.md) · [整体计划](../plan/README.md)

## 采集边界

在本轮校正前，以工作区为根，按实际磁盘目录遍历，跳过所有 Git 元数据、当次报告子树，不沿软链重复进入别名目录。普通文件逐一读取字节计算 SHA-256，链接对链接文本计算，并另查目标是否存在。不遍历工作区外 Linux 工具目录。模式和工作区跟踪口径分开。汇总包括构建产物、复制的内核源码、历史证据与第三方代码，不能把文件数当作代码审阅深度。

| 分区 | 普通文件 | 软链 | 其中根 Git 跟踪 | 复核责任 |
|---|---:|---:|---:|---|
| `(root)` | 5 | 0 | 5 | 构建/配置/导航 |
| `.agent` | 6 | 0 | 0 | 构建/配置/导航 |
| `.metals` | 5 | 0 | 0 | 构建/配置/导航 |
| `.vscode` | 3 | 0 | 0 | 构建/配置/导航 |
| `abstract-machine` | 293 | 0 | 143 | 运行库、载荷、系统与应用接口 |
| `am-kernels` | 2,486 | 4 | 0 | 运行库、载荷、系统与应用接口 |
| `fceux-am` | 1,025 | 0 | 0 | 运行库、载荷、系统与应用接口 |
| `nanos-lite` | 86 | 3 | 20 | 运行库、载荷、系统与应用接口 |
| `navy-apps` | 8,880 | 36 | 225 | 运行库、载荷、系统与应用接口 |
| `nemu` | 2,626 | 1 | 169 | 解释器、REF、Spike 接入 |
| `npc` | 108,885 | 100 | 392 | 五级核、互连、仿真和验证 |
| `nvboard` | 85 | 0 | 0 | 虚拟板级接口 |
| `out` | 7 | 0 | 0 | 临时和生成内容，仅盘点 |
| `rt` | 1,981 | 0 | 34 | 运行库、载荷、系统与应用接口 |
| `tmp` | 87 | 0 | 0 | 临时和生成内容，仅盘点 |
| `yosys-sta` | 126 | 0 | 0 | 技术库、综合与时序输入 |
| **合计** | **126,586** | **144** | **988** | 126,730 条物理路径，根 Git 文件均存在 |

随本地工作区保留 [逐文件清单](worktree-before.tsv.gz)，列为相对路径、类型、字节数、权限、SHA-256、是否根跟踪。压缩文件 SHA-256 为 `e4e0c789bf5c224d20bd89fb91434449331488b6e2bf60576214c306059d7dc1`。该大表按原规则仅本地保存。排序为 Python os.walk 顶向下，目录名排序，当前目录内先处理普通文件与软链合并后的名称排序。12 条目标缺失的软链全部是 `crp-f0006-f0007/local/compat-*` 的旧工作副本，未把它们计作现行构建输入或修复历史文件。其余链接能解析，不能保证冷启动后仍成立。

## 版本边界

根仓库 `boot_linux@65edf6ce7b16cff8acd478bee0e564db6177d8be`。起点为五份入口 README 增量和两份未跟踪 U1 报告。下表是各独立仓库在清点时的 HEAD 与 `git --no-optional-locks -C <目录> status --porcelain -uall` 行数。行数含模式变化、未跟踪文件及子模块指示，不能解读为功能差异数。

| 嵌套目录 | HEAD | 状态行 |
|---|---|---:|
| `am-kernels` | `22791cfe514a5302b17a9ede62fb27fb77576996` | 10 |
| `am-kernels/tests/riscv-tests` | `d44511022b356a341a2430cfd65f894b77c35f36` | 1 |
| `am-kernels/tests/riscv-tests/env` | `6de71edb142be36319e380ce782c3d1830c65d68` | 1 |
| `fceux-am` | `c56157ba6627ae35eb1457c365ea7e6ed125aaf2` | 250 |
| `navy-apps/apps/bird/repo` | `80f9918b032b83ef1f0e81b0356e7cb2a2dddf6c` | 21 |
| `navy-apps/apps/busybox/repo` | `dbd3b883a891f076911d752f56f7a906d5650a17` | 6 |
| `navy-apps/apps/onscripter/repo` | `5e72dbb9739ae39a3a2dc520ed89f20219e92f84` | 1 |
| `navy-apps/apps/pal/repo` | `a744ceedd5797135d045fcc2e36cfe3fda4740c0` | 101 |
| `navy-apps/libs/libc` | `8101fad4376b7df0e3ec18db2db8cfa32746ad3a` | 850 |
| `nemu/tools/spike-diff/repo` | `b3cb1ef52ba0cb1bce84135febef1c4941c5455b` | 1623 |
| `npc/ysyxSoC` | `8bbca288d0b2adf7b97f91cb41356b4150966a52` | 5 |
| `npc/ysyxSoC/rocket-chip` | `e4572b08f7530bcb469e78647795b6bb0f343e13` | 36 |
| `npc/ysyxSoC/rocket-chip/cde` | `52768c97a27b254c0cc0ac9401feb55b29e18c28` | 0 |
| `npc/ysyxSoC/rocket-chip/hardfloat` | `d93aa570806013dea479a92ba9bb33d1f2d4f69f` | 0 |
| `nvboard` | `4b11dedf1e8a568ad7f74aa68557648b679a9264` | 0 |
| `yosys-sta` | `72495ad5619a9d5053c3a2748db1b295d5df3fb4` | 0 |
| `yosys-sta/pdk/icsprout55` | `6bc74eeed6d019a46c9f00ee0d325ec6196233ab` | 0 |

## 与既有证据逐项对照

- [NCR-U1 文件清单](../../npc_correctness_review/u1/INVENTORY.md) 中 111,710 条文件/链接，791 条工作区外路径未复核。区内 110,919 条中，110,903 条同哈希，2 条经 `nemu/src/isa/riscv64` 目录软链还原到 riscv32 后也同哈希，14 条文档有增量。另按 [选源清单](../../npc_correctness_review/u1/inventory-selection.tsv) 复算 52 项全部一致。相同哈希只延续当时覆盖深度。
- [CCR P10](../../code_correctness_review/FINAL_REPORT.md) 15,240 个早期身份含排除项与缺源。按原表 path、source_sha256 比对，14,109 同值、900 变化、231 未在物理表中命中。231 中 221 是本轮排除的 Git 元数据。另 10 项中 7 项原无字节哈希，3 项是两份 resources.o 和一份 Spike 预编译头。早期清单早于 CRP 修复，不以这组差值判回归。保留的 12,665 项中两项缺源是 `fceux` 和 `navy-apps/apps/oslab0/repo`，不能用 `fceux-am` 代替。
- 用[CRP 关闭](../../code_correctness_review/repair-status/final-20261021/README.md)目录中 `protected-before.json` 对照本轮**改前**清单的 SHA 与 mode，15,171 项中 15,168 一致，另 3 项是根目录、npc、npc/verif 的 README。该清单有独立范围，未覆盖其余 README 和全体忽略项。44 条链接、10 个嵌套版本复核见[软件证据](../software/README.md)。工具逻辑、默认二进制和已验收产物仍需分别查证。
- 冷启动至少复核根/嵌套版本与补丁、RV64 选源链接、AM 与裸核链接脚本的不同路径、`.npc_config`、NEMU 配置与生成头、SoC Scala 和生成物、镜像、工具链及两端 ELF。`init.sh` 和仿真钩子会改变工作区，不用于只读复核。

## 只读复算入口

在原工作区根目录执行下列命令可核对新的工作树与改前清单。只读本次清单中记录的路径，新增项另用目录遍历与 Git 清单检查。文档校正后预计会见到文档差异。

```bash
git rev-parse HEAD
git status --short --branch -uall
git ls-files | wc -l
sha256sum npc/vsrc/ysyx_22040750.v npc/ysyxSoC/generated/ysyxSoCFull.v
python3 - <<'PYTHON'
import csv, gzip, hashlib, os, stat
from pathlib import Path
name = 'npc/verif/records/process/system_review_20261212/inventory/worktree-before.tsv.gz'
with gzip.open(name, 'rt') as stream:
    for r in csv.DictReader(stream, delimiter='\t'):
        p = Path(r['path'])
        if not os.path.lexists(p):
            print('missing', p)
            continue
        mode = p.lstat().st_mode
        if p.is_symlink():
            digest = hashlib.sha256(os.fsencode(os.readlink(p))).hexdigest()
            kind = 'link'
        elif stat.S_ISREG(mode):
            with p.open('rb') as f:
                digest = hashlib.file_digest(f, 'sha256').hexdigest()
            kind = 'file'
        else:
            print('type', p)
            continue
        if (digest, kind, oct(stat.S_IMODE(mode))) != (r['sha256'], r['kind'], r['mode']):
            print('changed', p)
PYTHON
```

## 文档清单与引用

[文档索引复核](../documents/README.md)列出活跃文档、归档与跟踪边界。旧证据按原日期保留，补注只说明现行用法和失效入口。

## 根仓库覆盖交叉检查

将 988 个根跟踪路径与上述 CCR/NCR 两份历史身份表按原路径取并集，961 项在历史表中可定位。其余 27 项逐类核对如下。进入旧表只表示有历史身份，没有自动提升内容审阅结论。

| 差集 | 数量 | 本轮处置 |
|---|---:|---|
| 根 AGENTS 与 README | 2 | 核对分工、阶段、自动提交副作用、当前架构和历史边界 |
| RT 的 README 与文档工具忽略规则 | 24 | 上游文档和 Doxygen 元数据，按来源盘点。RT 实际集成沿 BSP 与 AM 审阅 |
| `navy-apps/libs/libminiSDL/include/sdl-wav-internal.h` | 1 | 第 18–73 行解析 PCM，检查 RIFF/分块边界、padding、通道、位深、速率与块对齐，成功后转交数据。两个使用点为 miniSDL 的 audio.c:103 和 SDL_mixer 的 mixer.c:173。该实现处理首个有效 data 块，本轮未重跑音频 |

[逐路径覆盖清单](root-coverage.tsv)随本地资料保留，记录原 SHA、CCR 状态、NCR 身份类别及本轮归属。`—` 表示未命中对应历史清单。各专项只对正文列明的路径作技术判断。
