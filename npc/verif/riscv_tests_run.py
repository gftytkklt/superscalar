"""Run the RV64 UI/UM suite. Never reuse an earlier image or log as a result."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Pin the expected names independently of source discovery and compiler output.
SUITE = {
    "rv64ui": """add addi addiw addw and andi auipc beq bge bgeu blt bltu bne
        fence_i jal jalr lb lbu ld ld_st lh lhu lui lw lwu ma_data or ori sb sd
        sh simple sll slli slliw sllw slt slti sltiu sltu sra srai sraiw sraw
        srl srli srliw srlw st_ld sub subw sw xor xori""",
    "rv64um": """div divu divuw divw mul mulh mulhsu mulhu mulw rem remu remuw remw""",
}
ANSI = re.compile(r"\033\[[0-9;]*m")
GOOD = {
    "npc": r"^\d+: HIT GOOD TRAP at pc = (0x[\da-fA-F]+)$",
    "nemu": r"^(?:\[[^]\n]+\] )?nemu: HIT GOOD TRAP at pc = (0x[\da-fA-F]+)$",
}


def classify(target, diff, status, raw):
    text = ANSI.sub("", raw)
    if status == 124 or "reach SIM_END" in text:
        return "TIMEOUT", f"watchdog (rc={status})"
    if status or re.search(r"HIT BAD TRAP|ABORT|finish requested by RTL|does not match|%Error", text):
        return "FAIL", f"abnormal exit or failure marker (rc={status})"
    # With DIFF, REF may also log its own trap. Never count it as the DUT.
    primary = re.findall(GOOD[target], text, re.M)
    ref = re.findall(GOOD["nemu"], text, re.M) if diff and target == "npc" else []
    if (len(primary) != 1 or len(ref) != int(diff) or text.count("HIT GOOD TRAP") != 1 + len(ref)
            or (ref and int(primary[0], 16) != int(ref[0], 16))):
        return "UNDET", "missing, malformed or conflicting terminal"
    if target == "npc":
        modes = re.findall(r"^difftest: (\w+)$", text, re.M)
        if modes != ["ON" if diff else "OFF"]:
            return "FAIL", "DIFF mismatch or missing startup record"
        if diff and re.findall(r"^init difftest at port (.*)$", text, re.M) != ["0"]:
            return "FAIL", "REF initialization mismatch"
    return "PASS", "-"


def measurement(raw):
    """Retain ebreak cycles separately from the usability of this sample."""
    text = ANSI.sub("", raw)
    def window(name):
        return re.findall(r"^PERF\[" + name + r"\]: cycles=(\d+) retire=(\d+)\b", text, re.M)
    cycles, final = window("ebreak"), window("final")
    if len(cycles) != 1 or int(cycles[0][0]) <= 0 or text.count("PERF[ebreak]:") != 1:
        return "-", "INVALID"
    checks = re.findall(r"^PERF-CHECK OK (\w+)", text, re.M)
    valid = (len(final) == 1 and text.count("PERF[final]:") == 1
             and int(final[0][0]) == int(cycles[0][0]) + 1
             and 0 < int(final[0][1]) == int(cycles[0][1]) <= int(final[0][0]) and "PERF-CHECK FAIL" not in text
             and sorted(checks) == ["cat_sum", "fetch", "pipeline"]
             and text.rstrip().endswith("bye ysyx!"))
    return cycles[0][0], "OK" if valid else "INVALID"


def check_sources(rt, skip_file):
    cases = {}
    for ext, names in SUITE.items():
        src = rt / "isa" / ext
        found = {f.stem for f in src.glob("*.S") if f.is_file() and f.stat().st_size}
        missing = found ^ set(names.split())
        if missing:
            raise ValueError(f"{ext} suite mismatch: {sorted(missing)}")
        cases.update({f"{ext}-p-{n}": src / f"{n}.S" for n in sorted(found)})
    skips = {}
    for line in skip_file.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, reason = line.split(maxsplit=1)
        if name not in cases or name in skips or not reason.strip():
            raise ValueError(f"bad skip: {line}")
        skips[name] = reason
    if set(skips) - {"rv64ui-p-ma_data"}:
        raise ValueError("skip list contains an unapproved exclusion")
    return cases, skips


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    env = os.environ
    target = env.get("TARGET", "npc")
    mode = env.get("DIFF", "0")
    limit, wall = int(env.get("MAXCYC", "1000000")), int(env.get("WALL", "120"))
    if target not in GOOD or mode not in ("0", "1") or min(limit, wall) <= 0:
        raise ValueError("expected TARGET=npc|nemu DIFF=0|1 and positive MAXCYC,WALL")
    if target == "nemu" and mode == "1":
        raise ValueError("DIFF=1 requests NPC/REF comparison. Use TARGET=npc")
    diff = mode == "1"
    if target == "npc":
        if env.get("WAVE_ON") == "1" or any(env.get(key) for key in
                                             ("CACHESIM_TRACE", "PERF_CTR_TRACE", "RETIRE_TRACE")):
            raise ValueError("use a single-case simulation for trace/wave output")
    rt = Path(env.get("RT_DIR", ROOT / "am-kernels/tests/riscv-tests")).resolve()
    cases, skips = check_sources(rt, Path(env.get("SKIP_FILE", HERE / "riscv_tests_skip.txt")))
    if "LOGDIR" in env:
        logs = Path(env["LOGDIR"]).resolve()
        logs.mkdir(parents=True, exist_ok=True)
        if any(logs.iterdir()):
            raise ValueError(f"LOGDIR is not empty: {logs}")
    else:
        parent = HERE / "build/rvtests_logs"
        parent.mkdir(parents=True, exist_ok=True)
        logs = Path(tempfile.mkdtemp(prefix=target + "-", dir=parent))
    out = Path(env.get("OUT", logs / f"RISCV_TESTS_RESULT_{target}.md"))
    if out.exists():
        raise ValueError(f"refusing to overwrite {out}")
    print(f"[runner] logs: {logs}", flush=True)
    if target == "npc":
        binary = Path(env.get("SOC_BIN", ROOT / "npc/build/ysyxSoCFull")).resolve()
        if "SOC_BIN" not in env:
            subprocess.run(["make", "-C", ROOT / "npc", f"DIFF={mode}", "build/ysyxSoCFull"],
                           check=True)
    else:
        binary = Path(env.get("NEMU_BIN", ROOT / "nemu/build/riscv64-nemu-interpreter")).resolve()
    ref = Path(env.get("REF_SO", ROOT / "nemu/build/riscv64-nemu-interpreter-so")).resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK) or (diff and not ref.is_file()):
        raise ValueError("missing executable or REF")
    if diff:
        # Symbols alone cannot detect a library that loses the IRQ target PC.
        with (logs / "ref-abi.log").open("xb") as abi:
            subprocess.run([sys.executable, ROOT / "nemu/tests/m1_p9_ref.py", "--abi", ref],
                           stdout=abi, stderr=subprocess.STDOUT, check=True, timeout=wall)
    images = logs / "images"
    images.mkdir()
    subprocess.run([HERE / "riscv_tests_build.sh", target], check=True,
                   env=dict(env, RT_DIR=str(rt), RVTEST_OUT=str(images),
                            RVTEST_HEADER_HASH=str(logs / "header.sha256")))
    if {f.name for f in images.iterdir()} != set(cases) | {t + ".bin" for t in cases}:
        raise ValueError("incomplete or unexpected build output")
    manifest = {"target": target, "diff": diff, "binary": str(binary), "sha256": sha(binary),
                "ref": str(ref) if diff else None, "ref_sha256": sha(ref) if diff else None,
                "source_header": sha(rt / "env/p/riscv_test.h"),
                "adapted_header": (logs / "header.sha256").read_text().strip(), "cases": {}}
    for t, source in cases.items():
        elf, image = images / t, images / (t + ".bin")
        if not elf.read_bytes().startswith(b"\x7fELF") or image.stat().st_size == 0:
            raise ValueError(f"invalid ELF or image for {t}")
        manifest["cases"][t] = {"source": sha(source), "elf": sha(elf), "image": sha(image)}
    (logs / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    counts = dict.fromkeys(["PASS", "FAIL", "SKIP", "TIMEOUT", "UNDET"], 0)
    rows = []
    invalid = 0
    for name in cases:
        cycles, perf = "-", "-"
        if name in skips:
            result, reason = "SKIP", skips[name]
        else:
            image = images / (name + ".bin")
            log = logs / (name + ".log")
            args = [binary]
            if target == "nemu":
                args += ["-b", "-l", logs / (name + ".nemu.log")]
            args.append(image)
            if diff:
                args.append(ref)
            with log.open("xb") as stream:
                run = subprocess.run(["timeout", "-k", "5s", f"{wall}s", *args],
                                     stdout=stream, stderr=subprocess.STDOUT,
                                     env=dict(env, SIM_END=str(limit * 2)))
            text = log.read_text(errors="replace")
            result, reason = classify(target, diff, run.returncode, text)
            if target == "npc" and result == "PASS":
                cycles, perf = measurement(text)
                invalid += (perf != "OK")
        counts[result] += 1
        rows.append(f"| {name} | {result} | {cycles} | {perf} | {reason} |")
        print(result, name, flush=True)
    summary = " ".join(f"{key}={n}" for key, n in counts.items())
    with out.open("x") as stream:
        print(f"# riscv-tests 结果（TARGET={target}）\n", file=stream)
        print(f"运行模型 {binary}，DIFF={int(diff)}，MAXCYC={limit}，WALL={wall}", file=stream)
        print(f"\n日志与身份清单 {logs}\n\n{summary} PERF_INVALID={invalid}\n", file=stream)
        print("| 测试 | 结果 | ebreak 周期 | 性能自检 | 备注 |\n|---|---|---|---|---|", file=stream)
        print(*rows, sep="\n", file=stream)
    print(f"[runner] {summary} PERF_INVALID={invalid}\n[runner] {out}")
    return int(bool(invalid or counts["PASS"] != len(cases) - len(skips)))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"[runner] {exc}")
