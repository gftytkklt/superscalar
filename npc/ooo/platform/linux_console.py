"""Drive the P8 BusyBox shell over the new core's byte stream UART."""
import hashlib
import re


# The P8 archive embeds npc/verif/linux/initramfs/init with LF line endings.
INIT_SHA = "6580318c13f4750b98e191e69e2aa352412ca9b2cd2966306bce3cd5e26066c1"
ROOT = sorted(b"bin dev proc sys tmp init".split())
COMMANDS = (b"cat /proc/uptime && echo OOO_T0",
            b"ls / && echo OOO_LS",
            b"cat /init && echo OOO_INIT",
            b"cat /proc/uptime && echo OOO_T1")
BOOT = (b"OpenSBI v1.4", b"Linux version 6.1.188 ", b"Machine model: OOO RV64IMA",
        b"Kernel command line: console=ttyS0,115200 earlycon",
        b"riscv-timer:", b"ttyS0 at MMIO 0x10000000", b"printk: console [ttyS0] enabled",
        b"Run /init as init process", b"BusyBox v1.36.1 ")


class Console:
    def __init__(self):
        self._buffer = bytearray()
        self._step = -1  # boot, then one prompt-delimited reply per command
        self._uptime = []

    @property
    def done(self) -> bool:
        return self._step == len(COMMANDS)

    def feed(self, chunk: bytes) -> bytes:
        """Return the next UART input line, or no input until a new prompt."""
        if not chunk:
            return b""
        self._buffer.extend(chunk)
        if self.done or len(self._buffer) > 65536:
            raise ValueError("unexpected UART output")
        for error in (b"Kernel panic", b"Oops:", b"BUG:", b"WARNING: CPU:"):
            if error in self._buffer:
                raise ValueError(f"Linux reported {error!r}")

        # /init itself contains PS1="/ # ". Only a new line can be a prompt.
        prompt = re.search(rb"(?m)^/ # ", self._buffer)
        if prompt is None:
            return b""
        if prompt.end() != len(self._buffer):
            raise ValueError("unsolicited output after prompt")
        data = bytes(self._buffer[:prompt.start()]).replace(b"\r\n", b"\n")
        if self._step == -1:
            start = 0
            for milestone in BOOT:
                pos = data.find(milestone, start)
                if pos == -1:
                    raise ValueError(f"missing boot milestone {milestone!r}")
                start = pos + len(milestone)
        else:
            self._check_reply(data)
        self._buffer.clear()
        self._step += 1
        return b"" if self.done else COMMANDS[self._step] + b"\n"

    def _check_reply(self, data):
        command = COMMANDS[self._step]
        echo, _, body = data.partition(b"\n")
        marker = command.split()[-1] + b"\n"
        if echo != command:
            raise ValueError(f"wrong echo for {command!r}")
        if not body.endswith(b"\n" + marker):
            raise ValueError(f"missing success line {marker!r}")
        output = body[:-len(marker)]
        if self._step == 1:
            if sorted(output.split()) != ROOT:
                raise ValueError("unexpected root listing")
        elif self._step == 2:
            if hashlib.sha256(output).hexdigest() != INIT_SHA:
                raise ValueError("incorrect /init contents")
        else:
            match = re.fullmatch(rb"([0-9]+)\.([0-9]{2}) [0-9]+\.[0-9]{2}\n", output)
            if not match:
                raise ValueError("malformed /proc/uptime")
            now = int(match[1]) * 100 + int(match[2])
            if self._uptime and now <= self._uptime[0]:
                raise ValueError("Linux uptime did not advance")
            self._uptime.append(now)

    def result(self) -> dict:
        if not self.done or self._buffer:
            raise ValueError("incomplete Linux console exchange")
        return dict(commands=[c.decode() for c in COMMANDS], prompts=1 + len(COMMANDS),
                    root_entries=[name.decode() for name in ROOT], init_sha256=INIT_SHA,
                    uptime_cs=self._uptime.copy())
