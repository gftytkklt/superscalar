"""Sample zero-delay mapped core nets over the IPC window.

This reports only Liberty input pin charging (C * V^2 per rising event).
It excludes cell-internal energy, glitches, leakage, wires, clock tree, output
loads and caches. No frequency or timing closure is assumed. Run in npc/ooo
with --ppa and --ipc pointing to matching mapped and measured run directories.
The ROM delivers hits directly. All 4,430 retirements and EBREAK are checked
against the cached trace, plus the exact cycle and slot in the warm window.
"""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path("system").resolve()))
from ipc import HEADER, MEASURE, STRIDE, WARMUP, program
from oracle import require
from run import sha
from ppa import LIB

FIRST = HEADER + WARMUP * STRIDE
COUNT = MEASURE * STRIDE


def loads(lib, design, cells):
    """Fail closed on changes to the Nangate45 and split-net Yosys formats."""
    require(re.search(r"capacitive_load_unit\s*\(1,ff\)", lib), "expected femtofarads")
    voltage = float(re.search(r"nom_voltage\s*:\s*([.\d]+)", lib)[1])
    pins = {}
    for cell in re.finditer(r"^  cell \((\w+)\) \{(.*?)^  \}", lib, re.M | re.S):
        port = {}
        for pin in re.finditer(r"^\s*pin \((\w+)\) \{(.*?)(?=^\s+pin \(|\Z)", cell[2], re.M | re.S):
            direction = re.search(r"\bdirection\s*:\s*(\w+)", pin[2])[1]
            cap = re.search(r"^\s*capacitance\s*:\s*([\d.]+)\s*;", pin[2], re.M)
            port[pin[1]] = float(cap[1]) if direction == "input" else None
        pins[cell[1]] = port

    caps = defaultdict(float)
    count = sinks = clocks = 0
    for cell in re.finditer(r"^  (\w+) (\w+) \(\n(.*?)^  \);", design, re.M | re.S):
        count += 1
        signals = dict(re.findall(r"\.(\w+)\((\S+?)\s*\)", cell[3]))
        require(signals.keys() == pins[cell[1]].keys(), f"pins for {cell[2]}")
        for pin, net in signals.items():
            cap = pins[cell[1]][pin]
            if cap is not None:
                require((pin == "CK") == (net == "clk"), "non-direct clock")
                clocks += pin == "CK"
                sinks += 1
                caps[net] += cap
    require(count == cells and clocks > 0 and all(c > 0 for c in caps.values()), "cell coverage")
    return voltage, caps, sinks, clocks


TB = """
module tb;
    reg clk = 0, rst = 1;
    reg [63:0] platform_time = 0;
    wire mtip=0, imem_error=0, dmem_ready=0, dmem_error=0, fence_ready=0;
    wire [63:0] dmem_rdata=0;
    wire [63:0] imem_addr, retire_pc, retire_pc1, retire_data, retire_data1, trap_pc, trap_target, trap_tval;
    wire [31:0] retire_insn, retire_insn1;
    wire [4:0] retire_rd, retire_rd1;
    wire [3:0] trap_cause;
    wire dmem_valid, fence_req, trap_irq, trap_to_s, trap_valid, retire_valid, retire_valid1;
    reg [31:0] mem[0:255];
    wire [7:0] index = imem_addr[9:2];
    wire imem_valid = !rst;
    wire imem_valid1 = WIDTH == 2 && !rst && imem_addr[4:2] != 7;
    // The masked neighbour at word 7 wraps within the line, like wide_soc.py.
    wire [7:0] neighbour = {index[7:3], index[2:0] + 3'd1};
    wire [31:0] imem_data = rst ? 0 : mem[index];
    wire [31:0] imem_data1 = rst ? 0 : mem[neighbour];
    ooo_core dut (PORTS);
    integer cycle, n=0;
    reg active=0;
    task sample;
    begin
        $write("S %0d ", cycle);
        DATA
    end
    endtask
    initial begin
        for(integer i=0;i<256;i=i+1) mem[i]=0;
        $readmemh("image.hex",mem,0,LAST_WORD);
        for(cycle=0;cycle<15000;cycle=cycle+1) begin
            rst=cycle<10;
            platform_time=rst ? 0 : (cycle-10)/500;
            #5;
            if(!rst) begin
                if ((^{retire_valid,retire_valid1,trap_valid,imem_addr})===1'bx || dmem_valid!==0 ||
                    fence_req!==0 || imem_addr[63:10]!=54'hc0000 || (retire_valid1 && !retire_valid) || (retire_valid && trap_valid))
                    $fatal(1,"bad output at %d",cycle);
                if(n==FIRST && retire_valid) active=1;
                if(active) sample();
                if(n==STOP && retire_valid) active=0;
                if(retire_valid)
                    $display("R %0d 0 %h %h %h %h",cycle,retire_pc,retire_insn,retire_rd,retire_rd ? retire_data : 0);
                if(retire_valid1)
                    $display("R %0d 1 %h %h %h %h",cycle,retire_pc1,retire_insn1,retire_rd1,retire_rd1 ? retire_data1 : 0);
                if(trap_valid) begin
                    $display("T %0d %h %h %h %h",cycle,trap_pc,retire_insn,trap_cause,trap_irq);
                    $finish;
                end
                n=n+retire_valid+retire_valid1;
            end
            clk=1; #5; clk=0;
        end
        $fatal(1,"timeout");
    end
endmodule
"""


def compile_model(netlist, design, nets, width, out):
    def run(command, log):
        with (out / log).open("w") as f:
            subprocess.run(command, stdout=f, stderr=subprocess.STDOUT, check=True,
                           cwd=out, env=dict(os.environ, TMPDIR=str(out)), timeout=120)
    run(["yosys", "-p", f'read_liberty -ignore_miss_func "{LIB}"; write_verilog -noattr cells.v'],
        "lib.log")
    cells = (out / "cells.v").read_text()
    # Make the arbitrary power-on state deterministic, before synchronous reset.
    require(cells.count("module DFF_X1(") == 1, "DFF model")
    gate = re.sub(r"(module DFF_X1\(.*?  reg IQ;)", r'\1\n  initial IQ = $test$plusargs("ones");',
                  cells, flags=re.S)
    require(gate != cells, "DFF initialization")
    (out / "gates.v").write_text(gate)
    ports = []
    for direction, name in re.findall(r"^  (input|output) (\w+);", design, re.M):
        bit = re.fullmatch(r"(\w+)_(\d+)_", name)
        signal = f"{bit[1]}[{bit[2]}]" if bit else name
        if direction == "input" or name.startswith(("retire", "imem_addr", "trap_", "dmem_valid", "fence_req")):
            ports.append(f".{name}({signal})")
    # Sample a settled value once per edge, preserving the insertion order of nets.
    chunks = [", ".join("dut." + n + " " for n in nets[i:i+512]) for i in range(0, len(nets), 512)]
    statements = [f'$write("%b", {{{chunk}}});' for chunk in chunks] + ['$display("");']
    tb = TB.replace("PORTS", ",\n".join(ports)).replace("DATA", "\n".join(statements))
    tb = tb.replace("WIDTH", str(width)).replace("FIRST", str(FIRST)).replace("STOP", str(FIRST + COUNT))
    (out / "tb.sv").write_text(tb.replace("LAST_WORD", str(len(program(False)) - 1)))
    run(["iverilog", "-g2012", "-s", "tb", "-o", "sim", "tb.sv", "gates.v", netlist], "compile.log")


def measure(out, path, name, caps, voltage, ones):
    words = program(name == "chain")
    require((path / f"{name}.bin").read_bytes() == b"".join(w.to_bytes(4, "little") for w in words),
            "wrong IPC image")
    (out / "image.hex").write_text("".join(f"{w:08x}\n" for w in words))
    rises = np.zeros(len(caps), dtype=np.uint32)
    falls = np.zeros_like(rises)
    previous = None
    snapshots = []
    rows = []
    cmd = ["vvp", "-N", "sim"] + (["+ones"] if ones else [])
    with (out / f"{name}.trace").open("wb") as log, subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=out) as proc:
        try:
            for line in proc.stdout:
                if line.startswith(b"S "):
                    _, cycle, bits = line.rstrip().split()
                    sample = np.frombuffer(bits, dtype=np.uint8)
                    require(len(sample) == len(caps) and sample.min() >= 48 and sample.max() <= 49,
                            f"unknown or missing net in cycle {cycle}")
                    snapshots.append(int(cycle))
                    if previous is not None:
                        rises += sample > previous
                        falls += sample < previous
                    previous = sample
                else:
                    log.write(line)
                    if line.startswith((b"R ", b"T ")):
                        rows.append(line.split())
            require(proc.wait() == 0, f"gate simulation failed, see {log.name}")
        finally:
            if proc.poll() is None:
                proc.kill()
    # Compare every architectural event, then every measured slot and relative cycle.
    trace = path / f"{name}-0-ooo.trace"
    ref = [r.split() for r in trace.read_bytes().splitlines()]
    require(len(rows) == len(ref) and rows[-1][0] == ref[-1][1] == b"T", "event count or trap")
    require([int(x, 16) for x in rows[-1][2:]] ==
            [int(ref[-1][i], 16) for i in (2, 3, 8)] + [0], "trap payload")
    start, stop = (int(rows[i][1]) for i in (FIRST, FIRST + COUNT))
    require(snapshots == list(range(start, stop + 1)), "incomplete measurement edges")
    offset = int(ref[FIRST][0], 16) - start
    for i, (actual, want) in enumerate(zip(rows[:-1], ref[:-1])):
        require(actual[0] == b"R" and [int(v, 16) for v in actual[3:]] ==
                [int(v, 16) for v in want[2:6]], f"event {i}")
        if FIRST <= i <= FIRST + COUNT:
            require(int(actual[1]) + offset == int(want[0], 16) and
                    int(actual[2]) == int(want[1] == b"R1"), f"slot timing at {i}")
    require(rows[FIRST][2] == rows[FIRST + COUNT][2] == b"0", "split cycle at window edge")
    # CLK is sampled low. Count its direct flop input load once per complete period.
    clock = list(caps).index("clk")
    require(rises[clock] == falls[clock] == 0, "clock phase")
    ff_rises = float(np.dot(np.array(list(caps.values())), rises))
    clock_rises = caps["clk"] * (stop - start)
    result = dict(start=start, stop=stop, cycles=stop-start, retired=COUNT, checked=len(rows)-1,
                  cached_offset=offset, data_rises=int(rises.sum()), data_falls=int(falls.sum()),
                  toggling_data_nets=int(np.count_nonzero(rises + falls)),
                  data_pin_pJ_per_inst=ff_rises * voltage**2 / (1000 * COUNT),
                  ideal_clk_pin_pJ_per_inst=clock_rises * voltage**2 / (1000 * COUNT))
    rises[clock] = falls[clock] = stop - start
    with (out / f"{name}.counts").open("w") as counts:
        for (net, cap), up, down in zip(caps.items(), rises, falls):
            print(net, cap, up, down, file=counts)
    print(f"[PASS] {name} {result}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("ppa", "ipc", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--ones", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    out = Path(tempfile.mkdtemp(prefix="activity-", dir=args.out)).resolve()
    print(f"Evidence {out}", flush=True)
    ppa, ipc = args.ppa.resolve(), args.ipc.resolve()
    netlist = ppa / "ooo_core.netlist.v"
    timing = json.loads((ppa / "summary.json").read_text())
    baseline = json.loads((ipc / "summary.json").read_text())
    require(timing["top"] == "ooo_core" and timing["width_override"] == baseline["width"] and
            timing["external_time"] and
            timing["platform"] and timing["predict_override"] == 1, "wrong mapping")
    require(sha(netlist) == timing["netlist_sha256"] and sha(LIB) == timing["sha256"][str(LIB)],
            "mapping fingerprint")
    mapped = {Path(p).name: digest for p, digest in timing["sha256"].items() if p.endswith(".sv")}
    cached = {Path(p).name: digest for p, digest in baseline["sha256"].items() if p.endswith(".sv")}
    require("ooo_core.sv" in mapped and mapped.items() <= cached.items(), "RTL revisions differ")
    inputs = [LIB, netlist, ppa / "summary.json", ipc / "summary.json", Path(__file__).resolve(),
              Path("system/ipc.py"), Path("ppa.py"), *(Path(shutil.which(tool)) for tool in ("yosys", "iverilog", "vvp"))]
    for name in ("independent", "chain"):
        for filename in (f"{name}.bin", f"{name}-0-ooo.trace"):
            f = ipc / filename
            require(sha(f) == baseline["sha256"][str(f)], f"cached input {f}")
            inputs.append(f)
    hashes = {str(p): sha(p) for p in inputs}
    design = netlist.read_text()
    volts, caps, sinks, clocks = loads(LIB.read_text(), design, timing["cells"])
    compile_model(netlist, design, list(caps), baseline["width"], out)
    results = {name: measure(out, ipc, name, caps, volts, args.ones) for name in ("independent", "chain")}
    require(all(sha(p) == hashes[str(p)] for p in inputs), "activity inputs changed")
    hashes.update({str(f): sha(f) for f in out.iterdir()})
    report = dict(numpy=np.__version__, width=baseline["width"], initial_iq=int(args.ones), voltage=volts,
                  loaded_nets=len(caps), input_pins=sinks, clock_pins=clocks,
                  input_cap_fF=sum(caps.values()), clk_cap_fF=caps["clk"],
                  results=results, sha256=hashes)
    (out / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
