#!/usr/bin/env python3
"""Run the real bare-core regressions and corrupt only a temporary copy.

Logs, signatures, generated models and counterexamples stay in the printed
directory. Add --formal for the bounded checks and formal negative control.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def exercise(dst, formal):
    src = Path(__file__).resolve().parent
    for pattern in ("Makefile", "tb*.cpp", "tb*.h", "assert/*.sv", "tests/*.S",
                    "boot/*.S", "formal/*.sv", "formal/*.sby", "formal/trim_rtl.py",
                    "../scripts/linker-soc.ld", "../scripts/linker-sram.ld",
                    "../vsrc/ysyx_22040750.v"):
        for f in src.glob(pattern):
            to = dst / os.path.relpath(f, src)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, to)
    build = dst.parent / "build"
    logs = dst.parent / "logs"
    logs.mkdir()
    env = os.environ.copy()
    env.pop("VTB_MAXT", None)
    env["CCACHE_DIR"] = str(dst.parent / "ccache")

    def run(label, *args, error=None, cmd=None, **changes):
        path = logs / (label + ".log")
        with path.open("wb") as out:
            result = subprocess.run(cmd or ["make", "-s", "BUILD=" + str(build), *args],
                                    cwd=dst, env={**env, **changes}, stdout=out,
                                    stderr=subprocess.STDOUT, timeout=600)
        log = path.read_text(errors="replace")
        if error is None:
            ok = result.returncode == 0
        else:
            ok = result.returncode > 0 and error in log
        if not ok:
            raise RuntimeError(f"unexpected status {result.returncode} or output in {path}")
        print(f"{label} rc={result.returncode} expected={'failure' if error else 'success'}",
              flush=True)
        return log

    def require(ok, description):
        if not ok:
            raise RuntimeError(description)

    tests = sorted((dst / "tests").glob("*.S"))
    names = [t.stem for t in tests]
    require(len(names) == 15, "expected 15 microtests")
    log = run("all", "all")
    require(sorted(re.findall(r"^\[SIGNATURE\] (\w+) MATCH$", log, re.M)) == names,
            "incomplete flash regression")
    for mode in ("assert", "assert-cache"):
        log = run(mode, mode)
        require(sorted(re.findall(r"^PASS (\w+)$", log, re.M)) == names, f"incomplete {mode}")
    partial = (build / "assertc_partial_store.log").read_text()
    require(partial.count(" A  addr=0x80100000 ") == 3, "missing partial-store refill")
    for name in names:
        log = run("ptest-" + name, "ptest", "T=" + name)
        require(f"[SIGNATURE] {name} MATCH" in log, "missing PMEM result")
    run("axiburst", "axiburst")
    run("pboot", "pboot")
    run("pboot-small", "pboot", "PB_N=8")
    for n in ("0", "7", "4194312"):
        run("bad-size-" + n, "pboot", "PB_N=" + n, error="PB_N must")
    run("empty-set", "all", "TESTS=", error="unregistered tests")
    run("empty-assert", "assert", "ASSERTS=", error="assertion source list mismatch")
    run("empty-formal", "formal", "SBYS=", error="formal config list mismatch")
    run("timeout", "run", "T=bug2_csr", VTB_MAXT="1", error="[TIMEOUT]")
    run("bad-timeout", "run", "T=bug2_csr", VTB_MAXT="-1", error="invalid VTB_MAXT")

    # Changing the linker script with an old timestamp must invalidate images.
    linker = dst.parent / "scripts/linker-soc.ld"
    image = build / "img/bug2_csr.bin"
    stamp = image.stat().st_mtime_ns
    linker.write_text(linker.read_text() + "\n/* fingerprint test */\n")
    os.utime(linker, (1, 1))
    run("old-mtime", "bins")
    require(image.stat().st_mtime_ns > stamp, "reused stale image")
    model = build / "obj_dir/Vnpc"
    for size in (0, 0x120000, 0x120001, 0x200000, 0x200001):
        padded = dst / "bug2_csr.bin"
        padded.write_bytes(image.read_bytes())
        with padded.open("ab") as f:
            f.truncate(size)
        run(f"image-{size:x}", cmd=[model, padded],
            error=None if 0 < size <= 0x200000 else "invalid image size")
    unknown = dst / "unknown.bin"
    shutil.copyfile(image, unknown)
    run("unknown", cmd=[model, unknown], error="no result contract")

    # Replace each last success store by a NOP. This also catches zero expected
    # values silently inherited from calloc. Rebuild the 15 mutated images once.
    original = {t: t.read_text() for t in tests}
    for t, source in original.items():
        i = re.search(r"^\s*ebreak\b", source, re.M).start()
        stores = list(re.finditer(r"^[ \t]*s[bdw]\s+.*$", source[:i], re.M))
        last = stores[-1]
        t.write_text(source[:last.start()] + "  nop" + source[last.end():])
    run("build-no-store", "bins")
    for name in names:
        run("no-store-" + name, cmd=[model, build / "img" / (name + ".bin")],
            error=f"[SIGNATURE] {name} FAIL")
    for t, source in original.items():
        t.write_text(source)

    bad = dst / "tests/inst_misaligned.S"
    bad.write_text(original[bad].replace("li s0, 0", "li s0, 1", 1))
    for mode in ("all", "run", "ptest", "assert", "assert-cache"):
        run("fail-" + mode, mode, "T=inst_misaligned", error="wrote failure slot +16")
    bad.write_text(original[bad].replace("li a0, 0", "li a0, 1", 1))
    run("fail-a0", "run", "T=inst_misaligned", error="nonzero a0")
    bad.write_text(original[bad])
    case = dst / "tests/cache_data.S"
    case.write_text(original[case].replace("0xaabbccdd", "0xaabbccdc"))
    run("wrong-value", "run", "T=cache_data", error="got=00000000aabbccdc")
    case.write_text(original[case].replace("0x80100000", "0x50000000"))
    run("unmapped", "run", "T=cache_data", error="unmapped memory address")
    case.write_text(original[case])

    # Counterexamples for the split bridge. Never edit the RTL under test in src.
    tb = dst / "tb_axiburst.cpp"
    source = tb.read_text()
    for label, before, after, error in (
        ("early", "bool(d->O_m_rlast)", "true", "RLAST at beat 0"),
        ("late", "bool(d->O_m_rlast)", "false", "RLAST at beat 3"),
        ("missing", "if (d->O_m_rvalid &&", "if (false &&", "T1 read burst completes"),
        ("range", "0x80000020", "0x80100000", "mock address out of range"),
    ):
        tb.write_text(source.replace(before, after, 1))
        run("bridge-" + label, "axiburst", error=error)
    tb.write_text(source)
    run("bridge-restore", "axiburst")

    # Flip one monitor expectation. Only bug3_div exercises it in this suite.
    check = dst / "assert/div_zero_check.sv"
    source = check.read_text()
    check.write_text(source.replace("if (quotient !=", "if (quotient =="))
    run("bad-assert", "assert", error="DIV-zero: quotient=")
    check.write_text(source)
    run("assert-restore", "assert")

    if formal:
        log = run("formal", "formal")
        require(log.count("DONE (PASS, rc=0)") == 8, "missing BMC or cover job")
        props = dst / "formal/props_pipeline.sv"
        source = props.read_text()
        props.write_text(source.replace("assert (wb_rd == rd)", "assert (wb_rd != rd)"))
        run("bad-formal", "formal", error="Assert failed in pipeline_equiv")
        props.write_text(source)
    print(f"PASS {len(list(logs.glob('*.log')))} controls", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formal", action="store_true")
    args = parser.parse_args()
    work = Path(tempfile.mkdtemp(prefix="npc-verif-"))
    print(f"Isolated workspace: {work}", flush=True)
    exercise(work / "verif", args.formal)
