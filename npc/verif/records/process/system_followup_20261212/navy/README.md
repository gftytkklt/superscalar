# Navy 的 exec-test 按命令名重入

2026-12-12。[同阶段补改计划](../plan/README.md) · [原始反例](../../system_regression_20261212/navy/README.md)

## 结论和归属

只改 [exec-test/main.c](../../../../../../navy-apps/tests/exec-test/main.c) 第 12–15 行。用 `execlp(argv[0], argv[0], buf, (char *)NULL)` 再执行程序，失败提示同步为 `exec-test: execlp failed`，仍然返回 `EXIT_FAILURE`。保留原始命令名和计数参数。未改终端、libc、libos 或系统调用。

NTerm 启动时在无现存 PATH 的情况下设置 `PATH=/bin`。输入 `exec-test` 时，[builtin-sh.cpp](../../../../../../navy-apps/apps/nterm/src/builtin-sh.cpp) 调用 `execvp`，找到 `/bin/exec-test`，并把用户输入的 `exec-test` 保留为 `argv[0]`。旧示例把这个名字当作可直接加载的路径交给 `execl`，因而第一次进入成功，第二次找不到文件。输入绝对路径则不会触发。

[POSIX.1-2017 的 exec 接口](https://man7.org/linux/man-pages/man3/exec.3p.html)区分路径与文件名。传给 `execl` 的是路径，`execlp` 和 `execvp` 才在名字不含斜杠时搜索 PATH。含斜杠的输入按原路径处理。本地 [execl.c](../../../../../../navy-apps/libs/libc/src/posix/execl.c) 直达 `execve`，[execlp.c](../../../../../../navy-apps/libs/libc/src/posix/execlp.c) 经 [execvp.c](../../../../../../navy-apps/libs/libc/src/posix/execvp.c) 和 [execv.c](../../../../../../navy-apps/libs/libc/src/posix/execv.c) 调用 `execve`。将选择放在示例调用处即可正确支持这两种输入。程序名不保证指向本进程的真实映像，此例只按传入的命令名再次查找。

| 历史核对 | 结果 |
|---|---|
| 根仓库 `a20045f` → `1470618` | 初始化时示例已有 `execl(argv[0], ...)`。此后 NTerm 开始用 PATH 启动裸命令，保留输入的名字 |
| `36ca7b1` → [CCR-F0087](../../code_correctness_review/crp-f0087/README.md) 的 `aee3a0b` → `65edf6c` | 前者处理终端启动失败，F0087 让执行失败可见并返回非零，均保留原有路径选择。上轮修改前的代码和 `65edf6c` 逐字节相同。该问题此前已存在 |
| 独立 libc 仓库 `d923fa4` 前后及 `8101fad` | 参数和 PATH 缓冲边界修复前已有上述函数分工。四个源文件内容与 `8101fad` 一致，保留现场既有文件模式差异 |

## 真实 RV64 实验

[脚本](check_exec.py)在空目录用 `ISA=riscv64 VME=1` 重编 libc、libos 和两版示例。旧源从根仓库 `65edf6c` 读取。108 个文件的盘内只替换示例 ELF，按实际长度重算文件表并补齐到 512 字节边界。在临时目录编译 AM，为两版应用分别用对应的文件表重建 nanos-lite。NEMU 与盘中其余 107 个文件沿用现场内容。

前五项使用默认 FG_PROCESS，未给客体插桩。经 [SDL 观测器](../../system_regression_20261212/navy/observe_sdl.c) 送入 F2、真实命令和回车，核对按键入队、每轮加载入口和程序打印的命令名与参数。成功的自执行持续循环，获得四次结果后从宿主停止，不把宿主退出状态当作 main 返回值。

| 版本 | NTerm 命令 | 实测 |
|---|---|---|
| 旧 | `exec-test` | 仅 1，报 `execl failed`，重新加载 NTerm，复现反例 |
| 旧 | `/bin/exec-test` | 1 → 2 → 3 → 4 |
| 新 | `exec-test` | 1 → 2 → 3 → 4 |
| 新 | `/bin/exec-test` | 1 → 2 → 3 → 4 |
| 新 | `exec-test 27` | 27 → 28 → 29 → 30 |

以下四项用隔离的 TEST_NTERM 核心直接加载真实 `/bin/exec-test`，独立指定初始 `argv[0]` 和 PATH，避免首次终端查找遮蔽重入结果。沿用真实 libc、libos、文件查找和 ELF 加载。副本只在 `SYS_exit` 处记录 CRT 送来的状态，等于 1 才以 GOOD 结束。失败用例的 GOOD 表示检查到了非零退出码。

| 初始 argv[0] | PATH | 实测 |
|---|---|---|
| `exec-test` | `/missing` | 一次加载，打印失败，main 返回 1 |
| `/absent/exec-test` | `/bin` | 一次加载，打印失败，main 返回 1，未退回同名程序 |
| `/bin/exec-test` | `/missing` | 1 → 4，显式路径无需有效 PATH |
| `exec-test` | `/missing:/bin` | 1 → 4，能在第二个目录找到目标 |

## 复核

在根目录运行。完整复跑要求已有的 NEMU、Navy 盘及匹配文件表、源代码和本地交叉编译工具。第一条 Python 命令仅检查已记录的日志。第二条在新的临时目录重建并运行九项。

```bash
s=npc/verif/records/process/system_followup_20261212/navy
python3 -B "$s/check_exec.py" --check-logs
work=$(mktemp -d)
python3 -B "$s/check_exec.py" "$work/run"
```

本次主记录的旧、新源 SHA-256 前缀分别为 `0042ead574d6`、`21d39d9a19a7`，对应重编 ELF `926e3b5d94e5`、`fe586d77426d`，入口 `0x400076dc`、`0x40007d60`，两版临时盘 `8df35c589b90`、`0270ce394f96`。副本路径可能影响重编哈希。再在新目录从源码重复构建和运行九项，首次四个参数值、成功重入与失败状态均一致，见 `local/repeat-results.json`。首次准备脚本误把文件表注释当作记录，在启动前退出。改为跳过注释后完整执行。另对日志副本注入错误退出码、计数跳变、命令名变化、错误入口和缺失失败提示，五项均被检查器拒绝。

本地证据保存在 `local/`，包含 `results.json`、各项 `guest.log`、五组按键日志、构建日志、补丁、输入身份和 SHA-256 清单。根目录可执行 `sha256sum -c "$s/local/unchanged.sha256"` 及 `(cd "$s/local" && sha256sum -c SHA256SUMS)`。**工作区现有 ELF、安装副本、原盘和默认内核未更新**，原盘哈希仍为 `d6d7dafdc98b` 开头，直接运行它仍会看到旧行为。本次只验证了本地副本中的重建产物。
