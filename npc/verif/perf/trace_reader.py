"""Input contract shared by the NPC trace consumers."""
import re


def records(path):
    line_format = re.compile(r"([FRW]) ([0-9a-fA-F]{8})\n")
    with open(path, encoding="ascii") as src:
        for num, line in enumerate(src, 1):
            match = line_format.fullmatch(line)
            if not match:
                raise SystemExit(f"{path}:{num} 非法或截断的 F/R/W 记录")
            yield match[1], int(match[2], 16)
