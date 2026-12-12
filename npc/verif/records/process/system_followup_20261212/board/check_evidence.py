"""Check the VGA and board regression evidence, or restore the exact guest images."""
from contextlib import redirect_stdout
import argparse
import io
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

from replay import HERE, PREV, CASES, ensure, sha, result, settings
from check_am import EXPECTED, report

SNAPSHOT = HERE / "evidence.zip"
FILE = "npc/ysyxSoC/perip/vga/vga_top_apb.v"
PROBE = "npc/verif/perf/sdramprobe.sv"
RETEST = ("short-fill", "board-fill", "original-sdram", "boot-psram")
INPUTS = ("fill", "gpio", "shell", "boot-psram", "boot-sdram")


def validate(work):
    boards = []
    for name in CASES:
        with redirect_stdout(io.StringIO()):
            row = result(work/"runs"/name, name)
        print(name, row["status"], row["detail"])
        boards.append(row)
    board = {r["test"]:r for r in boards}
    for name in ("board-fill","short-fill"):
        ensure(board[name]["files"]["frame.raw"] == sha(PREV/"evidence/receiver-control/frame.raw"),
               "frame does not match reference")
    ensure(board["baseline-fill"]["files"]["frame.raw"] == sha(PREV/"evidence/board-fill/frame.raw"),
           "original failure changed")
    for version in ("models","baseline"):
        lines=(work/(version+".log")).read_text().splitlines()
        ensure(len(lines)==4 and lines[1].split()[0]==sha(PREV/"observe.cpp"),"observer changed")
        exe, observer=[line.split()[0] for line in lines[2:]]
        for row in boards:
            if (version=="baseline") == (row["test"]=="baseline-fill"):
                ensure(row["model"]==(exe if row["test"]=="board-h" else observer),
                       "different executable "+row["test"])
    refs = set(row["ref"] for row in boards)
    hashes = lambda name: {line.split(maxsplit=1)[1]:line.split()[0] for line in
                           (work/name/"sources.sha256").read_text().splitlines()}
    current, baseline = hashes("models"), hashes("baseline")
    ensure(set(current) == set(baseline) and [p for p in current if current[p]!=baseline[p]]==[FILE],
           "unexpected changes between models")
    ensure(current[FILE] == sha(work/"phase/current.v") and
           baseline[FILE] == sha(work/"phase/before.v"), "VGA source mismatch")
    updated = hashes("probe/models")
    ensure(set(updated) == set(current) and [p for p in current if current[p]!=updated[p]]==[PROBE],
           "updated board model differs beyond the probe")
    ensure(current[PROBE].startswith("6181e68e") and updated[PROBE].startswith("c4734058"),
           "monitor version changed")
    final_model=(work/"probe/models.log").read_text().splitlines()
    ensure(len(final_model)==4 and final_model[1].split()[0]==sha(PREV/"observe.cpp"),"observer changed")
    retest=[]
    for name in RETEST:
        with redirect_stdout(io.StringIO()):
            row=result(work/"probe/runs"/name,name)
        ensure(row["model"] == final_model[3].split()[0],"probe executable mismatch")
        refs.add(row["ref"])
        same = "frame.raw" if name.endswith("fill") else "term.txt"
        ensure(row["files"][same]==board[name]["files"][same],"probe altered visible output")
        print("final",name,row["status"],row["detail"])
        retest.append(row)
    for name, marker in (("current","timing PASS reset_lengths=1,3,10,29 frames=5"),
                         ("before","reset must blank valid=1"),
                         ("mask-only","phase x=0 y=0 valid=1 rgb=000002 expected=000001")):
        ensure(marker in (work/"phase"/(name+".txt")).read_text(), "timing "+name)
    for case in INPUTS:
        test = case if case.startswith("boot-") else "board-"+case
        ensure(sha(work/"images"/(case+".bin")) == settings(test)[2], "guest changed: "+case)
    original = {line.split()[1]:line.split()[0] for line in
                (PREV.parent/"am/logs/images.sha256").read_text().splitlines()}
    rows = []
    for file in ("am.jsonl","r45.jsonl"):
        for line in (work/file).read_text().splitlines():
            row=json.loads(line)
            refs.add(row["ref"])
            case=row["case"]
            expected = report(work/"am", case)
            ensure(all(row[k]==v for k,v in expected.items() if v is not None), "AM changed "+case)
            image={"scan-fast-d":"scan/d","yield-fast-i":"yield/i","quick-a":"headless/a"}.get(case,"headless/h")
            ensure(row["image"]==original[image+".bin"], "AM payload mismatch "+case)
            print(case,row["status"],row["rc"])
            rows.append(row)
    ensure(len(rows)==len(EXPECTED) and set(row["case"] for row in rows)==set(EXPECTED),"AM missing")
    ensure(refs=={json.loads((PREV/"evidence/results.json").read_text())[0]["ref"]},"different REF")
    return {"board":boards,"probe":retest,"am":rows}


def controls(work):
    with tempfile.TemporaryDirectory() as temp:
        for name, file, before, after in [
            ("board-k","term.txt",b"A (43) UP",b"A (43) DOWN"),
            ("board-gpio","events.log",b"in=8001",b"in=0001"),
            ("board-shell","term.txt",b"msh />version",b"msh />"),
            ("board-v","term.txt",b"FPS =",b"lost"),
            ("board-h","run.log",b"bye ysyx!",b"DIFF ABORT\nbye ysyx!"),
            ("original-sdram","term.txt",b"msh />am_hello",b"msh />lost"),
            ("board-fill","frame.raw",None,None),
        ]:
            dest=Path(temp)/"runs"/name
            shutil.copytree(work/"runs"/name, dest)
            path=dest/file
            data=path.read_bytes()
            if file=="frame.raw":
                # Corrupt exactly one RGB component and update its error count too.
                path.write_bytes(bytes([data[0]^1])+data[1:])
                events=dest/"events.log"
                events.write_text(events.read_text().replace("gradient_bad=0\n","gradient_bad=1\n"))
            else:
                ensure(before in data,"control sample absent "+name)
                path.write_bytes(data.replace(before,after))
            try:
                with redirect_stdout(io.StringIO()):
                    result(dest,name)
            except ValueError:
                continue
            raise ValueError("negative control escaped: "+name)
    print("Rejected 7 semantic negative controls.")


def save(work):
    rows=validate(work)
    with zipfile.ZipFile(SNAPSHOT, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for folder in ("runs","am","phase","probe/runs"):
            for f in sorted((work/folder).rglob("*")):
                if f.is_file() and f.suffix!=".vvp":
                    z.write(f, f.relative_to(work))
        for item in ("am.jsonl","r45.jsonl","models/sources.sha256","baseline/sources.sha256",
                     "models.log","baseline.log","probe/models.log","probe/models/sources.sha256"):
            z.write(work/item, item)
        for case in INPUTS:
            item="images/"+case+".bin"
            z.write(work/item, item)
        z.writestr("results.json",json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    opts=parser.add_mutually_exclusive_group()
    opts.add_argument("--save",type=Path)
    opts.add_argument("--images",type=Path,help="populate work/images with the stored RT and probe binaries")
    args=parser.parse_args()
    if args.save:
        save(args.save.resolve())
    elif args.images:
        out=args.images.resolve()/"images"
        out.mkdir(exist_ok=True,parents=True)
        with zipfile.ZipFile(SNAPSHOT) as z:
            for case in INPUTS:
                test=case if case.startswith("boot-") else "board-"+case
                dest=out/(case+".bin")
                with dest.open("xb") as f:
                    f.write(z.read("images/"+case+".bin"))
                ensure(sha(dest)==settings(test)[2],"input mismatch "+case)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            with zipfile.ZipFile(SNAPSHOT) as z:
                z.extractall(path)
            ensure(validate(path)==json.loads((path/"results.json").read_text()),"evidence changed")
            controls(path)
