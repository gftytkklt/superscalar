"""Generate a private firmware model from P2's cache/CLINT harness."""
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
# Both cache tag checks must agree on the extended RAM. Keep the existing
# 32-bit converter for the low 4 MiB, native AXI for the rest of RAM.
for count, before, after in (
    (1, "ooo_cache_core cpu_core_e(", "ooo_cache_core #(.PLATFORM(1)) cpu_core_e("),
    # P2 masks the old core's invalid fetch at zero. During a translated
    # fence the PC pins are don't-care and must not hide an idle I-cache.
    (1, ".I_pc_ready(cpu_pc_ready && cpu_pc != 0)", ".I_pc_ready(cpu_pc_ready)"),
    (1, ".I_cpu_pc_valid(cpu_pc_valid && cpu_pc != 0)", ".I_cpu_pc_valid(cpu_pc_valid)"),
    (2, "I_cpu_addr[31:22] == 10'h200", "I_cpu_addr[31:27] == 5'h10"),
    (1, "mtimecmp <= 0;", "mtimecmp <= 64'hffff_ffff_ffff_ffff;"),
):
    if source.count(before) != count:
        raise SystemExit(f"unexpected platform source: {before}")
    source = source.replace(before, after)
# Only the Linux build uses a prescaled CLINT. Route its registered
# value back to the CPU so the time CSR and MMIO cannot drift apart.
if sys.argv[3:] == ["--linux"]:
    for before, after in (
        ("module ysyx_22040750_clint(", "module ysyx_22040750_clint(\n    output [63:0] O_time,"),
        ("    assign O_mtip = (mtime >= mtimecmp);", """    assign O_mtip = (mtime >= mtimecmp);
    assign O_time = mtime;
    reg [8:0] prescale;
    always @(posedge I_clk)
        if (I_rst || prescale == 499) prescale <= 0;
        else prescale <= prescale + 1'b1;"""),
        ("        else\n            mtime <= mtime + 1;",
         "        else if (prescale == 499)\n            mtime <= mtime + 1;"),
        ("    wire cpu_mtip;", "    wire cpu_mtip;\n    wire [63:0] platform_time;"),
        (".O_mtip(cpu_mtip),", ".O_mtip(cpu_mtip), .O_time(platform_time),"),
        (".I_mtip(cpu_mtip && test_clint),",
         ".I_mtip(cpu_mtip && test_clint), .platform_time(platform_time),"),
    ):
        if source.count(before) != 1:
            raise SystemExit(f"unexpected Linux source: {before}")
        source = source.replace(before, after)
elif sys.argv[3:]:
    raise SystemExit("expected source destination [--linux]")
Path(sys.argv[2]).write_text(source)
