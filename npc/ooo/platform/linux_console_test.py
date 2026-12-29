"""Exercise UART framing and reject misleading transcripts without booting Linux."""
from pathlib import Path

from linux_console import Console


def replay(frames, width):
    console = Console()
    sent = []
    for frame in frames:
        for i in range(0, len(frame), width):
            response = console.feed(frame[i:i+width])
            if response:
                if i + width < len(frame):
                    raise AssertionError("command sent before prompt")
                sent.append(response)
    result = console.result()
    if not console.done or sent != [c.encode() + b"\n" for c in result["commands"]]:
        raise AssertionError("incorrect command sequence")
    if result["uptime_cs"] != [989, 1042] or result["prompts"] != 5:
        raise AssertionError("incorrect evidence")


def main():
    init = (Path(__file__).resolve().parents[2] / "verif/linux/initramfs/init").read_bytes()
    frames = [
        b"OpenSBI v1.4\nLinux version 6.1.188 (test)\nMachine model: OOO RV64IMA\n"
        b"Kernel command line: console=ttyS0,115200 earlycon\nriscv-timer: hartid [0]\n"
        b"10000000.serial: ttyS0 at MMIO 0x10000000 (irq = 0)\nprintk: console [ttyS0] enabled\n"
        b"Run /init as init process\nBusyBox v1.36.1 (test) built-in shell (ash)\n/ # ",
        b"cat /proc/uptime && echo OOO_T0\n9.89 1.02\nOOO_T0\n/ # ",
        b"ls / && echo OOO_LS\nbin  dev  proc\nsys  tmp  init\nOOO_LS\n/ # ",
        b"cat /init && echo OOO_INIT\n" + init + b"OOO_INIT\n/ # ",
        b"cat /proc/uptime && echo OOO_T1\n10.42 1.22\nOOO_T1\n/ # ",
    ]
    replay(frames, 4096)
    for width in (1, 7, 4096):
        replay([s.replace(b"\n", b"\r\n") for s in frames], width)

    negatives = {
        "prompt only": (0, b"/ # "),
        "old UART": (0, frames[0].replace(b"0x10000000", b"0xa00003f8")),
        "panic": (0, b"Kernel panic\n" + frames[0]),
        "unsolicited reply": (0, frames[0] + frames[1]),
        "bad echo": (1, frames[1].replace(b"cat", b"cut")),
        "invalid uptime": (1, frames[1].replace(b"9.89", b"9x89")),
        "echo only": (2, frames[2].splitlines()[0] + b"\n/ # "),
        "partial name": (2, frames[2].replace(b"dev", b"devtmpfs")),
        "marker only": (2, b"ls / && echo OOO_LS\nOOO_LS\n/ # "),
        "incomplete script": (3, frames[3].replace(init, b"#!/bin/sh\n")),
        "reused marker": (3, frames[3].replace(b"\nOOO_INIT", b"\nOOO_LS")),
        "stalled clock": (4, frames[4].replace(b"10.42", b"9.89")),
        "time reversal": (4, frames[4].replace(b"10.42", b"9.88")),
        "missing prompt": (4, frames[4][:-4]),
    }
    for case, (step, bad) in negatives.items():
        changed = frames.copy()
        changed[step] = bad
        try:
            replay(changed, 4096)
        except ValueError:
            continue
        raise AssertionError(f"accepted {case}")
    print(f"[PASS] Linux UART 4 replays, {len(negatives)} rejected transcripts")


if __name__ == "__main__":
    main()
