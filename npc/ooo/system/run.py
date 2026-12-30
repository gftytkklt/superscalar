#!/usr/bin/env python3
"""Rebuild one isolated NEMU REF and compare both core models on identical images."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from oracle import events, require

NEMU = Path("../../nemu")
MODELS = ("old", "ooo")
PROGRAMS = ("shift_fwd", "bug3_div", "lduse_fwd", "cache_data", "cache_probe")
PRIV = ("m1_p5_priv", "m1_p5_tvm_tsr", "m1_p6_atomic", "priv_faults")
SV39 = ("sv39", "sv39_alias", "sv39_faults")
ORACLE = [sys.executable, "-B", "system/oracle.py"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(log, args, marker, fail=False):
    with log.open("w") as f:
        print(json.dumps(list(map(str, args))), file=f, flush=True)
        p = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, timeout=150)
    lines = log.read_text().splitlines()[1:]
    hits = [line for line in lines if line.startswith(marker)]
    require(p.returncode == int(fail) and len(hits) == 1 and
            not any(s.startswith("[PASS]" if fail else "[FAIL]") for s in lines),
            f"expected {marker} in {log}, rc={p.returncode}: {lines[-3:]}")
    return hits[0]


def physical(trace, bus, name):
    # The SRAM path must account for every strobed byte, including zeros.
    # Both probes evict the first PSRAM line before any direct SRAM store.
    direct, dirty, actual = [], bytearray(32), []
    for line in trace.read_text().splitlines():
        row = line.split()
        if row[1] != "S":
            continue
        value, addr, mask = (int(x, 16) for x in row[5:8])
        for i in range(mask.bit_length()):
            b = value >> (8 * i) & 255
            if 0x0f000000 <= addr < 0x0f002000:
                direct.append((addr + i, b))
            if 0x80000000 <= addr < 0x80000020:
                dirty[addr + i - 0x80000000] = b
    expected = list(enumerate(dirty, 0x80000000)) if name in ("cache_probe", "atomic_probe") else []
    aw = responses = 0
    for line in bus.read_text().splitlines():
        row = line.split()
        aw += row[1] == "AW"
        responses += row[1] == "B"
        if row[1] == "W":
            addr = int(row[2], 16) & ~7
            data, mask = (int(x, 16) for x in row[4:6])
            require(mask, "empty AXI write")
            actual.extend((addr + i, data >> (8 * i) & 255)
                          for i in range(8) if mask >> i & 1)
    require(aw == responses and actual == expected + direct, f"physical writes: {bus}")
    return len(actual)


def rejected(name, action, reason):
    try:
        action()
    except ValueError as error:
        require(reason in str(error), f"{name} failed for wrong reason: {error}")
    else:
        raise ValueError(f"{name} accepted")
    print(f"[PASS] rejected {name}")


class Suite:
    def __init__(self, out, build, extra):
        self.out = out
        ref = out / "ref"
        ref.mkdir()
        invoke(out / "build.log", ORACLE + ["build", ref], "[PASS] built isolated ")
        self.inputs = {m: build / "p2" / m / "Vp2_top" for m in MODELS}
        self.inputs.update({name: build / "img" / f"{name}.bin" for name in PROGRAMS + extra})
        self.inputs.update(ref=ref / "ref.so", config=ref / "ref.config")
        self.hashes = {key: sha(path) for key, path in self.inputs.items()}
        require(self.hashes["old"] != self.hashes["ooo"], "identical model binaries")
        paths = [Path("Makefile"), Path("platform/uart.h"), Path("../vsrc/ysyx_22040750.v"), Path("../verif/tb_signatures.h"),
                 Path("sim/cache_tb.sv"), build / "p2/old_soc.v", build / "p2/ooo_soc.v",
                 NEMU / "tests/m1_p9_ref.py", NEMU / "configs/riscv64-ref_defconfig",
                 NEMU / "src/cpu/difftest/ref.c", *Path("rtl").glob("*.sv"), *Path("system").glob("*.*"),
                 *(Path(f"../verif/tests/{name}.S") for name in PROGRAMS[:-1])]
        if extra:
            isa = Path("../../am-kernels/tests/riscv-tests/isa")
            paths.append(isa / "macros/scalar/test_macros.h")
            paths.extend(isa / "rv64ua" / f"{n[3:]}.S" for n in extra if n.startswith("ua_"))
            paths.extend([Path("sim/atomic_tb.sv"), NEMU / "src/isa/riscv32/inst.c",
                          NEMU / "src/memory/vaddr.c", NEMU / "src/memory/paddr.c"])
        if "priv_faults" in extra:
            paths.extend(NEMU / "tests" / f"{n}.S" for n in PRIV if n.startswith("m1_"))
            paths.extend([NEMU / "src/isa/riscv32/reg.c", NEMU / "src/isa/riscv32/system/intr.c",
                          NEMU / "src/isa/riscv32/local-include/reg.h", NEMU / "src/cpu/cpu-exec.c",
                          Path("sim/priv_irq.S"), Path("sim/priv_irq_tb.sv"), build / "priv/priv_irq.bin"])
        if "sv39" in extra:
            paths.extend([NEMU / "src/isa/riscv32/system/mmu.c", Path("sim/sv39_ptw_tb.sv"),
                          Path("sim/sv39_irq.S"), Path("sim/sv39_irq_tb.sv"), build / "sv39/sv39_irq.bin"])
        files = {str(p): sha(p) for p in sorted(paths)}
        files.update({str(path): self.hashes[key] for key, path in self.inputs.items()})
        (out / "inputs.json").write_text(json.dumps(files, indent=2) + "\n")

    def verified(self, key, candidate=None):
        path = candidate or self.inputs[key]
        require(sha(path) == self.hashes[key], f"{key} identity mismatch")
        return path

    def simulate(self, model, name, delay, prefix, *, image=None, fault="none", failure=None,
                 no_clint=False):
        binary = self.verified(model)
        args = [binary, image or self.verified(name), prefix.with_suffix(".trace"),
                prefix.with_suffix(".bus"), str(delay), fault, name]
        if no_clint:
            args.append("--no-clint")
        return invoke(prefix.with_suffix(".log"), args,
                      failure or f"[PASS] model {model} ", bool(failure))

    def check(self, name, left, right, log, failure=False):
        args = ORACLE + ["check", self.verified("ref"), self.verified(name), left, right]
        return invoke(log, args, "[FAIL] oracle " if failure else "[PASS] oracle ", failure)

    def compare(self):
        for name in PROGRAMS:
            for delay in (0, 3):
                base = f"{name}-{delay}"
                traces, cycles, writes = [], [], []
                for m in MODELS:
                    prefix = self.out / f"{base}-{m}"
                    marker = self.simulate(m, name, delay, prefix)
                    traces.append(prefix.with_suffix(".trace"))
                    cycles.append(marker.split("cycle=")[1].split()[0])
                    writes.append(physical(traces[-1], prefix.with_suffix(".bus"), name))
                result = self.check(name, *traces, self.out / f"{base}.log")
                require(writes[0] == writes[1], "physical write byte count")
                print(f"{result} delay={delay} old/ooo={cycles[0]}/{cycles[1]} written={writes[0]}B")

    def exceptions(self, extra):
        # LUI x1, ... ; LD x2,0(x1) / SD x0,0(x1) / JALR x0,0(x1)
        ld, sd, jump = 0x0000b103, 0x0000b023, 0x00008067
        cases = {
            "fetch-zero": ([jump], 1, 0),
            "fetch-sram": ([0x0f0000b7, jump], 1, 0x0f000000),
            "read-clint": ([0x020000b7, ld], 5, None),
            "read-high-alias": ([0x800000b7, ld], 5, None),
            "read-end": ([0x310000b7, ld], 5, None),
            "write-flash": ([0x300000b7, sd], 7, None),
            "write-end": ([0x0f0020b7, sd], 7, None),
            "write-high-alias": ([0x800000b7, sd], 7, None),
        }
        cases.update(extra)
        for key, (code, cause, target) in cases.items():
            prefix = self.out / key
            image = prefix.with_suffix(".bin")
            image.write_bytes(struct.pack(f"<{len(code)}I", *code))
            self.simulate("ooo", "exception", 3, prefix, image=image)
            trace = list(events(prefix.with_suffix(".trace")))
            n = len(code) if target is not None else len(code) - 1
            require(len(trace) == n + 1 and all(row[:3] == ("R", 0x30000000 + 4*i, code[i])
                    for i, row in enumerate(trace[:-1])), f"{key} prefix")
            pc, insn = (target, 0) if target is not None else (0x30000000 + 4*n, code[-1])
            require(trace[-1] == ("T", pc, insn, 0, 0, cause, None), f"{key} trap")
            for row in prefix.with_suffix(".bus").read_text().splitlines():
                _, kind, addr, *_ = row.split()
                require(kind in ("AR", "R") and 0x30000000 <= int(addr, 16) < 0x31000000,
                        f"{key} leaked access")
            print(f"[PASS] ooo {key} pc={pc:#x} cause={cause}")

    def negatives(self):
        rejected("wrong-model", lambda: self.verified("ooo", self.inputs["old"]), "ooo identity")
        other = self.out / "changed.so"
        other.write_bytes(self.inputs["ref"].read_bytes() + b"unexpected version")
        rejected("wrong-ref", lambda: self.verified("ref", other), "ref identity")
        rejected("wrong-image", lambda: self.verified("shift_fwd", self.inputs["bug3_div"]),
                 "shift_fwd identity")
        # Use the original one-slot trace as both oracle inputs. The old
        # side must never pass a second-slot event to the reference.
        base = self.out / "shift_fwd-0-old"
        trace, bus = base.with_suffix(".trace"), base.with_suffix(".bus")
        rows = trace.read_text().splitlines()
        bad = self.out / "different.trace"
        bad.write_text("\n".join(rows[1:]) + "\n")
        mismatch = self.check("shift_fwd", trace, bad, self.out / "different.log", True)
        require("event 0 " in mismatch and "old=" in mismatch, "missed one-sided loss")
        print("[PASS] rejected one-sided loss")
        # Mutate both cores identically to exercise NEMU and structural checks.
        for label, modified, reason in (
            ("lost-retire", rows[1:], " PC"),
            ("lost-trap", rows[:-1], "missing terminal trap"),
            ("wrong-cause", rows[:-1] + [rows[-1][:-1] + "2"], " EBREAK"),
            ("wrong-terminal", rows[:-1] + [rows[-1].replace(" 100073 ", " 73 ")], " instruction"),
            ("lost-store", [s for s in rows if " S " not in s], "missing memory request"),
            ("wrong-result", [rows[0].replace(" 5 30000000 ", " 5 30000001 ")] + rows[1:], "x5 RTL="),
            ("extra-store", ["1 S 0 0 0 1 2000000 1 0"] + rows, "memory="),
        ):
            bad = self.out / f"{label}.trace"
            bad.write_text("\n".join(modified) + "\n")
            line = self.check("shift_fwd", bad, bad, self.out / f"{label}.log", True)
            require(reason in line, f"{label} failed for wrong reason: {line}")
            print(f"[PASS] rejected {label}")
        bad_bus = self.out / "extra-write.bus"
        bad_bus.write_text(bus.read_text() + "99 W 0xf000010 0 0x0 0xff 1\n")
        rejected("extra-AXI-write", lambda: physical(trace, bad_bus, "shift_fwd"), "physical writes")
        for m in MODELS:
            for fault, msg in (("rresp", "AXI RRESP"), ("bresp", "AXI BRESP"),
                               ("timeout", "watchdog timeout")):
                self.simulate(m, "shift_fwd", 3, self.out / f"{m}-{fault}", fault=fault,
                              failure="[FAIL] " + msg)
                print(f"[PASS] rejected {m} {fault}")

    def atomic(self, name):
        from atomic_cases import coverage, mutations
        args = [sys.executable, "-B", "system/atomic_oracle.py",
                self.verified("ref"), self.verified(name)]
        for delay in (0, 3):
            prefix = self.out / f"{name}-{delay}"
            marker = self.simulate("ooo", name, delay, prefix)
            trace = prefix.with_suffix(".trace")
            result = invoke(prefix.with_suffix(".check"), args + [trace], "[PASS] atomic ")
            writes = physical(trace, prefix.with_suffix(".bus"), name)
            cycles = marker.split("cycle=")[1].split()[0]
            coverage(name, trace)
            print(f"{result} delay={delay} cycle={cycles} written={writes}B")
        if name == "ua_amoadd_w":
            rejected("wrong-ua-width", lambda: coverage("ua_amoadd_d", trace), "wrong AMO or width")
        if name == "atomic_probe":
            for label, lines, reason in mutations(trace):
                bad = self.out / f"{label}.trace"
                bad.write_text("\n".join(lines) + "\n")
                line = invoke(bad.with_suffix(".log"), args + [bad], "[FAIL] atomic ", True)
                require(reason in line, f"{label} failed for wrong reason: {line}")
                print(f"[PASS] rejected {label}")

    def privileged(self, name):
        from priv_cases import directed, mutations
        args = [sys.executable, "-B", "system/priv_oracle.py",
                self.verified("ref"), self.verified(name)]
        for delay in (0, 3):
            prefix = self.out / f"{name}-{delay}"
            marker = self.simulate("ooo", name, delay, prefix, no_clint=name != "priv_faults")
            trace, bus = prefix.with_suffix(".trace"), prefix.with_suffix(".bus")
            if name == "priv_faults":
                result = directed(self.verified(name), trace, bus)
            else:
                result = invoke(prefix.with_suffix(".check"), args + [trace], "[PASS] priv ")
            writes = physical(trace, bus, name)
            cycles = marker.split("cycle=")[1].split()[0]
            print(f"{result} delay={delay} cycle={cycles} written={writes}B")
        if name == "m1_p5_priv":
            for label, rows, reason in mutations(trace):
                bad = self.out / f"priv-bad-{label}.trace"
                bad.write_text("".join(" ".join(row) + "\n" for row in rows))
                line = invoke(bad.with_suffix(".log"), args + [bad], "[FAIL] priv ", True)
                require(reason in line, f"{label} failed for wrong reason: {line}")
                print(f"[PASS] rejected priv {label}")
            # A device-free REF must detect the extra MTIP bit from the original CLINT.
            mismatch = self.out / "priv-mtip"
            self.simulate("ooo", name, 3, mismatch)
            line = invoke(mismatch.with_suffix(".check"), args + [mismatch.with_suffix(".trace")],
                          "[FAIL] priv ", True)
            require("pc=0x300000fc x6 RTL=0x82 REF=0x2" in line, f"expected MTIP mismatch: {line}")
            print("[PASS] rejected priv mismatched MTIP")

    def translated(self, name):
        from sv39_cases import mutations, physical as sv39_physical
        from sv39_faults import check
        image = self.verified(name)
        args = [sys.executable, "-B", "system/sv39_oracle.py", self.verified("ref"), image]
        baseline = self.verified("sv39")
        for delay in (0, 3):
            prefix = self.out / f"{name}-{delay}"
            marker = self.simulate("ooo", name, delay, prefix, no_clint=True)
            trace = prefix.with_suffix(".trace")
            if name == "sv39_faults":
                result = check(image, trace)
            else:
                result = invoke(prefix.with_suffix(".check"), args + [trace, baseline], "[PASS] sv39 ")
            writes = sv39_physical(trace, prefix.with_suffix(".bus"))
            cycles = marker.split("cycle=")[1].split()[0]
            print(f"{result} delay={delay} cycle={cycles} written={writes}B")
        for label, rows, reason in mutations(trace, name):
            bad = self.out / f"sv39-bad-{label}.trace"
            bad.write_text("".join(" ".join(row) + "\n" for row in rows))
            if name == "sv39_faults":
                rejected(f"sv39 {label}", lambda: check(image, bad), reason)
            else:
                line = invoke(bad.with_suffix(".log"), args + [bad, baseline], "[FAIL] sv39 ", True)
                require(reason in line, f"{label} failed for wrong reason: {line}")
                print(f"[PASS] rejected sv39 {label}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, default=Path("build"))
    parser.add_argument("--atomic", action="store_true")
    parser.add_argument("--priv", action="store_true")
    parser.add_argument("--sv39", action="store_true")
    args = parser.parse_args()
    extra, faults = (), {}
    if args.atomic or args.priv or args.sv39:
        from atomic_cases import UA, fault_cases
        require(len(UA) == 18, "incomplete RV64A AMO matrix")
        extra, faults = ("atomic_probe", "atomic_jobs", *UA, "ua_lrsc"), fault_cases()
    priv = PRIV if args.priv or args.sv39 else ()
    vm = SV39 if args.sv39 else ()
    folder = "sv39" if vm else "priv" if priv else "p3" if extra else "p2"
    out = Path(tempfile.mkdtemp(prefix="run-", dir=args.build / folder))
    print(f"Evidence {out}", flush=True)
    native = [NEMU / ".config", NEMU / "build/riscv64-nemu-interpreter-so",
              NEMU / "build/riscv64-nemu-interpreter"]
    def state():
        return {str(p): sha(p) if p.is_file() else None for p in native}
    before = state()
    try:
        suite = Suite(out, args.build, extra + priv + vm)
        suite.compare()
        suite.exceptions(faults)
        suite.negatives()
        for name in extra:
            suite.atomic(name)
        for name in priv:
            suite.privileged(name)
        for name in vm:
            suite.translated(name)
        for key in suite.inputs:
            suite.verified(key)
    finally:
        require(state() == before, "native NEMU files changed")
    print("[PASS] system and native NEMU file checks")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit(f"[FAIL] {error}")
