"""Platform-specific paths outside the device-free differential tests."""
from oracle import FLASH, require
from priv_oracle import M, S, MRET, SRET, events


IRQ = 1 << 63
# Offsets in priv_faults.S, including the out-of-range fetch and host exit.
FAULTS = (
    (0x044, IRQ | 7, 0), (0x080, IRQ | 5, 0),
    (0x0c0, 5, 0xffffffff80000000), (0x100, 7, 0xffffffff80000000),
    (0x140, 7, 0x30000000), (0x180, 0, 0x30000002),
    (0x1c0, 4, 0x0f000003), (0x200, 6, 0x0f000004),
    (0x240, 2, 0xffffffff), (0x280, 3, 0x30000280),
    (0x2c0, 2, 0xf142ab73), (0x1000000, 1, 0x31000000),
    (0x400, IRQ | 7, 0), (0x440, 2, 0x10500073), (0x480, 2, 0xc0002b73),
    (0x600, 3, 0x30000600),
)


def directed(binary, trace, bus):
    image = binary.read_bytes()
    offset, mode, traps, returns, retired = 0, M, 0, 0, 0
    resume = a0 = None
    for kind, pc, insn, rd, data, cause, origin, to_s, target, transfers in events(trace, 0x30000600):
        where = f"priv_faults event {retired + traps} pc={pc:#x}"
        require(pc == FLASH[0] + offset and origin == mode, f"{where} PC or privilege")
        fault = traps < len(FAULTS) and offset == FAULTS[traps][0]
        expected = 0 if fault and (FAULTS[traps][1] & IRQ or offset == 0x1000000) else \
            int.from_bytes(image[offset:offset+4], "little")
        require(insn == expected, f"{where} instruction")
        signature = [("S", 0x0f000100, 0xff, 0x600d), ("s", 0, 0, 0)]
        require(transfers == (signature if offset == 0x4ac else []), f"{where} data transfers")
        if fault:
            _, code, tval = FAULTS[traps]
            require((kind, rd, data, cause, to_s, target) == ("T", 0, tval, code, 0, 0x30000500),
                    f"{where} trap payload")
            resume = (offset if code & IRQ else 0x304 if code == 1 else offset + 4, mode)
            offset, mode = 0x500, M
            traps += 1
            continue
        require(kind == "R" and not (cause or to_s or target), f"{where} unexpected trap")
        retired += 1
        if rd == 10:
            a0 = data
        if insn == MRET:
            require(offset == 0x3c0 or (offset == 0x528 and resume), f"{where} MRET")
            offset, mode = (0x400, S) if offset == 0x3c0 else resume
            resume = None
            returns += 1
        elif insn & 127 == 0x6f:
            # All JALs on the success path jump forward over .org padding.
            offset += ((insn >> 20) & 0x7fe) | ((insn >> 9) & 0x800) | (insn & 0xff000)
        else:
            # The only taken conditional skips two wrong-path CSR writes.
            offset = {0x300: 0x1000000, 0x318: 0x324}.get(offset, offset + 4)
    require(traps == len(FAULTS) and returns == 16 and a0 == 0, "incomplete priv_faults path")
    for line in bus.read_text().splitlines():
        _, op, addr, *_ = line.split()
        addr = int(addr, 16)
        require((FLASH[0] <= addr < FLASH[1]) if op in ("AR", "R") else addr == 0x0f000100,
                "priv_faults leaked AXI access")
    return f"[PASS] priv {binary.name} retired={retired} traps={traps-1} returns={returns} terminal=EBREAK"


def mutations(trace):
    rows = [line.split() for line in trace.read_text().splitlines()]
    trap = next(i for i, r in enumerate(rows) if r[1] == "T" and r[10] == "1")
    ret = next(i for i, r in enumerate(rows) if r[1] == "R" and int(r[3], 16) in (MRET, SRET))
    csr = next(i for i, r in enumerate(rows) if r[3] == "301022f3")
    for label, idx, field, reason in (
            ("cause", trap, 8, " cause="), ("tval", trap, 5, " tval="),
            ("mode", trap, 9, " mode="), ("delegation", trap, 10, " delegation"),
            ("target", trap, 11, " target="), ("return", ret+1, 2, " PC="),
            ("csr", csr, 5, "x5 RTL=")):
        bad = [r.copy() for r in rows]
        bad[idx][field] = f"{int(bad[idx][field], 16) ^ 1:x}"
        yield label, bad, reason
    yield "exit", rows[:-1], "missing terminal EBREAK"
