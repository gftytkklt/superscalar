"""Route a neighbouring I-cache word in the private OOO harness only."""
from pathlib import Path
import sys


def widen(source):
    # Both RD_HIT and RD_ALLOCATE already select the complete cache line.
    # The bridge masks lane 1 on the final word, so the wrapped index is
    # never consumed. No second SRAM port or additional AXI request.
    for count, before, after in (
        (1, "ooo_cache_core cpu_core_e(", "ooo_cache_core cpu_core_e(\n        .I_inst1(cpu_inst1),"),
        (1, "wire [31:0] cpu_inst;", "wire [31:0] cpu_inst, cpu_inst1;"),
        (1, ".O_cpu_inst(cpu_inst),", ".O_cpu_inst(cpu_inst), .O_cpu_inst1(cpu_inst1),"),
        (2, "output [31:0] O_cpu_inst,", "output [31:0] O_cpu_inst, O_cpu_inst1,"),
        (1, ".O_cpu_inst(O_cpu_inst),", ".O_cpu_inst(O_cpu_inst), .O_cpu_inst1(O_cpu_inst1),"),
        (1, "assign O_cpu_inst = mmio_process ? mmio_inst : cache_inst;",
         """assign O_cpu_inst = mmio_process ? mmio_inst : cache_inst;
    assign O_cpu_inst1 = mem_rdata[{mem_offset[OFFT_LEN-1:2] + 1'b1, 5'b0} +: 32];"""),
    ):
        if source.count(before) != count:
            raise SystemExit(f"unexpected OOO cache source: {before}")
        source = source.replace(before, after)
    return source


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: wide_soc.py source destination")
    Path(sys.argv[2]).write_text(widen(Path(sys.argv[1]).read_text()))
