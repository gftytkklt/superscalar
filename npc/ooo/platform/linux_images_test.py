"""Exercise Linux image rejections on private copies of the checked inputs."""
import argparse
import json
from pathlib import Path
import struct
import tempfile

from images import DTB, PROBE, require
from linux_images import kernel_layout, prepare


def negatives(board, firmware, p8):
    info = prepare(board, firmware, p8)
    rejected = {}

    def check(label, reason, action, *args):
        try:
            action(*args)
        except ValueError as error:
            require(str(error) == reason, f"{label} unexpected failure: {error}")
            rejected[label] = reason
        else:
            raise ValueError(f"{label} accepted")

    with tempfile.TemporaryDirectory(prefix="ooo-p3-linux-images-") as work:
        tmp = Path(work)
        paths = {}
        for key in ("manifest", "kernel", "kernel_config", "opensbi_config", "initramfs",
                    "boot", "dtb"):
            src = Path(info[key]["path"])
            dest = tmp / (src.name if key in ("boot", "dtb") else src.relative_to(p8.resolve()))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(src.read_bytes())
            paths[key] = dest
        prepare(tmp, firmware, tmp)
        for key, path in paths.items():
            original = path.read_bytes()
            if key == "dtb":
                changed = original.replace(b"ttyS0", b"ttyS1")
                reason = "DTB /chosen bootargs"
            else:
                changed = original[:-1] + bytes([original[-1] ^ 1])
                reason = {"boot": "reset vector", "manifest": "P8 manifest"}.get(key, key) + " SHA-256"
            path.write_bytes(changed)
            check(key, reason, prepare, tmp, firmware, tmp)
            path.write_bytes(original)

        # Isolate semantic checks from the earlier fingerprint gate.
        kernel, archive = paths["kernel"].read_bytes(), paths["initramfs"].read_bytes()
        for label, offset, value, reason in (
                ("magic", 48, 0, "Linux magic"),
                ("endian", 24, 1, "Linux flags/version"),
                ("load-offset", 8, 0, "Linux load range"),
                ("short-span", 16, len(kernel) - 1, "Linux load range"),
                ("dtb-overlap", 16, DTB - PROBE + 1, "Linux load range")):
            bad = bytearray(kernel)
            struct.pack_into("<Q", bad, offset, value)
            check(label, reason, kernel_layout, bad, archive)
        check("missing-archive", "embedded initramfs", kernel_layout, kernel, archive[::-1])
        check("duplicate-archive", "embedded initramfs", kernel_layout, kernel + archive, archive)
    return rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("board", "firmware", "p8"):
        parser.add_argument("--" + arg, type=Path, required=True)
    print(json.dumps(negatives(**vars(parser.parse_args())), indent=2))
