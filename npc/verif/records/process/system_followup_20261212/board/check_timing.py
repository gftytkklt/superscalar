"""Check reset, first pixel and two consecutive 640x480 frames with Icarus."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SOC = HERE.parents[5]/"npc/ysyxSoC"
VGA = Path("perip/vga/vga_top_apb.v")


def run(work, name, rtl, expected, fail):
    source = work/(name+".v")
    exe = work/(name+".vvp")
    source.write_text(rtl)
    subprocess.run(["iverilog", "-g2012", "-s", "vga_timing", "-o", exe,
                    source, HERE/"vga_timing.sv"], check=True)
    completed = subprocess.run(["vvp", exe], cwd=work, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    (work/(name+".txt")).write_text(completed.stdout)
    print(name, completed.returncode, completed.stdout, flush=True)
    if bool(completed.returncode) != fail or expected not in completed.stdout:
        raise ValueError(name)


if __name__ == "__main__":
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    original = subprocess.check_output(["git","-C", SOC, "show", "796b2c54:"+str(VGA)], text=True)
    run(out, "before", original, "reset must blank valid=1", True)
    # A superficially plausible correction still skips pixel zero on the release edge.
    mask = original.replace("vga_visible = (h_cnt", "vga_visible = !reset && (h_cnt")
    run(out, "mask-only", mask, "phase x=0 y=0 valid=1 rgb=000002 expected=000001", True)
    run(out, "current", (SOC/VGA).read_text(), "timing PASS", False)
