"""Offline cross-check of the two probe batches and the final integration captures."""
import csv
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent


def check(ok, label):
    if not ok:
        raise SystemExit("FAILED " + label)


def read(name):
    return (HERE / "logs" / (name + ".log")).read_text()


def rows(path):
    with path.open() as f:
        return [row[:6] for row in csv.reader(f, delimiter="\t")][1:]


def main():
    for mode in ("on", "off"):
        s = read(mode)
        check(s.count("PASS=66 FAIL=0 SKIP=1 TIMEOUT=0 UNDET=0 PERF_INVALID=0") == 1
              and re.findall("^SKIP (.*)$", s, re.M) == ["rv64ui-p-ma_data"]
              and len(set(re.findall("^PASS (.*)$", s, re.M))) == 66, mode)
    summary = read("cpu-summary")
    check(len(set(re.findall(r"^\[(.+)\] PASS$", summary, re.M))) == 36
          and re.findall(r"^\[(.+)\] XFAIL$", summary, re.M) == ["wrong"]
          and "results: 37/37" in summary, "CPU")
    p9 = read("p9")
    check(len(set(re.findall("^(.*): PASS$", p9, re.M))) == 73
          and all(f"Negative control {name}: detected DIFF ABORT" in p9
                  for name in ("pc", "gpr")), "P9")
    for t in ("add", "clint_probe", "mtime_probe", "regression"):
        s = re.sub(r"\x1b\[[0-9;]*m", "", read("installed-" + t))
        pc = re.findall(r"HIT GOOD TRAP at pc = (0x[0-9a-fA-F]+)", s)
        check(len(pc) == 2 and int(pc[0], 16) == int(pc[1], 16)
              and s.count("PERF-CHECK OK") == 3
              and not any(x in s for x in ["ABORT", "BAD TRAP", "reach SIM_END", "SDRAMPROBE "]), t)
    check("t=16 reach SIM_END" in read("installed-limit") and "[dummy] ERROR" in read("stop"), "limit")
    with zipfile.ZipFile(HERE / "raw-logs.zip") as z:
        check(z.testzip() is None, "archive")
        check(z.read("verif/all.log").count(b"RESULT: PASS") == 15, "microtests")
        for mode in ("assert", "assert-cache"):
            check(len(re.findall(rb"^PASS ", z.read("verif/" + mode + ".log"), re.M)) == 15, mode)
        check(sum(z.read(n).count(b"RESULT: PASS") for n in z.namelist()
                  if n.startswith("verif/ptest-")) == 15, "ptest")
        formal = z.read("verif/formal.log")
        for unit in ("div", "axiburst", "icache", "pipeline"):
            for mode in ("bmc", "cover"):
                check(f"{unit}-{mode}] DONE (PASS, rc=0)".encode() in formal, unit + "-" + mode)
    final = rows(HERE / "probes-final.tsv")
    check(len(final) == 147 and final == rows(STAGE / "probes/outcomes.tsv"), "probe results")
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(HERE / "probes-final.zip") as z:
        z.extractall(td)
        check(rows(Path(td) / "outcomes.tsv") == final, "final table")
        subprocess.run([sys.executable, "-B", STAGE / "probes/run_probes.py",
                        "--out", td, "--check-logs"], check=True)
        check(not any(b"SDRAMPROBE " in p.read_bytes() for p in (Path(td) / "log").glob("*.log")),
              "SDRAM probe")
    print("PASS integration, formal, controls and probe replay")


if __name__ == "__main__":
    main()
