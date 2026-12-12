# M1-P8 NEMU native Linux boot

This profile boots one RV64IMA/Sv39 hart with 128 MiB PMEM, OpenSBI FW_JUMP, Linux 6.1.188 and the static musl/lp64 BusyBox 1.36.1 initramfs. It uses installed tools and existing local sources; it does not install or fetch dependencies. The separate M1-P9 NPC/REF check is described below.

> **2026-12-12 review.** The [M1 handoff](../../records/process/LINUX_M1_NEMU.md#m1-handoff-20261010) records the original P8 boot and P9 REF results. Ten of the eleven P8 manifest entries still match. The current native interpreter has a different SHA-256. See the [software and image review](../../records/process/system_review_20261212/software/README.md) for the comparison, runner limitations and the later scheduler change. Preserve prior evidence before rebuilding in these directories.

From the workspace root:

```sh
CCACHE_DISABLE=1 make -C nemu -o compile_git -j8 app
make -C npc/verif/linux/boot all
bash npc/verif/linux/boot/run.sh --timeout 90
```

To keep Linux running in your terminal for **manual interaction**, from the boot directory:

```sh
cd /home/gftyt/ysyx-workbench/npc/verif/linux/boot
make ARCH=riscv64-nemu run
```

`make ... run` builds the platform images and NEMU, then starts a persistent console. `ARCH=riscv64-nemu` selects this profile; other ARCH values are rejected. NEMU must already have its native RV64 DEVICE/SERIAL configuration (the target checks it). To reuse existing binaries without a build, use `bash ./run.sh --interactive`.

Wait for `/ # `, then enter Linux commands normally (for example `ls /`, `cat /init`). This mode sends no automatic commands and has no automatic timeout. **Ctrl+C exits NEMU** and restores your host terminal; Ctrl+] is an alternate exit key. Enter/backspace are forwarded to the guest console. Ctrl+C is reserved for stopping this host session, not for interrupting a guest command. Input must be a real terminal (an IDE integrated terminal is suitable).

`--interactive` reuses the same firmware/kernel/DTB and LOAD/BSS checks, forwards terminal input to its own UART FIFO, and displays output live while recording `npc/verif/build/linux-boot/nemu-p8/boot-interactive.log`. It records `interactive-command.json` and `interactive-pid`, removes its FIFO and stops its NEMU child on exit or SIGTERM/SIGHUP. It preserves automatic `boot.log` and `result.json`. Interactive reruns refresh their command, PID and log, along with the shared `firmware-loads.txt`. Interactive mode inherits the normal SDL/display environment, so an enabled NEMU GUI remains available and closing its window follows NEMU's existing quit path. On a machine without a display, prefix the command with `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`. GUI here is NEMU's device window, not a Linux desktop. NEMU still uses batch execution internally; the terminal belongs to Linux UART, not the SDB monitor. Closing the shell is not guaranteed to shut down Linux PID 1; use Ctrl+C or Ctrl+] to end the host session.

The command without `--interactive` remains the **automatic smoke test**: it sends commands, checks their output and terminates the guest after success. If images need rebuilding, run `make all` in this directory first.

P8 used native RV64 with DEVICE, SERIAL and HAS_TIMER enabled. The `nemu` target in this directory checks RV64, TARGET_NATIVE_ELF, DEVICE and HAS_SERIAL. HAS_TIMER selects the legacy AM timer. DEVICE selects `mtimer.c`, and the native RV64 path maps its registers when `--timer-source=mtimer` is supplied. The automatic recipe above directly invokes the interpreter and assumes the correct configuration. The `-o compile_git` option skips the existing build commit hook.

Kernel input defaults to the existing writable `npc/verif/build/linux-kernel/nemu-src/` and P4 `.config`. The build copies the base configuration only when the output configuration is absent. OpenSBI defaults to `$HOME/linux-m0/opensbi`. Make accepts `KERNEL_SRC`, `KERNEL_BASE`, `OPENSBI_SRC`, `CROSS_COMPILE` and `JOBS`. Initramfs uses the existing M0 BusyBox and Linux `usr/gen_init_cpio` (overrides `BUSYBOX` and `GEN_INIT_CPIO`).

**Use the default output paths for this end-to-end recipe.** `run.py` looks for firmware under its own `--out` and uses fixed kernel and DTB paths. It also records fixed kernel and initramfs paths in the evidence manifest, including the original P3 and P4 artifacts. Overriding Make output variables independently can leave the runner reading stale or missing files.

P8 outputs are separate from the original P3 archive and P4 Image:

| Asset | Default output / physical address |
|---|---|
| Firmware | `npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.{bin,elf}` / `0x80000000` |
| Kernel | `npc/verif/build/linux-kernel/nemu-p8/arch/riscv/boot/Image` / `0x80200000` |
| Initramfs | `npc/verif/build/linux-initramfs/nemu-p8/initramfs.cpio.gz` / embedded in Image |
| DTB | `npc/verif/build/linux-dtb/nemu/nemu.dtb` / `0x82200000` |
| Evidence | `npc/verif/build/linux-boot/nemu-p8/` |

The P8 kernel config changes were SERIAL_OF_PLATFORM=y and the initramfs path. SMP, FPU and compressed ISA remained disabled. OpenSBI uses rv64ima_zicsr_zifencei/lp64 and disables its optional SERIAL_SEMIHOSTING probe in its own output configuration: that probe uses ebreak, which is the existing NEMU halt ABI. External OpenSBI source is unchanged. The runner checks firmware LOAD ranges including BSS against the 2 MiB reservation before starting.

The automatic runner creates a fresh FIFO, waits for `/ # `, sends `ls /` and an echo marker, then sends `cat /init` and a second marker. It terminates NEMU after the smoke test and removes its FIFO. It refuses to replace an existing FIFO. A successful smoke test leaves guest shutdown untested.

Review the process exit status, `boot.log`, `boot-command.json`, `firmware-loads.txt`, `result.json` and `manifest.json` together. The runner checks echo markers on their own lines but searches the entire log for directory names. The contents of `/init` alone can satisfy that directory check. Confirm an actual listing between the first command and its result marker. `run.py` writes PASS before it copies configurations and hashes the artifacts, so a later failure can leave a misleading PASS file.

All monitor options precede the firmware IMAGE:

```sh
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  nemu/build/riscv64-nemu-interpreter -b --timer-source=mtimer \
  --serial-input=PREEXISTING_FILE_OR_FIFO \
  --kernel=npc/verif/build/linux-kernel/nemu-p8/arch/riscv/boot/Image \
  --dtb=npc/verif/build/linux-dtb/nemu/nemu.dtb \
  npc/verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware/fw_jump.bin
```

MTIMER mtime is at 0x0200bff8 and mtimecmp at 0x02004000 (8 bytes each, 1 MHz). CSR time shares this clock; the initial comparator is UINT64_MAX. This is a timer device, without MSIP. `--timer-source=mtimer` excludes the legacy alarm latch from MTIP; it does not modify alarm.c. Default `legacy` retains the periodic CPU.INTR source and consumes it only when the common CPU arbiter selects it. Legacy AM software must be relinked with the updated RV64 NEMU CTE that enables MTIE; handlers and applications are unchanged.

The byte-wide UART at 0xa00003f8 implements the tested 8250 register subset, a 16-byte receive queue and immediate TX. It has no IRQ wire/PLIC; Linux uses its IRQ=0 polling path. FIFO receive timeout reporting is simplified rather than baud-cycle accurate. RX reads a nonblocking file/FIFO and never uses SDB stdin; EOF is idle and FIFO writers can reconnect. Other ISA/TARGET_AM serial code retains its prior implementation.

### Historical P8 verification commands

The console test uses a real PTY and headless SDL after a native build. **The original host suite has a stale scheduling assertion.** `nemu/tests/m1_p8_fg.c` expects hello on dispatch 2. The current [99:1 scheduler](../../records/process/code_correctness_review/hello-scheduling-20261019/README.md) selects hello on dispatch 100. The host script stops on errors, so this mismatch can prevent the later NDL test from running. Check the current scheduling contract before using the suite as a regression gate.

```sh
bash nemu/tests/m1_p8_host.sh
bash nemu/tests/m1_p8_guest.sh
bash nemu/tests/m1_p8_nodevice.sh
python3 nemu/tests/m1_p8_loader.py
python3 nemu/tests/m1_p8_console.py --make-run
bash nemu/tests/m1_p5_priv.sh
bash nemu/tests/m1_p6_atomic.sh
bash nemu/tests/m1_p7_sv39.sh
```

## M1-P9 REF build and existing NPC difftest

From the workspace root, with the existing NPC DIFF=1 simulator and compiled
NPC riscv-tests/cpu-tests available:

```sh
python3 nemu/tests/m1_p9_ref.py --out npc/verif/build/m1p9-ref-recheck --install
```

Choose a fresh `--out` directory for each run. This builds a temporary source
copy using `nemu/configs/riscv64-ref_defconfig` (`TARGET_SHARE=y`,
`TARGET_NATIVE_ELF=n`, `DEVICE=n`), saves the normalized configuration and shared
object, and leaves the active native `.config`, generated headers and interpreter
unchanged. It uses installed kconfig/fixdep/compiler tools, disables ccache for
this process, skips the tracer commit hook and does not rebuild NPC.

Checks cover immediate loading, exported interfaces, the existing 33-word GPR/PC
packet with copy-boundary canaries, both ends of five SoC memory domains, actual
instruction execution and `time=0` without devices. The runner expects 67 UI/UM
images. With the current skip list it records `ma_data` as SKIP without running
it and requires DIFF=1 logs for the other 66, seven cpu-tests including the
existing 32 KiB PSRAM heap `mem-test`, and
two negative controls that corrupt PC and GPR comparison output separately.
Success requires both controls to report `DIFF ABORT`; process exit alone is
insufficient. The mem-test receives a larger simulation budget than short ISA
tests. `result.json`, per-case logs and SHA-256 values preserve the evidence.

Only after all checks pass, `--install` backs up the previous default REF as
`OUT/previous-ref.so` and copies the verified library to
`nemu/build/riscv64-nemu-interpreter-so`, the existing NPC Makefile path. Omit
`--install` for verification alone; direct NPC runs can use `OUT/ref.so` as their
second argument. To roll back the installed REF, copy `OUT/previous-ref.so` back
to the default path when that backup exists.

Native Linux continues to use the DEVICE-enabled interpreter and its own
platform images above. REF maps SoC SDRAM at `0xa0000000`; DUT MMIO remains
subject to the existing skip protocol. It supplies no autonomous MTIMER clock
and keeps the existing PC/GPR ABI. Privilege/CSR comparison and S-mode difftest
remain M6 work; this check does not establish NPC Linux boot or NPC A support.

## P8 AM and host checks

The host harnesses link CSR, arbiter, device, nanos scheduler and NDL code with controlled inputs. The original F1/F2/F3 test uses injected AM keyboard events and the old scheduler expectations described above. The NDL harness checks nanos gettimeofday and NDL conversion using controlled AM uptime. The AM `t` observer checks elapsed seconds derived from AM_TIMER_UPTIME. The NEMU AM port reports `has_rtc=false` and returns a fixed calendar value. The No-DEVICE check links CSR/interrupt code and syntax-checks inst/monitor. P9 checks the actual REF shared library separately.

For the AM observer, export the workspace AM_HOME/NAVY_HOME/NEMU_HOME, use `CCACHE_DISABLE=1`, and build images without `run`:

```sh
export AM_HOME="$PWD/abstract-machine" NAVY_HOME="$PWD/navy-apps" NEMU_HOME="$PWD/nemu" CCACHE_DISABLE=1
make -C am-kernels/tests/am-tests ARCH=riscv64-nemu mainargs=t image
mkdir -p npc/verif/build/m1p8-tests
cp am-kernels/tests/am-tests/build/amtest-riscv64-nemu.bin npc/verif/build/m1p8-tests/am-rtc.bin
make -C am-kernels/tests/am-tests ARCH=riscv64-nemu mainargs=i image
make -C am-kernels/kernels/thread-os ARCH=riscv64-nemu image
make -C am-kernels/kernels/yield-os ARCH=riscv64-nemu image
make -C nanos-lite ARCH=riscv64-nemu image
python3 nemu/tests/m1_p8_am.py
```

The observer requires repeated timer/yield output, threads A–E, ABAB collaboration, background Navy hello and elapsed seconds 1 and 2 before terminating the resident guests. Full graphical foreground apps, RT-Thread tick changes, REF/NPC difftest and cycle-accurate devices are not certified here. The standard UI/UM runner remains unchanged (`TARGET=nemu`, 66 PASS/0 FAIL/1 existing ma_data SKIP in P8). See [P8 process record](../../records/process/LINUX_M1_NEMU.md#m1-p8-execution-20261010) for hashes, findings and limits. P8 and P9 both reached the [M1 handoff](../../records/process/LINUX_M1_NEMU.md#m1-handoff-20261010).
