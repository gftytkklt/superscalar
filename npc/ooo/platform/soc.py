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
Path(sys.argv[2]).write_text(source)
