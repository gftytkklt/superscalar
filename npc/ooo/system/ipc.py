"""Compare both single-retire cache models over complete, warm loop iterations."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
import tempfile

from oracle import EBREAK, FLASH, events, require
from run import MODELS, ORACLE, invoke, sha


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


def measure(trace, bus, words, chain):
    # The P3 parser rejects malformed, repeated-cycle and trailing events.
    for i, (actual, want) in enumerate(zip_longest(events(trace), expected(words, chain))):
        require(actual == want, f"{trace} event {i}: got {actual}, expected {want}")
    # All events except the final trap are retirements. No data accesses.
    cycles = [int(line.split()[0], 16) for line in trace.read_text().splitlines()][:-1]
    left = HEADER + WARMUP * STRIDE
    right = left + MEASURE * STRIDE
    start, stop = cycles[left], cycles[right]
    check_fetches(bus, words, start, stop)
    gaps = Counter(b - a for a, b in zip(cycles[left:right], cycles[left + 1:right + 1]))
    count, elapsed = right - left, stop - start
    return dict(start=start, stop=stop, retired=count, cycles=elapsed, ipc=count / elapsed,
                zero_retire_cycles=elapsed - count, retirement_gaps=dict(gaps))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    build = parser.parse_args().build
    models = {m: build / "p2" / m / "Vp2_top" for m in MODELS}
    root = build / "ipc"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root, prefix="run-"))
    print(f"IPC baseline: {out}", flush=True)
    ref = out / "ref"
    ref.mkdir()
    invoke(out / "build.log", ORACLE + ["build", ref], "[PASS] built isolated ")
    inputs = [Path("Makefile"), Path(__file__), Path("system/oracle.py"), Path("system/run.py"),
              *models.values(), ref / "ref.so", ref / "ref.config"]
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
                args = [model, image, trace, bus, str(delay), "none", "exception", "--no-clint"]
                invoke(out / f"{key}.log", args, f"[PASS] model {m} ")
                results[key] = measure(trace, bus, words, chain)
                traces.append(trace)
            invoke(out / f"{base}.log", ORACLE + ["check", ref / "ref.so", image, *traces],
                   "[PASS] oracle ")
    require(all(sha(Path(p)) == digest for p, digest in hashes.items()), "IPC inputs changed")
    for path in sorted(out.iterdir()):
        if path.suffix in (".trace", ".bus"):
            hashes[str(path)] = sha(path)
    (out / "summary.json").write_text(json.dumps(dict(results=results, sha256=hashes), indent=2) + "\n")
    for key, result in results.items():
        print(f"[PASS] {key} {result}")


if __name__ == "__main__":
    main()
