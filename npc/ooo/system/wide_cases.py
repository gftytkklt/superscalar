"""Full-cache directed probes for two-wide dispatch, scheduling and recovery."""
import argparse
import json
from pathlib import Path
import struct
import tempfile

from oracle import EBREAK, FLASH, RAM, U64, events, require
from run import invoke, physical, sha

BASE, SRAM = FLASH[0], RAM[1][0]


def addi(rd, src, imm):
    return ((imm & 4095) << 20) | src << 15 | rd << 7 | 0x13


# Each tuple specifies one retirement and its expected architectural effect.
# A bare integer is a word on a squashed path. The trap is always explicit.
def cases():
    yield "rename", [
        (addi(1, 0, 17), 1, 17), (addi(1, 0, 18), 1, 18),   # simultaneous WAW
        (addi(2, 1, 3), 2, 21), (addi(3, 2, 1), 3, 22),     # adjacent RAW
        (addi(3, 3, 1), 3, 23), (addi(3, 3, 1), 3, 24),     # RAW and WAW
        (addi(0, 3, 7), 0, 0), (addi(4, 0, 3), 4, 3),
        (0x0241d2b3, 5, 8),  # divu x5,x3,x4
        (addi(6, 5, 7), 6, 15), (addi(5, 0, 99), 5, 99),
        (addi(7, 5, 1), 7, 100), (addi(8, 6, 1), 8, 16),
    ], EBREAK
    yield "recover", [
        (addi(1, 0, 66), 1, 66), (addi(2, 0, 2), 2, 2),
        (0x0f000fb7, 31, SRAM), (0x0220d1b3, 3, 33),  # divu x3,x1,x2
        (0x00318663, 0, 0),                           # beq x3,x3,+12
        addi(3, 0, 101), 0x001fb023,                  # wrong x3, sd x1,0(x31)
        (addi(4, 3, 8), 4, 41),                       # refetch with restored x3
        (0x00000397, 7, BASE + 32),                   # auipc x7,0
        (0x00d38367, 6, BASE + 40),                   # jalr x6,x7,13
        0x001fb023, (addi(8, 6, 4), 8, BASE + 44),
    ], EBREAK
    yield "cancel", [
        (addi(1, 0, 90), 1, 90), (addi(2, 0, 3), 2, 3),
        (addi(5, 1, 1), 5, 91), (addi(5, 5, 1), 5, 92),
        (0x00528663, 0, 0),                           # beq x5,x5,+12
        # The wrong-path JALR stops speculative refill of the next line,
        # isolating divide cancellation from an unrelated cold I-cache miss.
        0x0220d1b3, 0x00000067,                       # divu x3,x1,x2 and jalr x0,x0,0
        (0x022081b3, 3, 270), (addi(4, 3, 1), 4, 271),  # mul x3,x1,x2 after recovery
    ], EBREAK
    yield "alias", [
        (0x0f000fb7, 31, SRAM), (addi(1, 0, 1), 1, 1),
        (0x021fdf33, 30, SRAM),                       # divu x30,x31,x1
        (addi(2, 0, -1), 2, U64),
        (0x002f3023, 0, 0, ("S", SRAM, 255, U64)),    # sd x2,0(x30), address pending
        (0x000fc183, 3, 255, ("L", SRAM, 1, 0)),      # lbu x3,0(x31), same byte
        (addi(4, 0, 18), 4, 18),
        (0x004f8123, 0, 0, ("S", SRAM + 2, 1, 18)),  # sb x4,2(x31)
        (0x004f9223, 0, 0, ("S", SRAM + 4, 3, 18)),  # sh x4,4(x31)
        (0x000fb283, 5, 0xffff0012ff12ffff, ("L", SRAM, 255, 0)),
        (0x004fe303, 6, 0xffff0012, ("L", SRAM + 4, 15, 0)),
    ], EBREAK
    yield "counter", [
        (addi(1, 0, 17), 1, 17), (addi(2, 0, 18), 2, 18),
        (0xc02021f3, 3, 2),                           # rdinstret x3 after double retirement
        (0x00000463, 0, 0), addi(3, 0, 99),           # taken beq, squash younger write
        (0xc0202273, 4, 4),                           # rdinstret x4 excludes skipped ADDI
    ], EBREAK
    yield "fault0", [], 0xffffffff
    yield "fault1", [(addi(1, 0, 17), 1, 17)], 0xffffffff


def check(name, trace, bus, expected):
    actual = list(events(trace))
    require(actual == expected, f"{name}: got {actual}, expected {expected}")
    physical(trace, bus, name)
    issued, retired = {}, {}
    for row in trace.with_suffix(".trace.slots").read_text().splitlines():
        clock, kind, lane, tag, address = row.split()
        tick, slot, seq, pc = (int(x, 16) for x in (clock, lane, tag, address))
        offset = pc - BASE
        if kind == "I":
            issued.setdefault(offset, []).append((tick, slot, seq))
        else:
            require(kind == "R" and offset not in retired, f"{name}: repeated retirement")
            require(any(t < tick and ident == seq for t, _, ident in issued[offset]),
                    f"{name}: missing issue for {pc:#x}")
            retired[offset] = tick, slot, seq
    slots = [(int(t, 16), int(op == "R1"), int(pc, 16)) for t, op, pc, *_ in
             map(str.split, trace.read_text().splitlines()) if op in ("R", "R1")]
    require([(t, lane, BASE + pc) for pc, (t, lane, _) in retired.items()] == slots,
            f"{name}: retirement order or lane")

    def first_pair(records):
        a, b = records[0], records[4]
        require(a[0] == b[0] and (a[1], b[1]) == (0, 1) and a[2] + 1 == b[2],
                f"{name}: expected concurrent slots 0 and 1")

    first = {offset: rows[0] for offset, rows in issued.items()}
    tick = {offset: row[0] for offset, row in first.items()}
    if name == "rename":
        first_pair(first)
        first_pair(retired)
        require(tick[8] < tick[12] < tick[16] < tick[20], "RAW consumers issued early")
        require(tick[32] < tick[36] and tick[40] < tick[36], "no younger WAW during divide")
    elif name == "counter":
        first_pair(retired)
    elif name == "recover":
        require(tick[20] < tick[16] and tick[24] < tick[16], "missing wrong-path ALU or store AGU")
        require(len(issued[28]) == 2 and first[28][2] != retired[28][2], "missing same-PC recovery")
    elif name == "cancel":
        # The compact divider needs 64 iterations. MUL must be accepted
        # before that interval expires, using the recovered destination.
        require(tick[20] < tick[16] < tick[28] < tick[20] + 64, "missing in-flight divide cancellation")
    elif name == "alias":
        require(tick[20] < tick[16], "expected younger load address before older store address")
    else:
        first_pair(first)
    print(f"[PASS] {trace.name} retired={len(retired)} trap={expected[-1][5]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    build = parser.parse_args().build
    model = build / "p2/ooo/Vp2_top"
    out = Path(tempfile.mkdtemp(prefix="wide-", dir=build))
    print("Evidence", out, flush=True)
    inputs = [model, Path(__file__), Path("Makefile"), build / "p2/ooo_soc.v",
              *sorted(Path("rtl").glob("*.sv")), Path("system/oracle.py"), Path("system/run.py"),
              Path("system/p2_top.sv"), Path("system/tb_system.cpp"), Path("system/observe.h")]
    hashes = {str(p): sha(p) for p in inputs}
    for name, body, trap in cases():
        words, expected = [], []
        for i, row in enumerate(body):
            if isinstance(row, int):
                words.append(row)
                continue
            word, rd, value, *mem = row
            words.append(word)
            expected.append(("R", BASE + 4*i, word, rd, value, 0, mem[0] if mem else None))
        expected.append(("T", BASE + 4*len(words), trap, 0, 0, 3 if trap == EBREAK else 2, None))
        # Even fault0's second lane contains executable work. Any following
        # store leaking through the trap will also fail bus validation.
        words.extend([trap, addi(1, 0, 99), 0x0f000fb7, 0x001fb023])
        image = out / f"{name}.bin"
        image.write_bytes(struct.pack(f"<{len(words)}I", *words))
        for delay in (0, 3):
            base = out / f"{name}-{delay}"
            trace, bus = base.with_suffix(".trace"), base.with_suffix(".bus")
            invoke(base.with_suffix(".log"), [model, image, trace, bus, str(delay),
                                              "none", "ipc", "--no-clint"], "[PASS] model ooo ")
            check(name, trace, bus, expected)
    require(all(sha(p) == hashes[str(p)] for p in inputs), "wide probe inputs changed")
    hashes.update({str(p): sha(p) for p in sorted(out.iterdir())})
    (out / "sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")


if __name__ == "__main__":
    main()
