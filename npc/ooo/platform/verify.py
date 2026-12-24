"""Independent checks for the pinned OpenSBI image and its S-mode payload."""
from pathlib import Path
from typing import NamedTuple
import json
import sys
import tempfile

from images import FW, PROBE, DTB, FLASH, require
from run import hashes, save
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "system"))
import bounds
import translated
from priv_oracle import M, S, MRET, SRET, ECALL, EBREAK, events

EXIT, HANDLER = PROBE + 0x300, PROBE + 0x200
MAX, IRQ = 2**64 - 1, 2**63
UART, CMP = 0x10000000, 0x2004000
SUFFIX = b"OOO RX> K OK\n"


class Sample(NamedTuple):
    cycle: int
    pc: int
    a0: int
    a1: int
    satp: int
    time: int
    compare: int
    mtip: int
    start: int
    done: int
    code: int


class Event(NamedTuple):
    kind: str
    pc: int
    insn: int
    rd: int
    data: int
    cause: int
    mode: int
    delegated: int
    target: int
    memory: list


def boot(seq):
    require([(e.pc, e.mode) for e in seq[:7]] ==
            [(FLASH + 4*i, M) for i in range(6)] + [(FW, M)], "reset path")
    # The stock firmware probes unimplemented CSRs through its temporary
    # illegal instruction vector. Pin the actual probe opcodes and returns.
    probes = [0x3a061073, 0xb0302673, 0xb0361073]
    probes += [csr << 20 | 0x2673 for csr in range(0xb04, 0xb20)]
    probes += [0x32002673, 0x30a02673, 0xfb002673]
    require(all(e.mode == M for e in seq) and seq[-1].insn == MRET, "M-mode boot")
    traps = [e for e in seq if e.kind == "T"]
    require([e.insn for e in traps] == probes and
            all((e.cause, e.data, e.delegated, e.target) == (2, e.insn, 0, FW+0x1e9d0)
                for e in traps), "OpenSBI CSR probes")
    require([e.pc for e in seq if e.insn == MRET] ==
            [FW+0x1ea00] * len(probes) + [FW+0x1b740], "OpenSBI MRET")


def check_firmware(trace, samples, uart):
    seq = [Event(*row) for row in events(trace, EXIT)]
    handoff = next((i for i, e in enumerate(seq) if e.mode != M), None)
    require(handoff and seq[handoff].pc == PROBE, "first S instruction")
    boot(seq[:handoff])
    snapshots = [Sample(*(int(x, 16) for x in line.split())) for line in samples.splitlines()]
    require(all(a.cycle < b.cycle for a, b in zip(snapshots, snapshots[1:])), "snapshot order")
    for s in snapshots:
        require(s.time + 10 == s.cycle and s.mtip == (s.time >= s.compare), "time or MTIP level")
    for entry in (FW, PROBE):
        args = [(s.a0, s.a1, s.satp) for s in snapshots if s.pc == entry]
        require(args == [(0, DTB, 0)], "handoff registers")
    entry_cycle = next(s.cycle for s in snapshots if s.pc == PROBE)
    require([(s.pc, s.start, s.done) for s in snapshots if s.start or s.done] ==
            [(pc, start, 1-start) for pc in (FW+0x5a8, FW+0x5a8, PROBE+0x64)
             for start in (1, 0)], "fence handshake")
    require([e.pc for e in seq if e.insn == 0x100f] ==
            [FW+0x5a8, FW+0x5a8, PROBE+0x64], "fence retirements")
    require([s.code for s in snapshots if s.pc == PROBE+0x64] ==
            [0x00b00513, 0x01600513], "fence writeback")
    seq = seq[handoff:]

    def at(offset):
        matches = [e for e in seq if e.pc == PROBE+offset]
        require(len(matches) == 1, f"expected one event at probe + {offset:#x}")
        return matches[0]

    require(at(0x24).data == 0xedfe0dd0, "DTB magic")
    require([(e.pc, e.kind) for e in seq if e.pc in (PROBE+0x60, PROBE+0x64, PROBE+0x68,
            PROBE+0x280)] == [(PROBE+x, "R") for x in (0x280, 0x60, 0x64, 0x68, 0x280)],
            "self-modifying sequence")
    require([(e.insn, e.rd, e.data) for e in seq if e.pc == PROBE+0x280] ==
            [(0x00b00513, 10, 11), (0x01600513, 10, 22)] and
            at(0x60).memory == [("S", PROBE+0x280, 15, 0x01600513), ("s", 0, 0, 0)],
            "modified code")
    traps = [e for e in seq if e.kind == "T"]
    require(len(traps) == 5, "trap count")
    resume = traps[1].pc
    require(resume in range(PROBE+0xd0, PROBE+0xe0, 4), "interrupted PC")
    require([(e.pc, e.insn, e.cause, e.mode, e.delegated, e.target, e.data) for e in traps] == [
        (PROBE+0xa8, ECALL, 9, S, 0, FW+0x440, 0),
        (resume, 0, IRQ+7, S, 0, FW+0x440, 0),
        (resume, 0, IRQ+5, S, 1, HANDLER, 0),
        (PROBE+0x240, ECALL, 9, S, 0, FW+0x440, 0),
        (EXIT, EBREAK, 3, S, 1, HANDLER, EXIT)], "timer trap path")
    returns = [(e.insn, seq[i+1].mode, seq[i+1].pc)
               for i, e in enumerate(seq) if e.insn in (MRET, SRET)]
    require(returns == [(MRET, S, PROBE+0xac), (MRET, S, resume),
                        (MRET, S, PROBE+0x244), (SRET, S, resume)], "timer returns")
    for e, n in zip(seq, seq[1:]):
        require(e.mode == (M if FW <= e.pc < PROBE else S), "handler privilege")
        if e.kind == "T":
            require(n.pc == e.target and n.kind == "R", "handler entry")
    deadline = at(0x7c).data + 50000
    require(at(0xb0).data < deadline <= at(0x21c).data < at(0xe8).data, "timer interval")
    stores = [(mask, data) for e in seq for k, addr, mask, data in e.memory if k == "S" and addr == CMP]
    require(stores == [(255, deadline), (255, MAX)], "mtimecmp stores")
    timer = snapshots[-7:]
    require([s.compare for s in timer] == [MAX, deadline, deadline, deadline, deadline, MAX, MAX]
            and [s.mtip for s in timer] == [0, 0, 1, 1, 1, 0, 0]
            and [timer[i].pc for i in (0, 2, 3, 4, 6)] == [e.pc for e in traps]
            and (timer[0].a0, timer[4].a0) == (deadline, MAX), "timer comparator")
    require(at(0x130).memory == [("L", UART, 1, 0), ("l", 0, 0, 75)] and
            at(0x130).data == ord("K"), "guest RX")
    tx = bytes(data for e in seq for k, addr, mask, data in e.memory
               if k == "S" and addr == UART and mask == 1)
    require(tx == SUFFIX and uart.endswith(SUFFIX), "guest TX")
    lines = [b" ".join(s.split()) for s in uart.splitlines()]
    for marker in (b"OpenSBI v1.4", b"Platform Name : OOO RV64IMA", b"Platform HART Count : 1",
                   b"Platform Timer Device : aclint-mtimer @ 1000000Hz",
                   b"Platform Console Device : uart8250", b"Domain0 Next Mode : S-mode",
                   b"Boot HART Base ISA : rv64ima"):
        require(lines.count(marker) == 1, "firmware console")
    return (f"[PASS] OpenSBI CSR probes=34 S-entry={entry_cycle} "
            f"FENCE.I=11->22 deadline={deadline} MTIP={timer[2].time} "
            f"STIP={timer[3].time} resume={resume:#x} RX=K TX={len(uart)}B")


def negatives(out):
    rejected = {}

    def reject(name, reason, check, *args):
        try:
            check(*args)
        except ValueError as err:
            require(reason in str(err), f"{name}: unexpected {err}")
            rejected[name] = reason
        else:
            raise ValueError(f"accepted {name}")

    name = out / "firmware-0"
    trace = name.with_suffix(".trace")
    samples = name.with_suffix(".events").read_text()
    uart = name.with_suffix(".uart").read_bytes()
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        bad = Path(tmp) / "bad.trace"
        for stem, old, new, reason, check in (
            ("bounds", " S 0 0 0 1 80000000 ", " S 0 0 0 1 80000008 ", "request", bounds.check),
            ("translated", " P 0 0 0 0 80000000 ", " P 0 0 0 0 80000008 ", "transfers=", translated.check),
            ("translated", " R 30000110 100f ", " R 30000110 f ", "instruction", translated.check),
        ):
            original = (out / (stem+"-0.trace")).read_text()
            bad.write_text(original.replace(old, new, 1))
            reject(stem + " " + reason, reason, check, bad)
        for old, new, reason in (
            ("8000000000000005 1 1 80200200", "8000000000000007 1 1 80200200", "timer trap path"),
            (" R 80200280 1600513 ", " R 80200280 b00513 ", "modified code"),
            (" R 80200130 b4503 a 4b ", " R 80200130 b4503 a 41 ", "guest RX"),
        ):
            bad.write_text(trace.read_text().replace(old, new, 1))
            reject(reason, reason, check_firmware, bad, samples, uart)
    for old, new, reason in (
        (" 80200000 0 82200000 ", " 80200000 0 82200008 ", "handoff registers"),
        (" 0 0 1 1600513", " 0 0 1 b00513", "fence writeback"),
        (" 1 0 0 1600513", " 0 0 0 1600513", "time or MTIP level"),
    ):
        reject(reason, reason, check_firmware, trace, samples.replace(old, new, 1), uart)
    reject("TX", "guest TX", check_firmware, trace, samples, uart[:-1])
    reject("banner", "firmware console", check_firmware, trace, samples, uart[15:])
    save(out / "rejected.json", rejected)
    print("[PASS] trace and console negatives", len(rejected))


def verify(out):
    paths = [*Path("platform").glob("*.py"), *Path("system").glob("*.py")]
    checks = hashes(paths)
    results = []
    for delay in (0, 3):
        for stem, module in (("bounds", bounds), ("translated", translated)):
            results.append(f"delay={delay} " + module.check(out / f"{stem}-{delay}.trace"))
        prefix = out / f"firmware-{delay}"
        results.append(f"delay={delay} " + check_firmware(prefix.with_suffix(".trace"),
                       prefix.with_suffix(".events").read_text(), prefix.with_suffix(".uart").read_bytes()))
    require((out/"firmware-0.uart").read_bytes() == (out/"firmware-3.uart").read_bytes(),
            "delay-dependent console")
    negatives(out)
    initial = json.loads((out/"inputs.json").read_text())
    require(initial == hashes(map(Path, initial)) and checks == hashes(paths), "changed inputs")
    save(out/"checks.json", checks)
    print(*results, sep="\n")
    (out/"verified.log").write_text("\n".join(results) + "\n")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
