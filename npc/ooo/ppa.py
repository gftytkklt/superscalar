"""Map an OOO core or cache adapter with the Nangate45 typical library.

Pre-layout, ideal clock, internal setup paths only. iEDA's vectorless estimate
uses report_power -toggle 0.1. Keep net switching separate to expose zeroes.
--external-time repeats STA at 250 MHz on the same 500 MHz mapping.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


FLOW = Path(__file__).resolve().parents[2] / "yosys-sta"
LIB = FLOW / "pdk/nangate45/lib/Nangate45_typ.lib"
STA = FLOW / "scripts/sta.tcl"
SDC = FLOW / "scripts/default.sdc"
IEDA = FLOW / "bin/iEDA"
MHZ = 500


def synth_script(sources, depth, divider, platform, *, external_time=False,
                 bridge=None, width=None, predict=None):
    # The system Yosys 0.33 lacks the clockgate pass used by yosys-sta.
    flags = "-DOOO_LEGACY_DIV" if divider == "legacy" else ""
    if external_time:
        flags = "-DOOO_EXTERNAL_TIME " + flags
    top = "ooo_cache_core" if bridge else "ooo_core"
    params = f"-chparam ROB_DEPTH {depth} -chparam PLATFORM {int(platform)}"
    if bridge:
        params += f" -chparam PIPE_FETCH {int(bridge == 'pipeline')}"
    if width:
        params += f" -chparam WIDTH {width}"
    if predict is not None:
        params += f" -chparam PREDICT {predict}"
    reads = "\n".join(f'read_verilog -sv {flags} "{src}"' for src in sources)
    return f"""{reads}
hierarchy -check -top {top} {params}
synth -top {top} -flatten -noabc
check -assert
scc -expect 0
dfflibmap -liberty "{LIB}"
abc -D {1000000 // MHZ} -liberty "{LIB}" -constr abc.sdc
# Weak NOR4 drivers exceeded the load limit in all four unsized runs.
# Nangate45 X2 has the same pins and function, with twice the drive.
chtype -map NOR4_X1 NOR4_X2
hilomap -singleton -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
splitnets -ports -format __v
opt_clean -purge
read_liberty -lib "{LIB}"
check -mapped -assert
tee -o stat.txt stat -liberty "{LIB}"
write_verilog -noattr -noexpr -nohex -nodec -defparam {top}.netlist.v
"""


def number(report, pattern):
    match = re.search(pattern, report, re.MULTILINE)
    if not match:
        raise ValueError(f"Missing report field: {pattern}")
    return float(match[1])


def metrics(run, top="ooo_core"):
    stat = (run / "stat.txt").read_text()
    timing = (run / f"{top}.rpt").read_text()
    caps = (run / f"{top}.cap").read_text()
    power = (run / f"{top}.pwr").read_text()
    log = (run / "sta.log").read_text()
    cells = int(number(stat, r"Number of cells:\s+(\d+)"))
    if not cells or cells != number(log, rf"design {top} inst num: (\d+)"):
        raise ValueError("Mapped cell count disagrees with the linked design")

    # The worst setup path includes the endpoint's setup check in slack.
    paths = []
    for line in timing.splitlines():
        row = [item.strip() for item in line.split("|")[1:-1]]
        if len(row) == 8 and row[1:3] == ["core_clock", "max"]:
            paths.append((float(row[6]), float(row[3].rstrip("rf")), row[0], float(row[7])))
    if not paths:
        raise ValueError("No core_clock max path reported")
    # Reports round slack to ps. Preserve the report order when paths tie.
    slack, delay, endpoint, freq = min(paths, key=lambda path: path[0])
    cap_slacks = [float(val) for line in caps.splitlines()
                  if "/" in line and len(line.split("|")) == 8
                  for val in re.findall(r"(-?[\d.]+)[rf]", line.split("|")[4])]
    if not cap_slacks:
        raise ValueError("No capacitance slack reported")
    return {
        "cells": cells,
        "area_um2": number(stat, rf"Chip area for module '\\{top}':\s+([\d.]+)"),
        "setup_endpoint": endpoint,
        "path_delay_ns": delay,
        "setup_slack_ns": slack,
        "setup_tns_ns": number(timing, r"\|\s*core_clock\s*\|\s*max\s*\|\s*(-?[\d.]+)\s*\|$"),
        "internal_setup_MHz": freq,
        "min_reported_cap_slack": min(cap_slacks),
        "vectorless_total_W": number(power, r"^Total Power\s+==\s+([\d.+eE-]+) W"),
        "net_switch_W": number(power, r"^Net Switch Power\s+==\s+([\d.+eE-]+)"),
        "lib_range_warnings": log.count("val outside table ranges"),
    }


def measure(run, top, mhz):
    clock = "clk" if top == "ooo_core" else "I_sys_clk"
    env = dict(os.environ, CLK_PORT_NAME=clock, CLK_FREQ_MHZ=str(mhz),
               TMPDIR=str(run), GLOG_logtostderr="1")
    netlist = run / f"{top}.netlist.v"
    with (run / "sta.log").open("w") as out:
        subprocess.run([IEDA, "-script", STA, SDC, netlist, top, "nangate45"], check=True,
                       cwd=run, env=env, stdout=out, stderr=subprocess.STDOUT)
    return {"clock_MHz": mhz, **metrics(run, top)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, choices=(4, 8), required=True)
    parser.add_argument("--divider", choices=("legacy", "compact"), required=True)
    parser.add_argument("--platform", action="store_true")
    parser.add_argument("--external-time", action="store_true")
    parser.add_argument("--bridge", choices=("serial", "pipeline"))
    parser.add_argument("--width", type=int, choices=(1, 2))
    parser.add_argument("--predict", type=int, choices=(0, 1))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("sources", nargs="+", type=Path)
    args = parser.parse_args()

    # Never consume reports left by an earlier failed run.
    args.out.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=args.out.resolve(), prefix="run-"))
    print(f"ROB {args.depth} reports: {run}", flush=True)
    sources = [src.resolve(strict=True) for src in args.sources]
    top = "ooo_cache_core" if args.bridge else "ooo_core"
    (run / "synth.ys").write_text(synth_script(sources, args.depth, args.divider, args.platform,
                                              external_time=args.external_time,
                                              bridge=args.bridge, width=args.width, predict=args.predict))
    (run / "abc.sdc").write_text("set_driving_cell BUF_X8\nset_load 1.6\n")
    inputs = [*sources, LIB, STA, SDC, IEDA, FLOW / "scripts/common.tcl",
              FLOW / "scripts/pdk/nangate45.tcl", Path(__file__).resolve(),
              run / "synth.ys", run / "abc.sdc", Path(shutil.which("yosys")),
              Path(shutil.which("yosys-abc"))]

    def identify():
        return {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs}

    hashes = identify()
    with (run / "yosys.log").open("w") as out:
        subprocess.run(["yosys", "-s", "synth.ys"], check=True, cwd=run,
                       env=dict(os.environ, TMPDIR=str(run)), stdout=out, stderr=subprocess.STDOUT)
    summary = {"rob_depth": args.depth, "divider": args.divider, "platform": args.platform,
               "external_time": args.external_time, "top": top, "bridge": args.bridge,
               "width_override": args.width, "predict_override": args.predict, **measure(run, top, MHZ)}
    netlist = run / f"{top}.netlist.v"
    summary["netlist_sha256"] = hashlib.sha256(netlist.read_bytes()).hexdigest()
    if args.external_time:
        slow = run / "at250"
        slow.mkdir()
        for path in (netlist, run / "stat.txt"):
            shutil.copyfile(path, slow / path.name)
        summary["at250"] = measure(slow, top, 250)
        if netlist.read_bytes() != (slow / netlist.name).read_bytes():
            raise RuntimeError("Different mappings for 500 and 250 MHz")

    if identify() != hashes:
        raise RuntimeError("Synthesis or STA inputs changed during the run")
    print(json.dumps(summary, allow_nan=False))
    summary["sha256"] = hashes
    (run / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
