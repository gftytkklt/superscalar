"""Run the pinned P8 Linux Image on the OOO platform, using only UART for interaction."""
import argparse
import json
from pathlib import Path
import selectors
import subprocess
import tempfile
import time

from images import require
from linux_console import Console
from linux_images import prepare, fingerprint


def capture(cmd, out, timeout):
    console = Console()
    deadline = time.monotonic() + timeout
    with (out / "progress.log").open("wb") as log, (out / "tx.uart").open("wb", 0) as tx, \
            (out / "sent.uart").open("wb", 0) as sent, selectors.DefaultSelector() as selector:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=log, bufsize=0)
        try:
            selector.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise TimeoutError("Linux host timeout")
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                tx.write(chunk)
                command = console.feed(chunk)
                if command:
                    sent.write(command)
                    require(proc.stdin.write(command) == len(command), "short UART input")
                if console.done:
                    proc.stdin.close()
            status = proc.wait(timeout=5)
            require(status == 0, f"model exited {status}")
            return console.result()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()
            proc.stdin.close()


def verify(out, exchange):
    events = []
    for line in (out / "progress.log").read_text().splitlines():
        kind, *fields = line.split()
        if kind in ("firmware", "kernel", "sv39", "userspace", "first_rx", "host_stop"):
            events.append(dict(event=kind, **{k: int(v, 0) for k, v in
                                                 (x.split("=") for x in fields)}))
    require([e["event"] for e in events] ==
            ["firmware", "kernel", "sv39", "userspace", "first_rx", "host_stop"], "boot order")
    sent = (out / "sent.uart").read_bytes()
    rx = (out / "rx.uart").read_bytes()
    expected = b"".join(line.encode("ascii") + b"\n" for line in exchange["commands"])
    require(rx and rx == sent == expected, "UART receive mismatch")
    first, end = events[-2:]
    require(end["rx"] == len(rx) and end["tx"] == (out / "tx.uart").stat().st_size, "UART counts")
    for key in ("cycle", "mtime", "updates", "mt", "st", "sret", "user"):
        require(end[key] > first[key], f"no {key} progress during shell")
    return events


def main():
    parser = argparse.ArgumentParser()
    for key in ("board", "firmware", "p8"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--cycles", type=int, default=4000000000)
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    require(0 < args.cycles < 1 << 64 and args.timeout > 0, "invalid watchdog")
    out = Path(tempfile.mkdtemp(prefix="linux-", dir=args.board)).resolve()
    print(out, flush=True)
    def save(name, data):
        (out / name).write_text(json.dumps(data, indent=2) + "\n")
    try:
        inputs = prepare(args.board, args.firmware, args.p8)
        model = (args.board / "linux-obj/Vp2_top").resolve()
        cmd = [str(model), *(inputs[k]["path"] for k in ("boot", "fw", "dtb", "kernel")),
               str(args.cycles), str(out / "rx.uart")]
        model_id = fingerprint(model.read_bytes())
        save("inputs.json", dict(inputs=inputs, model=model_id,
                                 command=cmd, timeout=args.timeout))
        exchange = capture(cmd, out, args.timeout)
        events = verify(out, exchange)
        require(prepare(args.board, args.firmware, args.p8) == inputs, "boot inputs changed")
        require(fingerprint(model.read_bytes()) == model_id, "model changed")
        save("result.json", dict(status="PASS", console=exchange, events=events))
        print("[PASS] Linux UART", exchange, events[-1])
    except Exception as error:
        save("result.json", dict(status="FAIL", reason=str(error)))
        raise


if __name__ == "__main__":
    main()
