# 软件、系统镜像与多核启动审阅

2026-12-12 · `boot_linux@65edf6c` 和工作区实物 · [返回总审阅](../README.md)

**建议先冻结可执行文件、装载地址和通过判据，再把程序纳入多核回归。** 现有 NEMU Linux 单 hart 镜像与 Navy 整盘是两条独立路径。当前盘能按索引逐字节读出，但含目标核尚未支持的指令。现版解释器和历史 Linux 启动清单也存在版本差异。

本次静态复核涉及版本、哈希、归档、配置选源、ELF 反汇编、内存布局和检查逻辑。下文路径均相对仓库根，行号对应本轮读取时的源文件。未运行 Make、guest 或 RTL。历史动态结果引用 [CRP 最终验收](../../code_correctness_review/repair-status/final-20261021/README.md) 第 69–88 行，未重审第三方每个函数，未重开已关单元。

## 1. 先界定可复用的证据

| 复核对象 | 本次实际检查 | 证据边界 |
|---|---|---|
| CRP 关闭时的受保护清单 | 读取 `npc/verif/records/process/code_correctness_review/repair-status/final-20261021/protected-before.json`，按本轮文档校正前的截面重算全部 15,171 路径 SHA-256 和权限。15,168 项一致，差项只有根、`npc/`、`npc/verif/` 三份 README | 其中 AM 292、am-kernels 2,478、RT 554、Navy 8,858、fceux-am 250、nanos 85，六组共 12,517 项全部一致。该清单只覆盖原列名路径，不能证明未新增文件或所有分支正确 |
| 同目录 `symlinks-before.json`、`repositories-before.json` | 44 条链接按原目标、解析路径、存在性核对一致。10 个嵌套 HEAD 与原记录一致，包括 am-kernels、riscv-tests 和 env、fceux-am、Navy 的 bird/busybox/onscripter/pal/newlib、NEMU 的 spike-diff/repo | HEAD 相符仍有既存工作树差异。根仓跟踪 NEMU、AM、nanos-lite、Navy 及 RT 部分文件。RT 的 `files.mk`、`.config`、`rtconfig.h` 等不在根提交内 |
| 源码可用性 | `fceux-am/Makefile:3–18` 选本地 src 与生成 ROM。另一个入口 `navy-apps/apps/fceux/Makefile:1–6` 要求 `$(AM_HOME)/../fceux`。Navy 的 `oslab0/Makefile:1–5` 仍缺 `repo/161220016/main.c` | 两个缺源保持 [CCR 的豁免范围](../../code_correctness_review/FINAL_REPORT.md)。直接解析 oslab0 Makefile 可能触发 clone。根 `init.sh:14–38,61–70` 有写环境、提交或清理目录的分支，不能当作无副作用的恢复方法 |
| CPU 与 RT | `am-kernels/tests/cpu-tests/Makefile:9–16,29–61` 从 37 个 C 源发现测试，`wrong.c:1–3` 预期错误。原构建目录有 39 个 `*-riscv64-npc.elf`，其中 `shuixianhua`、`uart-print` 在 tests 中无同名 C 源 | 历史 CRP 两端各 36 PASS 和 1 XFAIL，RT 两端到 msh。重验按源码集合逐例核对，拒绝漏项、重复、XPASS、异常退出和复用旧日志。与 67 个 UI/UM 用例分账 |

## 2. 应用到硬件的三个断点

### 指令与 ABI 需按最终程序复核

`abstract-machine/scripts/isa/riscv.mk:1–5` 与 `navy-apps/scripts/riscv/common.mk:1–4` 都允许 `-march=rv64g`。现有 add/NPC、RT/NPC、nanos/NEMU 和四个预装用户程序的 ELF 头均标记 double-float ABI。具体路径是否依赖浮点还需看指令。

逐条读取 `navy-apps/build/ramdisk.h` 中 108 项的偏移和长度，核对 `ramdisk.img` 切片与 `fsimg` 的对应文件，全部一致。48 个 RISC-V ELF 路径按文件 SHA-256 去重为 18 份。用 `riscv64-linux-gnu-objdump -d` 检查反汇编中浮点访存、融合运算、浮点计算和原子操作编码，4 份出现浮点指令，表中为静态位置数。未发现同一筛选下的原子指令。此筛查不覆盖运行期生成代码、间接可达性或所有非法编码。

| 当前盘内容 | SHA-256 前 12 位 | 浮点位置数 | 首个位置与指令 |
|---|---|---:|---|
| Navy BusyBox 及别名，共 31 个路径 | `b4efde29f407` | 3 | `0x40014574 flw` |
| `/bin/onscripter` | `29692cbb65d7` | 351 | `0x40006470 fld` |
| `/bin/nplayer` | `4781ed604f05` | 50 | `0x40013f04 fsd` |
| `/bin/pal` | `74354363e7be` | 10 | `0x40010b1c fcvt.d.w` |

最直接的例子是 `/bin/pal`。盘索引第 107 行指向偏移 144,386,930，长度 504,728 字节。其 `PAL_BattleCheckHidingEffect` 在隐藏时间为负时的速度换算分支出现 `fcvt.d.w`、`fmadd.d` 等，参见 `navy-apps/apps/pal/repo/src/battle/fight.c:3436–3450,4224`。NEMU 当前 RV64 译码未实现这一组浮点操作，未匹配指令会进入 `INV` 并置 `NEMU_ABORT`，见 `nemu/src/isa/riscv64/inst.c:435–436` 和 `nemu/src/engine/interpreter/hostcall.c:28–45`。这是条件性执行风险，未实测游戏进入该分支。历史标题画面成功仍然有效。

建议将现阶段批准的 ISA、ABI、库版本写入每一组负载清单，扫描最终 ELF 并保留命中位置。优先用与目标兼容的整数程序和 Linux 的独立软浮点 BusyBox。若要支持上述四份程序，需决定改用兼容工具链与库、替换依赖路径或扩展硬件和参考模型。仅改一条编译参数仍有库兼容风险，参见 [F0022 记录](../../code_correctness_review/crp-f0022/README.md) 第 78–80 行。用确实执行到浮点指令的负例检验拒绝/异常策略，再以目标路径回归证明兼容。

### 全盘容量与启动布局

- `navy-apps/Makefile:168–185` 先安装 APPS/TESTS，再由 `find -L` 收集整个现有 fsimg。当前盘包含默认 APPS 未列的 onscripter，不能从 APPS 列表推导盘的内容或源码版本。正式回归应使用独立输出区和明确的文件清单，保留数据文件、软链接、顺序及 SHA。当前 108 条连续数据共 149,026,004 字节，尾部补 300 个零字节，整盘 **149,026,304 B**，SHA-256 为 `d6d7dafdc98b6b83d8dc80df765696e991ab9d4cadd2c20f0ccfa813b9aee732`。原 [LPR 条件表](../../linux_prerequisite_review/OPT_CRP_CONDITIONS.md) 第 70 行引用的 149,021,696 B 属于 F0072 当时盘。
- `nanos-lite/Makefile:7–14,38–44` 和 `src/resources.S:7–15` 在 NPC 路径将整盘嵌入可写 `.data.ramdisk`。当前 XIP 的 `abstract-machine/scripts/linker-soc.ld:4–9,24–29` 要求初始化数据从 16 MiB flash 搬入 SRAM。即使改走 `linker-sdram.ld:3–7,40–63`，整盘单独就超过 128 MiB SDRAM，仍超出 flash。调大 HEAP_SIZE 无法消除此限制。NEMU 可通过 `nemu/src/device/disk.c:92–104` 打开宿主盘。
- F0071 应按消费者验收。小盘需要逐段校验加载地址、运行地址、BSS、栈、堆、页表余量与写回，超限样例须在装载前失败。完整盘另需存储与驱动方案。M5 Linux 用内嵌 initramfs，不必先容纳 Navy 整盘。

### VME、调度与多核职责

| 当前入口 | 可直接证明的边界 | 对多核验收的要求 |
|---|---|---|
| `abstract-machine/scripts/platform/npc.mk:46–58`，`am/src/platform/dummy/{vme,mpe}.c` | VME/MPE 初始化返回 false，交换操作固定返回 0。nanos 的 `include/common.h:5–15` 开启 HAS_VME，`src/mm.c:86–93` 检查失败即 panic。排除容量问题仍有 F0031 | 分开验收单核页表和多核启动。每 hart 要有独立栈、当前上下文、异常入口、ID 和启动屏障。原子交换要验证旧值、新值、竞争与进展 |
| AM 的 `am/src/platform/nemu/mpe.c:5–20`，`nanos-lite/src/proc.c:5–8,59–83,94–120`、`src/device.c:46–51` | NEMU AM 只报告 CPU 0、共 1 核。当前 F1/F2/F3 映射为 pal/**nterm**/nslider，`common.h:15` 和 `proc.c:60` 的 bird 注释过期。99 次前台和 1 次 hello 指调度选择次数，未证明时间比例。current、fg_pcb 与计数均为全局 | 多进程切换不能证明多核。若选择 nanos SMP，需隔离运行队列与每 hart 当前进程，保护页分配、共享表和并发访问。孤立的应用进度不作为 SMP 通过判据 |
| `rt/bsp/abstract-machine/Makefile:17–25,44–49`、`src/context.c:7–9,36–52` | NPC 默认 FSBL/SSBL 走 PSRAM，实际 `files.mk` 含 50 条 SRCS，当前 NPC 的 `am-apps.mk` 存在并会被包含。tick 余数、irq_from/to 共享静态变量 | 保留单核运行回归。RT SMP 需要单独确定每核中断切换和全局 tick 所有权，不能从现有 msh 或多个线程推断已支持 |

**原 P8 宿主回归存在确定的调度预期冲突。** `nemu/tests/m1_p8_host.sh:2,18–21` 链接现行 nanos，先执行 fg，再执行 ticks。`nemu/tests/m1_p8_fg.c:28–32,39–42` 假定初次 yield 选前台，紧接的第一次定时器中断选 hello。`nanos-lite/src/irq.c:8–10` 两种事件各调用一次 schedule，按现行第 2 次仍选前台。若到达旧用例第 31 行，该断言会失败，外层脚本会提前退出。应将原检查迁移到第 99、100、101 个调度点，保留 F2/F3/F1、上下文保存及负控，并检查后置 NDL 测试确实执行。依据为[调度变更与专项回归](../../code_correctness_review/hello-scheduling-20261019/README.md)，本轮未改脚本或运行该用例。

另一个口径差异在 `am-kernels/tests/am-tests/src/tests/rtc.c:5–15` 和 `nemu/tests/m1_p8_am.py:12–13`。测试等待 AM_TIMER_UPTIME 累计 1、2 秒，再打印软件维护的秒数。NEMU AM 的 `abstract-machine/am/src/platform/nemu/ioe/ioe.c:21` 报告 has_rtc=false，`timer.c:8–19` 返回固定日历。该项仅证明计时推进。

F0029/F0073 的权限和故障恢复、F0030/F0054 的内存回收、F0040 的 C++ 生命周期、F0043 的音频并发仍依赖具体负载与批准范围。沿用[原移交与延期边界](../../linux_prerequisite_review/OPT_CRP_CONDITIONS.md)。

## 3. Linux 单 hart 启动与自动判据

`npc/verif/linux/boot/Makefile:26–48` 只提供 native 的 `riscv64-nemu` 运行入口。P8 的固件、内核、DTB 依次为 532,832、2,645,496、5,297 字节，起址分别为 `0x80000000`、`0x80200000`、`0x82200000`。180,339 字节 initramfs 已嵌入内核。M0 的 Linux BusyBox 实物为 321,056 字节，ELF 标志 0，ISA 属性包含 I/M/A、Zicsr、Zifencei，无 F/D。它与 Navy BusyBox 来源不同。

重算 `npc/verif/build/linux-boot/nemu-p8/manifest.json` 的 11 项 SHA-256，10 项匹配。当前 `nemu/.config` 也与 P8 备份一致。唯一差异为 `nemu/build/riscv64-nemu-interpreter` 从 `455a618de1da2d0c8b69562750640dbc977668b3acfab03f8000eb111929eb35` 变为 `c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57`。原 `boot.log:112–135` 可见真实目录列表、回显和 /init。M1 历史验收保留，现版需另行配对测量。

| 判据或配置 | 触发与影响 | 建议负控和通过条件 |
|---|---|---|
| `linux/boot/run.py:70–86` 在整份日志查目录名 | `ls /` 失败后仍执行 echo。随后 `cat /init` 输出本身含 bin、proc、sys、dev，见 `linux/initramfs/init:4–12`。缺少真正的 ls 输出仍可能满足检查 | 删去目录列表但保留 echo 和 /init 时必须失败。逐命令要求返回码为 0 且在对应标记间匹配完整输出，排除输入回显 |
| `run.py:24–29,87–104` 先写 PASS 再复制和生成清单 | 归档失败可能留下 PASS 和旧 manifest。只读结果 JSON 会误报 | 注入缺配置、旧清单或不可写输出。要求本轮退出码、唯一运行目录、完整日志和哈希一致，最后发布成功状态 |
| `linux/boot/Makefile:4–12,21–32` 与 `run.py:26–29,89–96` | 覆盖 KERNEL_OUT、INITRAMFS_OUT、OPENSBI_OUT 只改变部分构建路径，运行和归档仍引用固定位置，可能读旧 Image 或找不到固件。单独覆盖 OUT 还可能由递归 make 传给 DTB 目标 | 隔离目录预放旧镜像再覆盖构建参数。要求实际加载和归档均匹配新清单，否则启动前失败。当前配方优先沿用默认路径 |
| `linux/boot/Makefile:40–46` 与 `nemu/src/device/filelist.mk:19–20`、`device.c:81–85` | 配方检查 RV64/native/DEVICE/SERIAL。P8 配置另开 HAS_TIMER，后者选择 legacy timer.c。mtimer.c 由 DEVICE 选择，RV64 非 AM 入口初始化 | 将 P8 已测配置与最小编译要求分列。按启动参数验证 MTIMER 读数、比较器、中断和时基，不能靠配置名推定设备正常 |

`linux/dtb/dts/nemu.dts:25–55` 只有 cpu@0 和一个定时器比较器，`build/linux-kernel/nemu-p8/.config:228–236` 关闭 SMP、C 和 FPU。以上 linux 和 build 均位于 `npc/verif/`。未来先在独立双 hart 配置验证主核引导、次核等待/释放、每核计时器与 IPI、共享原子和远程 TLB 失效，再为 NPC 复核独立地址图、固件 LOAD/BSS、DTB 与保留区间，沿 [LPR 的 M5 布局冲突](../../linux_prerequisite_review/FUTURE_PHASES.md) 处理。Linux SMP 退出证据应同时包含两核 online、两条固定亲和性任务各自的进度、共享计数与跨核唤醒、页表切换后旧映射不可见，以及单核旧负载无新增失败。当前未启动这些实施工作。
