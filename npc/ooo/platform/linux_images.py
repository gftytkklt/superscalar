"""Check the preserved P8 software and the new board's Linux boot layout."""
import hashlib
import json
from pathlib import Path
import struct

from images import DTB, FW, PROBE, TREE, require, validate


P8_MANIFEST = "1535a3b4fcb7708de45c6659a123b46e45ce60f2d6ac9598f63aedd48b6dd3bf"
RESET_SHA = "0d5f4ca65c20754a44a0165c5b8f86569619178eb06c54f5b3bf61bd3c49955b"


def fingerprint(data):
    return dict(size=len(data), sha256=hashlib.sha256(data).hexdigest())


def kernel_layout(image, archive):
    # arch/riscv/include/asm/image.h. The effective size includes the BSS
    # beyond the flat file and must fit below the separately loaded DTB.
    require(len(image) >= 64 and image[48:60] == b"RISCV\0\0\0RSC\x05", "Linux magic")
    offset, size, flags, version = struct.unpack_from("<QQQI", image, 8)
    require(flags == 0 and version == 2, "Linux flags/version")
    require(FW + offset == PROBE and len(image) <= size <= DTB - PROBE, "Linux load range")
    require(archive and image.count(archive) == 1, "embedded initramfs")
    return PROBE + size, image.index(archive)


def prepare(board: Path, firmware: Path, p8: Path) -> dict:
    """Validate and describe the actual files. The P8 NEMU DTB is not loaded."""
    preserved = p8 / "linux-boot/nemu-p8"
    manifest = preserved / "manifest.json"
    raw = manifest.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == P8_MANIFEST, "P8 manifest SHA-256")
    # The preserved keys are absolute paths from the original workspace.
    expected = {Path(path).name: entry for path, entry in json.loads(raw).items()
                if "/nemu-p8/" in path}
    fw, elf = firmware / "fw_jump.bin", firmware / "fw_jump.elf"
    software = dict(kernel=p8 / "linux-kernel/nemu-p8/arch/riscv/boot/Image",
                    initramfs=p8 / "linux-initramfs/nemu-p8/initramfs.cpio.gz",
                    kernel_config=preserved / "kernel.config",
                    opensbi_config=preserved / "opensbi.config")
    dtb, boot = board / "ooo.dtb", board / "boot.bin"

    # FW_JUMP uses the same S-mode entry for the platform probe and Linux.
    info = validate(fw, elf, dtb, software["kernel"], boot)
    info["kernel"] = info.pop("probe")
    require(info["boot"]["sha256"] == RESET_SHA, "reset vector SHA-256")
    info["manifest"] = fingerprint(raw)
    data = {}
    for name, path in software.items():
        reference = expected[path.name]
        require(path.stat().st_size == reference["size"], f"{name} size")
        data[name] = path.read_bytes()
        require(fingerprint(data[name]) == reference, f"{name} SHA-256")
        info.setdefault(name, reference)
        require(info[name]["sha256"] == reference["sha256"], f"{name} changed")
    for name, path in dict(manifest=manifest, boot=boot, fw=fw, elf=elf, dtb=dtb, **software).items():
        info[name]["path"] = str(path.resolve())

    end, offset = kernel_layout(data["kernel"], data["initramfs"])
    info["kernel"]["memory_end"] = end
    info["initramfs"]["offset"] = offset
    config = data["kernel_config"].decode().splitlines()
    for line in ('CONFIG_CMDLINE=""', "CONFIG_SERIAL_OF_PLATFORM=y", "CONFIG_SERIAL_8250_CONSOLE=y",
                 "CONFIG_SERIAL_EARLYCON=y", "CONFIG_HZ=250", "# CONFIG_SMP is not set",
                 "# CONFIG_RISCV_ISA_C is not set", "# CONFIG_FPU is not set"):
        require(line in config, f"P8 kernel config: {line}")
    cmdline = TREE["/chosen"]["bootargs"]
    info["cmdline"] = dict(text=cmdline, **fingerprint(cmdline.encode("ascii")))
    return info
