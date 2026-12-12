# 缓存模型、调度断言与 Linux 启动判据修复

2026-12-12，基于独立文档提交 `06158ca` 的同轮修复。对应[性能审阅第 3 节](../../system_review_20261212/performance/README.md)、[软件审阅第 2–3 节](../../system_review_20261212/software/README.md)。本批未提交，未改 NEMU 解释器、nanos 调度策略、AM、磁盘与镜像。下文路径从工作区根起算。详细实验日志和哈希随本目录本地留存，临时副本路径只表示执行时的位置。

## 1. 缓存模型

| 位置和触发 | 原实现 | 修正与实验 |
|---|---|---|
| `npc/verif/cachesim/{cachesim.cpp,cachesim.h,main.cpp}`，48 B 行、64 组 | I3/48/1 误按 32 B 移位。对 `30000000,30000020` 报 2 miss，延迟仍按 48 B 算 | SRAM 构造、枚举、直接实例及面积输入校验二次幂，单点非法退出 1。默认 8 颗从 37 组降为 21 组。两侧仍可独立选择非二次幂的路数 |
| 跨区替换、读缺失触发写回 | 写 `80000000`、写 `80000800`、读 `30000000`，被替换的 PSRAM 脏行被收取 flash 成本 1,000，逐笔返回值漏收 | 用旧 tag 和当前组还原驱逐地址。默认成本写回 167，D 侧服务时间由 3,289 降至 2,456。再加一次命中和一次 SRAM 直达，`replay` 返回 2,466，与分项和一致 |
| `main.cpp` 的命令行、输入和跨容量基线 | 空或坏 trace 可能被忽略，单边配置回退扫描。12 颗扫描把本次最快点 8,792 标作 8 颗基线 | 逐行严格解析地址和类型，拒绝单边、矛盾总数、重复和未知参数，包括旧帮助误列的 `--set`。固定回放 I4/D4、32 B、2 路。五条样本下所有容量的校准基线均为 17,587 |
| `dse_area.py` | 面积标题 56,565 与计算不符，面积接受错误行长。校准扫描与面积报告采用不同 Amdahl 假设 | 固定逻辑项从公式输出 56,608.71 µm²。拒绝坏行、无效几何、无基线或重复配置。校准扫描使用原 E3 的 p=0.75，历史未校准扫描保留 p=0.5947，对应面积命令加 `--p-mem 0.5947`。两者均为估算，TSV 不携带负载身份 |

**复测**。在仓库根运行 `python3 npc/verif/cachesim/test_cachesim.py`。临时编译使用 g++ 13.3.0、C++17、`-O2 -Wall -Wextra -Werror`。实测几何、回写与逐笔求和、校准和未校准单点、固定基线、面积、8 个非法 trace、14 个非法选项组合、8 个非法面积输入检查通过。另用相同五条输入分别编译运行修改前后代码，按两侧行长二次幂筛选旧版校准 TSV，各组与新版输出内容集合相同。

| SRAM 颗数 | 4 | 6 | 8 | 10 | 12 | 16 | 24 | 合计 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 原实现实跑 | 8 | 20 | 37 | 58 | 80 | 136 | 276 | 615 |
| 修复实跑 | 6 | 15 | 21 | 33 | 42 | 58 | 103 | 278 |

另以本轮集成 `rv64ui-p-add` 的 534 条取指记录回放默认配置。输入 SHA-256 为 `d255bb067003d906f33c1e8f868a45e71658f1ab04c859931979e598ded8986f`，480 hit、54 miss 与该次 RTL 的 `ICACHE_STAT` 一致。该例 D 侧无样本，只核对次数。未把 r=4.5 运行与旧成本集的时间作等价比较，未重跑历史 microbench 或重启 E4。证据见 `comparison.log`、`cache.log`、`add.trace`、`add-cache.log`。

## 2. 宿主调度测试

`nemu/tests/m1_p8_fg.c` 的旧断言要求第 2 次调度选择 hello，实际 `nanos-lite/src/proc.c` 已按每 100 次中 99 次前台、1 次 hello 执行。修改测试，对三轮 F2/F3/F1 键事件检查每个槽位、前台切换、原线程上下文保存和第 100 次后的前台恢复。

在独立目录复制 `nemu/tests/m1_p8*`，引用当前 `nemu/include`、`nemu/src`、AM、nanos 和 Navy 源码，执行 `bash nemu/tests/m1_p8_host.sh`。修前 fg 断言导致退出 134，未运行 NDL。修后退出 0，CPU 中断矩阵、设备普通文件及 FIFO、调度 301 次和 NDL 计时检查全部完成。另复制 `proc.c` 将比较值 100 改为 99，用相同宿主编译参数单独链接新版测试，按预期退出 134。宿主编译仍有旧的格式串和音频 read/write 返回值警告，此次未改软件行为。见 `host-old.log`、`host-new.log`。

## 3. Linux 启动与判错

`npc/verif/linux/boot/Makefile` 为不同子目录传递实际输出路径。`run.py` 以每条命令成功为回显前提，分段检查完整目录词和脚本头，先归档配置与哈希，清理后发布 PASS。自动运行前清除上次结果和清单。以独立副本和新输出目录为实验单位。

| 检查 | 真实结果 |
|---|---|
| 默认路径副本 + 现有固件、内核和 DTB，执行 `bash npc/verif/linux/boot/run.sh --timeout 45` | 现有 native 解释器 SHA-256 `c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57` 到达 BusyBox，目录和脚本输出均实见。11 项哈希与实际输入一致。P8 原目录未改 |
| 新增 `python3 nemu/tests/m1_p8_smoke.py` | 复制输入，单独指定四个制品目录，默认 P8 镜像路径留空。真实启动和清单 11 项复核通过。随后使用受控串口响应，多行目录通过，缺目录、缺 /init 内容、归档缺配置三项均退出 1，无结果和清单残留 |
| 同一受控响应复现旧判据 | 原版漏目录仍返回 0，缺配置退出 1 却遗留 PASS 和旧清单。修复后两种误报均被拦截。缺 /init 的原判据本来也能拒绝，保留该项 |
| `python3 nemu/tests/m1_p8_console.py`，副本上直接启动 | 真实 PTY 的多命令、退格、Ctrl+]、Ctrl+C、SIGTERM 和 guest 退出共四组检查通过，终端属性、FIFO 与子进程清理通过 |
| `make -n -C npc/verif/linux/boot -o image -o nemu run` 及 `make -n -C npc/verif/linux/boot dtb`，设置独立 OUT、KERNEL_OUT、OPENSBI_OUT、INITRAMFS_OUT、DTB_OUT | 展开命令中的路径与传入值一致。未运行完整重编和 Make 交互入口 |

保留 `boot.log`、`boot-command.json`、`manifest.json`、`result.json`、`override-boot.log`、`override-manifest.json`、`linux_results.txt`、`p8-smoke.log`、`pty.log`、`paths.log` 及代码 `before.sha256`、`after.sha256`。当前结果只适用于已有 NEMU 单 hart 镜像。未证明当前源码重建后二进制等价、NPC Linux 启动、完整 Navy 兼容性或 SMP；F0031/F0071 等原移交仍按原门槛处理。
