"""Validate the local P8 FW_JUMP pair and the single-hart boot layout."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile


# Pinned from npc/verif/build/linux-boot/nemu-p8/manifest.json.
FW_SHA = "b519f20634cb103e3712f827eb1933d6b618de874faf493c3fdb1b97ccc71f68"
ELF_SHA = "a1b28fe4b0903e54031f836ac21bcbec52c9b4f8c3edda79700120bbd2942b36"
FW, PROBE, DTB, END = 0x80000000, 0x80200000, 0x82200000, 0x88000000
FLASH, FLASH_END = 0x30000000, 0x31000000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def loads(elf, fw):
    # ELF64 little-endian RISC-V executable. Check p_memsz independently of
    # file size, then reconstruct the flat file (including zero-filled gaps).
    require(len(elf) >= 64 and elf[:7] == b"\x7fELF\x02\x01\x01", "ELF header")
    kind, arch, version, entry, phoff = struct.unpack_from("<HHIQQ", elf, 16)
    require((kind, arch, version, entry) == (2, 243, 1, FW), "ELF architecture or entry")
    size, count = struct.unpack_from("<HH", elf, 54)
    require(size == 56 and phoff + size * count <= len(elf), "ELF program headers")
    result = []
    expected = bytearray()
    last = FW
    for i in range(count):
        typ, flags, off, va, pa, fs, ms, _ = struct.unpack_from("<II6Q", elf, phoff + i * size)
        if typ != 1:
            continue
        require(va == pa and last <= pa < pa + ms <= PROBE, "ELF LOAD/BSS range")
        require(0 < fs <= ms and off + fs <= len(elf), "ELF LOAD file range")
        expected.extend(bytes(pa - FW - len(expected)))
        expected.extend(elf[off:off+fs])
        last = pa + ms
        result.append(dict(base=pa, filesz=fs, memsz=ms, bss=ms-fs, end=last, flags=flags))
    require(result and result[0]["base"] == FW and result[0]["flags"] & 1, "ELF entry LOAD")
    require(fw == expected, "firmware bin differs from ELF LOADs")
    return result


CPU = "/cpus/cpu@0"
UART = "/serial@10000000"
TIMER = "/mtimer@200bff8"
MEMORY = "/memory@80000000"
TREE = {
    "/": {"model": "OOO RV64IMA", "compatible": "ysyx,ooo",
          "#address-cells": 2, "#size-cells": 2},
    "/aliases": {"serial0": UART},
    "/chosen": {"stdout-path": "serial0:115200n8", "bootargs": "console=ttyS0,115200 earlycon"},
    UART: {"compatible": "ns16550a", "reg": (0, 0x10000000, 0, 8),
           "clock-frequency": 1843200, "current-speed": 115200, "reg-shift": 0, "reg-io-width": 1},
    TIMER: {"compatible": "riscv,aclint-mtimer", "interrupts-extended": (1, 7),
            "reg": (0, 0x0200bff8, 0, 8, 0, 0x02004000, 0, 8)},
    "/cpus": {"#address-cells": 1, "#size-cells": 0, "timebase-frequency": 1000000},
    CPU: {"device_type": "cpu", "compatible": "riscv", "reg": 0, "status": "okay",
          "riscv,isa": "rv64ima", "mmu-type": "riscv,sv39"},
    CPU + "/interrupt-controller": {"compatible": "riscv,cpu-intc", "interrupt-controller": (),
                                    "#interrupt-cells": 1, "#address-cells": 0, "phandle": 1},
    MEMORY: {"device_type": "memory", "reg": (0, FW, 0, END - FW)},
}


def encode(value):
    if isinstance(value, str):
        return value.encode("ascii") + b"\0"
    cells = (value,) if isinstance(value, int) else value
    return struct.pack(f">{len(cells)}I", *cells)


def check_dtb(path, data):
    require(len(data) >= 56, "DTB header")
    magic, total, nodes, strings, reserve, ver, compat, hart, ns, nn = struct.unpack_from(">10I", data)
    require(magic == 0xd00dfeed and total == len(data) and (ver, compat, hart) == (17, 16, 0),
            "DTB header")
    require(40 <= reserve <= nodes - 16 and not any(data[reserve:nodes]) and
            nodes + nn <= strings and strings + ns + 32768 <= total, "DTB layout or padding")

    def get(options, args):
        cmd = ["fdtget", *options, str(path.resolve()), *args]
        try:
            return subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE).splitlines()
        except (OSError, subprocess.CalledProcessError) as error:
            raise ValueError(f"DTB fdtget failed: {error}") from error

    # Query every byte, including the boolean interrupt-controller property.
    # Reject extra devices, harts and interrupt sources in this fixed profile.
    keys = [(node, prop) for node, props in TREE.items() for prop in props]
    require(len(get(["-l"], TREE)) == len(TREE) - 1, "DTB node count")
    require(len(get(["-p"], TREE)) == len(keys), "DTB property count")
    rows = get(["-t", "bx"], [x for key in keys for x in key])
    require(len(rows) == len(keys), "DTB property lookup")
    for (node, prop), line in zip(keys, rows):
        actual = bytes(int(v, 16) for v in line.split())
        require(actual == encode(TREE[node][prop]), f"DTB {node} {prop}")


def validate(fw: Path, elf: Path, dtb: Path, probe: Path, boot: Path):
    data, info = {}, {}
    for name, path, base, limit in (
            ("fw", fw, FW, PROBE), ("elf", elf, None, 941504),
            ("dtb", dtb, DTB, END), ("probe", probe, PROBE, DTB), ("boot", boot, FLASH, FLASH_END)):
        try:
            length = path.stat().st_size
            require(0 < length <= limit - (base or 0), f"{name} size")
            content = data[name] = path.read_bytes()
        except OSError as error:
            raise ValueError(f"{name} read: {error}") from error
        require(length == len(content), f"{name} changed size")
        info[name] = dict(size=length, sha256=hashlib.sha256(content).hexdigest())
        if base is not None:
            info[name].update(base=base, end=base+length)
    require(info["fw"]["sha256"] == FW_SHA, "firmware SHA-256")
    info["elf"]["loads"] = loads(data["elf"], data["fw"])
    require(info["elf"]["sha256"] == ELF_SHA, "ELF SHA-256")
    for name in ("boot", "probe"):
        raw = data[name]
        require(len(raw) % 4 == 0 and raw[0] & 3 == 3 and raw[0] & 31 != 31,
                f"{name} expected flat RV64IMA code")
    check_dtb(dtb, data["dtb"])
    return info


def negatives(fw, elf, dtb, probe, boot, out: Path):
    args = dict(fw=fw, elf=elf, dtb=dtb, probe=probe, boot=boot)
    validate(**args)
    folder = out / "image-negatives"
    folder.mkdir()
    passed = {}

    def reject(label, name, payload, reason):
        # Keep the reason for each rejection, not copies of the P8 binaries.
        with tempfile.NamedTemporaryFile(dir=folder) as f:
            if isinstance(payload, int):
                f.truncate(payload)  # sparse oversized image
            else:
                f.write(payload)
            f.flush()
            try:
                validate(**{**args, name: Path(f.name)})
            except ValueError as error:
                require(str(error) == reason, f"{label} unexpected failure: {error}")
                passed[label] = reason
            else:
                raise ValueError(f"{label} accepted")

    reject("firmware-mismatch", "fw", fw.read_bytes()[:-1], "firmware SHA-256")
    raw = elf.read_bytes()
    reject("elf-mismatch", "elf", raw[:-1], "ELF SHA-256")
    phoff = struct.unpack_from("<Q", raw, 32)[0]
    bad = bytearray(raw)
    # The second PT_LOAD in the pinned P8 ELF is program header 2.
    struct.pack_into("<Q", bad, phoff + 2 * 56 + 40, PROBE - FW)
    reject("bss-overlap", "elf", bad, "ELF LOAD/BSS range")
    bad = bytearray(raw)
    bad[0x1000] ^= 1
    reject("load-mismatch", "elf", bad, "firmware bin differs from ELF LOADs")
    blob = dtb.read_bytes()
    reject("truncated-dtb", "dtb", blob[:-1], "DTB header")
    for label, node, prop in (("uart", UART, "reg"), ("timer", TIMER, "reg"),
                              ("timebase", "/cpus", "timebase-frequency"), ("ram", MEMORY, "reg")):
        field = encode(TREE[node][prop])
        require(blob.count(field) == 1, f"{label} mutation location")
        changed = field[:-1] + bytes([field[-1] ^ 1])
        reject(f"wrong-{label}", "dtb", blob.replace(field, changed), f"DTB {node} {prop}")
    reject("probe-overlap", "probe", DTB - PROBE + 4, "probe size")
    reject("flash-overflow", "boot", FLASH_END - FLASH + 4, "boot size")
    reject("empty-probe", "probe", b"", "probe size")
    reject("bad-reset-vector", "boot", b"\0" * 4, "boot expected flat RV64IMA code")
    (folder / "results.json").write_text(json.dumps(passed, indent=2) + "\n")
    return list(passed)
