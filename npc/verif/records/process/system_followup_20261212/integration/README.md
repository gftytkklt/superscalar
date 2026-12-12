# 最终整机与交叉验证

2026-12-12 · [本轮补改](../README.md) · [首批修复原始记录](../../system_repairs_20261212/integration/README.md)

## 保留与更新

- 默认 [NPC](../../../../../build/ysyxSoCFull) 从 187dbad5 更新到 56d7d011。更新前用首批清单核对旧宿主、配置及 REF，并保留逐字节相同的[修复前宿主](backups/ysyxSoCFull)。当前 [70 项输入](inputs.sha256)不含 Python 字节码，配置、宿主及 REF 分见[当前清单](installed.sha256)。旧记录中的 installed.sha256 仅标识历史状态。
- [首轮修后模型](../rt/README.md)为直通 61b38026、R45 8ba8e068。最终仅改 SDRAM 仿真探针，重建[直通 79c3f608 与 R45 56d7d011](models.sha256)。默认配置 DIFF=1、PERF=1、PERF_R45=1、WITH_TRACE=0、WITH_SDL=0，未改配置或参考库 e43d0863。这里只更新默认可执行文件，未覆盖客体盘或预编库。
- 通过[隔离构建](models.py)生成二进制，再以[交叉验证脚本](cross.sh)执行。CPU 流程复用[首批构建脚本](../../system_repairs_20261212/integration/regress.sh)，缺少仓库级课程钩子，不在原仓库调用 sim。该独立重建的 R45 为 5ba125cb。已比较两份配置及 70 项相同输入，不将不同哈希合并为一个二进制。

## 最终探针版本的结果

| 验证 | 结果及证据 |
|---|---|
| R45 对拍、直通关闭对拍 | [开启](logs/on.log)和[关闭](logs/off.log)各 PASS 66，SKIP 1，FAIL、超时、未判定、性能非法均为 0。rv64ui-p-ma_data 依旧因未实现数据非对齐异常跳过 |
| [P9 参考模型](logs/p9.log) | 66 个 ISA 和 7 个 CPU 正常例通过。分别注入 PC 和通用寄存器错误，均触发 DIFF ABORT。与上述用例有重叠 |
| [CPU 全套](logs/cpu-summary.log) | 36 PASS、wrong 为预期 XFAIL。[4 KiB SDRAM 堆](logs/heap-amat.log) 980,204 周期、321,712 次退休。另以 [16 半周期](logs/stop.log)故意截断，make 层报告 dummy ERROR |
| [裸机探针](probes-final.tsv) | 用最终两个模型完整重复[原 147 项](../probes/README.md)，比较前六列的名称、运行版本、镜像、终态、退出码和 EBREAK 周期，全部相同。原始日志因探针变更单独保存。未出现 SDRAMPROBE 报警 |
| [RT 启动](../rt/README.md)、[板卡](../board/README.md)、[性能](../perf/README.md) | 最终两版 SDRAM 整机再次走完 11 条，NVBoard 重验两种启动和长短 fill，7 组堆用例核对从端读写拍。首次版本和最终版本按各组件分开统计 |
| 直接执行默认路径 | [add](logs/installed-add.log)、[mtime](logs/installed-mtime_probe.log)、[CLINT](logs/installed-clint_probe.log)、[MEPC](logs/installed-regression.log)均返回 0，双端同址 GOOD 且 3 条 PERF-CHECK 成功。[主动中断](logs/installed-limit.log)返回 3，未到终点 |

[原始日志压缩包](raw-logs.zip)包括 358 个日志、状态和清单文件，含有界形式化、预期失败及逐项 CPU、ISA、P9 结果。另有[最终裸机日志及镜像](probes-final.zip)。保存的中间目录名只标明运行现场，复跑需要新目录。以下命令在工程根执行。

```bash
set -e
f=npc/verif/records/process/system_followup_20261212
sha256sum --quiet -c "$f/integration/installed.sha256"
sha256sum --quiet -c "$f/integration/inputs.sha256"
w=$(mktemp -d)
unzip -q "$f/integration/probes-final.zip" -d "$w/captured"
python3 -B "$f/probes/run_probes.py" --out "$w/captured" --check-logs
python3 -B "$f/integration/models.py" "$w/models"
bash "$f/integration/cross.sh" "$w/suite" "$w/models"
python3 -B "$f/probes/run_probes.py" --out "$w/probes" \
  --before "$f/integration/backups/ysyxSoCFull" \
  --r45 "$w/models/r45/ysyxSoCFull" --fast "$w/models/fast/ysyxSoCFull" --jobs 6
```

最后三条使用本机现有工程、工具链、历史记录与镜像，执行新仿真，不改默认宿主。日志目录、内嵌路径及工具版本均可能改变产物哈希。重放时需结合镜像身份、计数、错误判据和同址终态判断。
