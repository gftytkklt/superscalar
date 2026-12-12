"""Exercise the pre-fix and current SDRAM shadow with the same pin-level trace."""
import re
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PROBE = Path("npc/verif/perf/sdramprobe.sv")


def run(source, unit):
    # Icarus does not support bind. Only remove the external bind; instantiate
    # the same module directly with all handshake pins in probe_tb.sv.
    unit.write_text(source.split("\nbind sdram_top_axi ", 1)[0])
    vvp = unit.with_suffix(".vvp")
    check_output(["iverilog", "-g2012", "-s", "probe_tb", "-o", vvp, unit, HERE / "probe_tb.sv"])
    return check_output(["vvp", vvp], text=True)


def main():
    old = check_output(["git", "show", f"65edf6c:{PROBE}"], text=True, cwd=ROOT)
    new = (ROOT / PROBE).read_text()
    with TemporaryDirectory() as tmp:
        a = run(old, Path(tmp) / "old.sv")
        b = run(new, Path(tmp) / "new.sv")
    print("=== 65edf6c ===\n" + a + "=== current ===\n" + b)
    if "POST errors=0" not in a or a.count("SDRAMPROBE R-BURST MISMATCH") != 5:
        raise ValueError("did not reproduce shadow blind spot or stale R beat")
    if "PRE errors=0" not in b or "POST errors=4" not in b or b.count("SDRAMPROBE ") != 4:
        raise ValueError("wrong number of diagnostics")
    if re.findall(r"RD-MISMATCH: addr=0x(\w+) byte(\d) .*? \(arlen=(\d+) beat=(\d+)\)", b) != [
        ("a0000000", "0", "1", "0"), ("a0000004", "0", "1", "1"),
        ("a03ffffc", "0", "0", "0"), ("a0004000", "0", "0", "0")]:
        raise ValueError("wrong byte, address or beat")
    hits = [(channel, int(addr, 16)) for channel, addr in re.findall(r"BASE ([WR]): addr=0x(\w+)", b)]
    if "BASE_TOTAL=13" not in b or hits != [
        ("W", 0), ("W", 4), ("R", 0), ("R", 4), ("W", 0), ("R", 0),
        ("W", 0x3ffc), ("R", 0x3ffc), ("R", 0), ("R", 0), ("R", 4), ("W", 0x20), ("R", 0x24)]:
        raise ValueError("BASE apertures or count")
    print("PASS correct reads, byte masks, stalls, boundaries, four injected faults, BASE selection")


if __name__ == "__main__":
    main()
