#!/usr/bin/env python3
"""Run once per image. The REF's init(0) does not reset an existing process."""
import ctypes as C
from itertools import zip_longest
from collections import deque
import os
from pathlib import Path
import re
import runpy
import sys

FLASH = (0x30000000, 0x31000000)
RAM = ((0x80000000, 0x80400000), (0x0F000000, 0x0F002000))
U64 = (1 << 64) - 1
EBREAK = 0x00100073


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def build(out):
    # native.mk optionally includes ../Makefile. The helper puts its temporary
    # source tree immediately inside out, so that parent must start empty.
    require(__debug__, "REF build checks require Python without -O")
    require(out.is_dir() and not any(out.iterdir()), "expected empty REF directory")
    for key in list(os.environ):
        if key.startswith("KCONFIG_") or key in ("MAKEFLAGS", "MAKEFILES", "MFLAGS",
                                                "MAKEOVERRIDES", "GNUMAKEFLAGS"):
            del os.environ[key]
    os.environ["TMPDIR"] = str(out)
    helper = Path(__file__).resolve().parents[3] / "nemu/tests/m1_p9_ref.py"
    runpy.run_path(str(helper))["build"](out)
    print(f"[PASS] built isolated {out / 'ref.so'}")


class Ref:
    def __init__(self, path, image):
        lib = self.lib = C.CDLL(str(path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        for fn, types in (
            (lib.difftest_init, [C.c_int]),
            (lib.difftest_regcpy, [C.c_void_p, C.c_bool, C.c_bool]),
            (lib.difftest_memcpy, [C.c_uint64, C.c_void_p, C.c_size_t, C.c_bool]),
            (lib.difftest_exec, [C.c_uint64]),
        ):
            fn.argtypes = types
            fn.restype = None
        lib.difftest_init(0)
        # Fresh REF uses zero-initialized static arrays for SRAM and PSRAM.
        lib.difftest_memcpy(FLASH[0], image, len(image), True)
        require(self.read(FLASH[0], len(image)) == image, "REF image copy")
        self.packet = (C.c_uint64 * 33)()
        self.packet[32] = FLASH[0]
        lib.difftest_regcpy(self.packet, True, True)

    def read(self, addr, size):
        buf = C.create_string_buffer(size)
        self.lib.difftest_memcpy(addr, buf, size, False)
        return buf.raw

    def state(self):
        self.lib.difftest_regcpy(self.packet, False, False)  # PC only
        self.lib.difftest_regcpy(self.packet, False, True)   # GPR only
        return self.packet[32], self.packet[:32]


def ordered_rows(path, *, width=2, priv=False, overlap=False):
    """Validate each cycle's retirement prefix, then expand it in program order."""
    last, previous = -1, None
    with path.open(encoding="ascii") as stream:
        for n, line in enumerate(stream, 1):
            loc = f"{path}:{n}"
            fields = line.split()
            require(len(fields) == 9 or (priv and len(fields) == 12), f"{loc} malformed event")
            kind = fields.pop(1)
            require(all(re.fullmatch(r"[0-9a-fA-F]{1,16}", s) for s in fields), f"{loc} hex")
            values = tuple(int(s, 16) for s in fields)
            cycle, pc, insn = values[:3]
            if kind == "R1":
                require(width == 2 and last == cycle and previous == "R",
                        f"{loc} invalid retirement prefix")
                require(pc == (first_pc + 4) & U64 and first_insn & 127 not in (0x63, 0x67, 0x6f, 0x73)
                        and first_insn & 0x707f != 0x100f and insn & 0x707f != 0x100f
                        and insn & 127 in (0x0f, 0x13, 0x17, 0x1b, 0x33, 0x37, 0x3b),
                        f"{loc} invalid retirement pair")
                require(not priv or values[8:] == first_priv, f"{loc} privilege changed in pair")
            else:
                # The old in-order core can accept a memory request on a WB edge.
                same = overlap and previous in ("L", "S") and kind in ("R", "T")
                require(cycle > last or (same and cycle == last), f"{loc} cycle order")
                if kind == "R":
                    first_pc, first_insn, first_priv = pc, insn, values[8:]
            last, previous = cycle, kind
            yield loc, "R" if kind == "R1" else kind, values[1:]


def events(path, *, width=2):
    # CPU-side accepts may precede other retirements. Associate in memory
    # program order, never by cycle equality or by PC (loops repeat PCs).
    pending = deque()
    ended = False
    for loc, kind, fields in ordered_rows(path, width=width, overlap=True):
        require(not ended, f"{loc} trailing event")
        pc, insn, rd, data, addr, mask, cause = fields
        if kind in ("L", "S"):
            require(not (pc or insn or rd or cause), f"{loc} invalid memory event")
            pending.append((kind, addr, mask, data))
            continue
        require(kind in ("R", "T") and not (addr or mask), f"{loc} invalid architectural event")
        ended = kind == "T"
        mem = None
        if not ended and (insn & 127) in (3, 0x23):
            require(pending, f"{loc} missing memory request")
            mem = pending.popleft()
        yield kind, pc, insn, rd, data, cause, mem
    require(ended and not pending, f"{path} missing terminal trap or excess memory requests")


def access(insn, x):
    store = (insn & 127) == 0x23
    f = (insn >> 12) & 7
    require(f < (4 if store else 7), "reserved load/store width")
    size = 1 << (f & 3)
    imm = ((insn >> 25) << 5 | (insn >> 7) & 31) if store else insn >> 20
    addr = (x[insn >> 15 & 31] + (imm ^ 0x800) - 0x800) & U64
    ranges = RAM if store else RAM + (FLASH,)
    require(addr % size == 0 and any(lo <= addr and addr + size <= hi for lo, hi in ranges),
            f"outside common memory contract: addr={addr:#x} bytes={size} store={store}")
    data = (x[insn >> 20 & 31] & ((1 << (8 * size)) - 1)) if store else 0
    return ("S" if store else "L", addr, (1 << size) - 1, data)


def check(lib, binary, old, new):
    image = binary.read_bytes()
    require(0 < len(image) <= FLASH[1] - FLASH[0] and not len(image) % 4, "invalid image")
    ref = Ref(lib, image)
    pc, x = ref.state()
    require(pc == FLASH[0] and x == [0] * 32, "REF initial state")
    count = transfers = 0
    for left, right in zip_longest(events(old, width=1), events(new)):
        where = f"event {count} REF pc={pc:#x}"
        require(left == right, f"{where} old={left} new={right}")
        kind, dut_pc, insn, rd, data, cause, mem = left
        require(pc == dut_pc and pc % 4 == 0 and FLASH[0] <= pc < FLASH[1], f"{where} PC")
        require(int.from_bytes(ref.read(pc, 4), "little") == insn, f"{where} instruction")
        if kind == "T":
            # NEMU treats EBREAK as a process exit with a0 as status. Bare-core
            # tests instead use observed write signatures, checked by the runner.
            require(insn == EBREAK and cause == 3 and not (rd or data), f"{where} EBREAK")
            continue

        op = insn & 127
        writes = op in (3, 0x13, 0x17, 0x1b, 0x33, 0x37, 0x3b, 0x67, 0x6f)
        require(writes or op in (0x23, 0x63) or (insn & 0x707f) == 0x0f,
                f"{where} outside common ISA")
        require(rd == ((insn >> 7 & 31) if writes else 0) and (rd or not data) and not cause,
                f"{where} invalid writeback or cause")
        if mem is not None:
            expected = access(insn, x)
            require(mem == expected, f"{where} memory={mem} expected={expected}")
            transfers += 1

        ref.lib.difftest_exec(1)
        pc, after = ref.state()
        if rd:
            x[rd] = data
        if x != after:
            bad = next(i for i in range(32) if x[i] != after[i])
            raise ValueError(f"{where} x{bad} RTL={x[bad]:#x} REF={after[bad]:#x}")
        if op == 0x23:
            _, addr, mask, value = mem
            actual = int.from_bytes(ref.read(addr, mask.bit_length()), "little")
            require(actual == value, f"{where} REF store content")
        count += 1
    print(f"[PASS] oracle {binary.name} retired={count} transfers={transfers} terminal=EBREAK")


if __name__ == "__main__":
    try:
        args = [Path(p).resolve() for p in sys.argv[2:]]
        if sys.argv[1:2] == ["build"] and len(args) == 1:
            build(*args)
        elif sys.argv[1:2] == ["check"] and len(args) == 4:
            check(*args)
        else:
            raise ValueError("usage: oracle.py build EMPTY_DIR | check REF IMAGE OLD NEW")
    except Exception as error:
        sys.exit(f"[FAIL] oracle {error}")
