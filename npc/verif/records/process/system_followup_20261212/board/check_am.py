"""Run the headless R45 hello or verify this round's saved headless outputs offline."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"system_regression_20261212/am"))
import check_npc as am

EXPECTED = {"new-h":"PASS","quick-h":"PASS","quick-a":"UNSUPPORTED_RETURN",
            "scan-fast-d":"OBSERVED","yield-fast-i":"OBSERVED"}


def report(folder,case):
    log = folder/(case+".log")
    rc = int((folder/(case+".state")).read_text().strip().removeprefix("rc="))
    text = log.read_text(errors="replace")
    status = am.verdict(case, rc, text)
    if status != EXPECTED[case]:
        raise ValueError((case,status,rc))
    cycles = int(am.measurement(text)[0]) if status in ("PASS","UNSUPPORTED_RETURN") else None
    return dict(case=case, status=status, rc=rc, log=am.sha(log), cycles=cycles)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--r45",type=Path,help="Run R45 first. Otherwise recheck captured cases.")
    args=parser.parse_args()
    work=args.work.resolve()
    out=work/"am"
    if args.r45:
        out.mkdir(parents=True,exist_ok=True)
        image=work/"images/headless/h.bin"
        sim=args.r45.resolve()
        with (out/"new-h.log").open("xb") as log:
            run=subprocess.run(["timeout","-k","5","2700",sim,image,am.REF],
                               env=dict(os.environ,SIM_END=str(am.CASES["new-h"][3]),WAVE_ON="0"),
                               cwd=out,stdout=log,stderr=subprocess.STDOUT)
        (out/"new-h.state").write_text(f"rc={run.returncode}\n")
        row=report(out,"new-h")
        print(json.dumps(dict(row,npc=am.sha(sim),image=am.sha(image),ref=am.sha(am.REF))))
    else:
        for case in EXPECTED:
            print(json.dumps(report(out,case)))
