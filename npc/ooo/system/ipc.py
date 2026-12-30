"""Compare the old and configurable-width cache models over complete, warm loop iterations."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
import tempfile

from oracle import EBREAK, FLASH, events, require
from run import MODELS, ORACLE, invoke, rejected, sha


WARMUP, MEASURE = 2, 64
TRIPS = WARMUP + MEASURE + 1  # leave one full iteration after the window
HEADER, STRIDE = 8, 66


def program(chain):
    def addi(rd, rs, imm):
        return (imm & 4095) << 20 | rs << 15 | rd << 7 | 0x13

    # Align the loop to a cache line. Both images write the same registers.
    words = [0x13] * (HEADER - 1) + [addi(31, 0, TRIPS)]
    for _ in range(4):
        for rd in range(1, 17):
            prev = 16 if rd == 1 else rd - 1
            words.append(addi(rd, prev if chain else rd, 1))
    # bne x31,x0,-260 jumps back over the decrement and 64 ADDIs.
    return words + [addi(31, 31, -1), 0xee0f9ee3, EBREAK]


def expected(words, chain):
    def retire(index, rd, data):
        return "R", FLASH[0] + 4 * index, words[index], rd, data, 0, None

    for i in range(HEADER - 1):
        yield retire(i, 0, 0)
    yield retire(HEADER - 1, 31, TRIPS)
    for trip in range(TRIPS):
        for i in range(64):
            n = 64 * trip + i
            yield retire(HEADER + i, i % 16 + 1, (n if chain else n // 16) + 1)
        yield retire(HEADER + 64, 31, TRIPS - trip - 1)
        yield retire(HEADER + 65, 0, 0)
    yield "T", FLASH[0] + 4 * (len(words) - 1), EBREAK, 0, 0, 3, None


def check_fetches(bus, words, start, stop):
    # The Flash converter emits one 32-bit AR/R pair per word. AXI cycles
    # are decimal, unlike the architectural trace. Reject truncated fills.
    # The AXI model zero-fills Flash beyond the image. Include the unused
    # words on its last 32-byte line when checking cold fetch coverage.
    padded = words + [0] * (-len(words) % 8)
    fetched = set()
    pending = None
    last = -1
    for line in bus.read_text().splitlines():
        cycle, kind, address, ident, data, flag, result = line.split()
        cycle, addr = int(cycle), int(address, 16)
        require(last < cycle and FLASH[0] <= addr < FLASH[1] and addr % 4 == 0,
                f"bad Flash transfer: {line}")
        last = cycle
        require(not start <= cycle < stop, f"nonresident loop: {line}")
        if kind == "AR":
            require(pending is None and (data, flag) == ("0", "2"), f"bad request: {line}")
            pending = addr, ident
        else:
            require(kind == "R" and pending == (addr, ident) and (flag, result) == ("1", "0"),
                    f"bad response: {line}")
            index = (addr - FLASH[0]) // 4
            if index < len(padded):
                word = (int(data, 16) >> (8 * (addr & 7))) & 0xffffffff
                require(word == padded[index], f"wrong Flash word: {line}")
                fetched.add(index)
            pending = None
    require(pending is None and len(fetched) == len(padded), "incomplete Flash trace")


def check_slots(witness, rows, start, stop, width, chain):
    # Match both retirement channels to execution events by dynamic ID.
    # Flushed work may have issued, but cannot contribute to the ALU witness.
    issued, retired, pairs = {}, [], {}
    last = last_ret = -1
    for line in witness.read_text().splitlines():
        clock, kind, lane, tag, address = line.split()
        cycle, slot, seq, pc = (int(x, 16) for x in (clock, lane, tag, address))
        require(cycle >= last and kind in ("I", "R") and 0 <= slot < width, f"invalid slot: {line}")
        last = cycle
        if kind == "I":
            group = pairs.setdefault(cycle, {})
            require(seq not in issued and slot == len(group), f"duplicate or unpaired issue: {line}")
            issued[seq] = cycle, pc
            group[slot] = seq
        else:
            require(seq > last_ret and seq in issued, f"retirement without unique issue: {line}")
            last_ret = seq
            tick, addr = issued[seq]
            require(tick < cycle and addr == pc, f"issue mismatch: {line}")
            retired.append((cycle, slot, pc, seq))
    require([r[:3] for r in retired] == rows, "slot trace disagrees with architectural retirement")
    body = {seq for cycle, _, pc, seq in retired if start <= cycle < stop
            and FLASH[0] + 4 * HEADER <= pc < FLASH[0] + 4 * (HEADER + 64)}
    dual = [tuple(g.values()) for t, g in pairs.items() if start <= t < stop and len(g) == 2]
    # The independent stream is a repeated x1..x16 read/modify/write pattern.
    # Demand two distinct registers on the same edge, both committed.
    useful = [(i, j) for i, j in dual if i in body and j in body and
              (issued[i][1] - issued[j][1]) % 64]
    if width == 2 and not chain:
        require(useful, "missing dual independent ALU issue")
    result = dict(dual_issue_cycles=len(dual), dual_body_issue_cycles=len(useful))
    if useful:
        a, b = useful[0]
        result["witness"] = dict(issue_cycle=issued[a][0], seq=[a, b],
                                 pc=[hex(issued[x][1]) for x in (a, b)],
                                 retirement=[r[:2] for r in retired if r[3] in (a, b)])
    return result


def measure(trace, bus, words, chain, width=1, witness=None):
    observed = events(trace, width=width)
    for i, (actual, want) in enumerate(zip_longest(observed, expected(words, chain))):
        require(actual == want, f"{trace} event {i}: got {actual}, expected {want}")
    # All events except the final trap are retirements. No data accesses.
    rows = [(int(t, 16), int(kind == "R1"), int(pc, 16)) for t, kind, pc, *_ in
            map(str.split, trace.read_text().splitlines()[:-1])]
    cycles = [r[0] for r in rows]
    left = HEADER + WARMUP * STRIDE
    right = left + MEASURE * STRIDE
    start, stop = cycles[left], cycles[right]
    require(rows[left][1] == rows[right][1] == 0 and start < stop, "split cycle at window edge")
    check_fetches(bus, words, start, stop)
    count, elapsed = right - left, stop - start
    hist = Counter(Counter(cycles[left:right]).values())
    zero = elapsed - hist[1] - hist[2]
    require(zero >= 0 and hist[1] + 2 * hist[2] == count, "invalid retirement distribution")
    gaps = Counter(b - a for a, b in zip(cycles[left:right], cycles[left + 1:right + 1]))
    result = dict(start=start, stop=stop, retired=count, cycles=elapsed, ipc=count / elapsed,
                  zero_retire_cycles=zero, one_retire_cycles=hist[1], two_retire_cycles=hist[2],
                  retirement_gaps=dict(gaps))
    if witness:
        result.update(check_slots(witness, rows, start, stop, width, chain))
    if width == 2 and not chain:
        require(witness and hist[2] and count > elapsed, "missing dual retirement or IPC <= 1")
    return result


def negatives(trace, bus, words, witness):
    rows = trace.read_text().splitlines()
    index = next(i for i, r in enumerate(rows) if " R1 " in r and int(r.split()[4], 16) in range(1, 17))
    fields = rows[index].split()
    fields[5] = f"{int(fields[5], 16) ^ 1:x}"
    start, end = rows[:index-1], rows[index+1:]
    a, b = rows[index-1:index+1]
    with tempfile.TemporaryDirectory(dir=trace.parent) as tmp:
        bad = Path(tmp) / "bad.trace"
        for label, pair, reason in (
            ("lost slot 0", [b], "invalid retirement prefix"),
            ("lost slot 1", [a], "expected"),
            ("reversed slots", [b, a], "invalid retirement prefix"),
            ("duplicate slot", [a, b, b], "invalid retirement prefix"),
            ("wrong slot 1 result", [a, " ".join(fields)], "expected"),
        ):
            bad.write_text("\n".join(start + pair + end) + "\n")
            rejected(label, lambda: measure(bad, bus, words, False, 2, witness), reason)
        bad.write_text("1 S 0 0 0 1 2000000 1 0\n" + trace.read_text())
        rejected("wrong-path store", lambda: measure(bad, bus, words, False, 2, witness),
                 "excess memory requests")
        bad.write_text("".join(line for line in witness.read_text().splitlines(True)
                               if " I 1 " not in line))
        rejected("lost ALU issue", lambda: measure(trace, bus, words, False, 2, bad),
                 "retirement without unique issue")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--width", type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    build = args.build
    models = {m: build / "p2" / m / "Vp2_top" for m in MODELS}
    root = build / "ipc"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root, prefix="run-"))
    print(f"IPC width={args.width}: {out}", flush=True)
    ref = out / "ref"
    ref.mkdir()
    invoke(out / "build.log", ORACLE + ["build", ref], "[PASS] built isolated ")
    inputs = [Path("Makefile"), Path(__file__), Path("system/oracle.py"), Path("system/run.py"),
              Path("system/observe.h"), Path("system/p2_top.sv"), Path("system/tb_system.cpp"),
              Path("system/wide_soc.py"), Path("system/axi.h"), *sorted(Path("rtl").glob("*.sv")),
              build / "p2/ooo_soc.v", build / "p2/old_soc.v", *models.values(),
              ref / "ref.so", ref / "ref.config"]
    hashes = {str(p): sha(p) for p in inputs}
    results = {}
    for name in ("independent", "chain"):
        chain = name == "chain"
        words = program(chain)
        image = out / f"{name}.bin"
        image.write_bytes(b"".join(word.to_bytes(4, "little") for word in words))
        hashes[str(image)] = sha(image)
        for delay in (0, 3):
            base = f"{name}-{delay}"
            traces = []
            for m, model in models.items():
                key = f"{base}-{m}"
                trace, bus = out / f"{key}.trace", out / f"{key}.bus"
                # The trap-terminated harness needs no RAM signature. Check
                # every result and the terminal EBREAK independently.
                mode = "ipc" if m == "ooo" else "exception"
                cmd = [model, image, trace, bus, str(delay), "none", mode, "--no-clint"]
                invoke(out / f"{key}.log", cmd, f"[PASS] model {m} ")
                width = args.width if m == "ooo" else 1
                witness = out / f"{key}.trace.slots" if m == "ooo" else None
                results[key] = measure(trace, bus, words, chain, width, witness)
                if width == 2 and not chain and not delay:
                    negatives(trace, bus, words, witness)
                traces.append(trace)
            invoke(out / f"{base}.log", ORACLE + ["check", ref / "ref.so", image, *traces],
                   "[PASS] oracle ")
    require(all(sha(Path(p)) == digest for p, digest in hashes.items()), "IPC inputs changed")
    for path in sorted(out.iterdir()):
        if path.suffix in (".trace", ".bus", ".slots"):
            hashes[str(path)] = sha(path)
    (out / "summary.json").write_text(json.dumps(
        dict(width=args.width, results=results, sha256=hashes), indent=2) + "\n")
    for key, result in results.items():
        print(f"[PASS] {key} {result}")


if __name__ == "__main__":
    main()
