"""Read-only audit of workspace navigation. Run from the workbench root."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
import yaml


REPORT = Path("npc/verif/records/process/agent-20261230")
STATE = Path(".agent")
SKILLS = Path("agent/skills")
PARSER = MarkdownIt("commonmark").enable("table")
ROOT = Path.cwd().resolve()


def pages():
    for name in ("README.md", "AGENTS.md", "nemu/README.md", "npc/README.md",
                 "npc/verif/README.md", "npc/ooo/README.md"):
        yield Path(name)
    for name in ("agent", ".agent", "npc/verif/docs", "npc/verif/records", "npc/verif/linux"):
        for root, dirs, files in os.walk(name):
            dirs[:] = sorted(d for d in dirs if d not in {"build", ".git"})
            for file in sorted(files):
                if file.endswith(".md"):
                    yield Path(root, file)


@lru_cache(None)
def parse(path):
    if not path.resolve().is_relative_to(ROOT):
        raise ValueError(f"source outside workspace: {path}")
    anchors, counts, links = set(), Counter(), []
    heading = False
    for token in PARSER.parse(path.read_text()):
        if token.type == "heading_open":
            heading = True
        if token.type == "inline" and heading:
            title = "".join(t.content for t in token.children if t.type in {"text", "code_inline"})
            slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
            anchors.add(slug if not counts[slug] else f"{slug}-{counts[slug]}")
            counts[slug] += 1
            heading = False
        for part in [token, *(token.children or [])]:
            if part.type in {"html_inline", "html_block"}:
                anchors.update(re.findall(r'<a\s+(?:id|name)=["\x27]([^"\x27]+)', part.content))
            if part.type in {"link_open", "image"}:
                u = urlsplit(part.attrGet("href" if part.type == "link_open" else "src"))
                if not (u.scheme or u.netloc or u.path.startswith("/")):
                    target = path.parent / unquote(u.path) if u.path else path
                    links.append((Path(os.path.normpath(target)), unquote(u.fragment)))
    return anchors, links


def missing(target, fragment):
    if not target.resolve().is_relative_to(ROOT):
        return "outside"
    if not target.exists():
        return "path"
    if fragment and target.suffix == ".md" and fragment not in parse(target)[0]:
        return "anchor"
    return None


def audit():
    files = list(pages())
    broken, total = Counter(), 0
    for path in files:
        for target, fragment in parse(path)[1]:
            total += 1
            kind = missing(target, fragment)
            if kind:
                broken[f"{path}\t{target}#{fragment}\t{kind}"] += 1
    print(f"pages={len(files)} links={total} unresolved={broken.total()}")
    return broken


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def historical_gaps():
    # Compare exact occurrences, not a blanket exemption for the records tree.
    inventory = REPORT.parent / "system_review_20261212/checks/historical-link-gaps.tsv"
    gaps = Counter()
    for line in inventory.read_text().splitlines()[1:]:
        _, source, _, dest, fragment, reason = line.split("\t")
        if reason == "MISSING" and not dest.startswith("/"):
            gaps[f"{source}\t{dest}#{fragment}\tpath"] += 1
    return gaps


def check_skill(name, content):
    header, metadata, body = content.split("---\n", 2)
    data = yaml.safe_load(metadata)
    require(not header and data["name"] == name and re.fullmatch("[a-z0-9-]+", name), name)
    require(isinstance(data.get("description"), str) and data["description"].strip(), name)
    for item in ("**触发**", "**输入**", "**交付**", "](../../README.md)"):
        require(item in body, f"{name} lacks {item}")


def check_registry():
    files = sorted(SKILLS.glob("*/README.md"))
    targets = {p for p, _ in parse(Path("agent/README.md"))[1] if SKILLS in p.parents}
    require(files and set(files) == targets, f"skill registration mismatch: {targets ^ set(files)}")
    for path in files:
        check_skill(path.parent.name, path.read_text())
    print(f"skills={len(files)}")


def table(text, heading):
    marker = f"| {heading} |"
    require(text.count(marker) == 1, f"expected one {heading} table")
    lines = text.split(marker)[1].split("\n\n", 1)[0].splitlines()
    for line in lines[2:]:
        require(line.startswith("|") and line.endswith("|"), line)
        yield [v.strip() for v in line[1:-1].split("|")]


def check_tasks(queue, current, expected=None):
    statuses = "PLANNED READY IN_PROGRESS REVIEW ACCEPTED CLOSED REWORK BLOCKED".split()
    results = "PASS FAIL NOT_RUN BLOCKED PARTIAL WAIVED STALE".split()
    tasks = {}
    for key, status, dep, result, card in table(queue, "任务 ID"):
        require(key and key not in tasks, f"duplicate or empty ID {key}")
        require(status in statuses and result in results and "](" in card, f"bad row {key}")
        if status in ("ACCEPTED", "CLOSED"):
            require(result == "PASS", f"no PASS for {key}")
        tasks[key] = (status, dep, card)
    for key, (status, dep, _) in tasks.items():
        ancestors = {key}
        while dep != "—":
            require(dep in tasks and dep not in ancestors, f"{key}: bad dependency {dep}")
            ancestors.add(dep)
            if status not in ("PLANNED", "BLOCKED", "REWORK"):
                require(tasks[dep][0] == "CLOSED", f"open prerequisite {dep} of {key}")
            dep = tasks[dep][1]
    marker = "<!-- end-active-context -->"
    require(current.count(marker) == 1, "missing or duplicate checkpoint")
    branches, anchors = {}, {}
    for branch, baseline, link, action in table(current.split(marker)[0], "分支"):
        require(branch and branch not in branches and baseline and action, f"bad route {branch}")
        match = re.fullmatch(r"\[([^]]+)\]\(TASK_QUEUE\.md#([\w-]+)\)", link)
        require(match and match[1] in tasks, f"unknown pointer {link}")
        key, anchor = match.groups()
        require(queue.count(f'<a id="{anchor}">') == 1 and f"](#{anchor})" in tasks[key][2],
                f"ambiguous target {link}")
        branches[branch] = key
        anchors[branch] = anchor
    require(branches, "no branch entry")
    if expected is not None:
        require(anchors == expected, f"route changed during migration: {anchors} vs {expected}")
    return len(tasks), branches


def check_migration():
    before = json.loads((REPORT / "baseline.json").read_text())
    for name in ("CURRENT_STATE.md", "TASK_QUEUE.md"):
        source = STATE / ("archive-20261229-" + name)
        require(hashlib.sha256(source.read_bytes()).hexdigest() == before["hashes"][str(STATE / name)],
                f"original changed: {name}")
        ids = set(re.findall(r'<a id="([^"]+)"', source.read_text()))
        require(ids <= parse(STATE / name)[0], f"lost anchors in {name}")
    for row in before["initial"]:
        path = Path(row[3:])
        data = path.read_bytes()
        if path in (REPORT.parent / "README.md", REPORT.parents[1] / "README.md"):
            data, count = re.subn(rb"^> .*?\(.*?agent-20261230/README\.md\).*?\n\n", b"", data,
                                  flags=re.MULTILINE)
            require(count == 1, f"expected a single index insertion in {path}")
        require(hashlib.sha256(data).hexdigest() == before["hashes"][str(path)], f"changed: {path}")
    old = (STATE / "archive-20261229-CURRENT_STATE.md").read_text().split("<!-- end-active-context -->")[0]
    routes = dict(re.findall(r"^- \*\*(\w+)\*\* .*?\(TASK_QUEUE\.md#([\w-]+)\)", old, re.M))
    require(len(routes) == 2, "cannot recover both original branch pointers")
    print(f"originals=2 initial_paths={len(before['initial'])} intact")
    return routes


def self_test():
    # Deliberate mutations are in memory only.
    q = "| 任务 ID | 状态 | 前置 ID | 验证 | 卡 |\n|---|---|---|---|---|\n"
    q += "| A | CLOSED | — | PASS | [a](#a) |\n| B | BLOCKED | A | PARTIAL | [b](#b) |"
    q += '\n\n<a id="a"></a>\n<a id="b"></a>'
    row = "| test | head | [B](TASK_QUEUE.md#b) | wait |\n"
    c = "| 分支 | 基线 | 指针 | 动作 |\n|---|---|---|---|\n" + row + "\n<!-- end-active-context -->"
    expected = {"test": "b"}
    require(check_tasks(q, c, expected) == (2, {"test": "B"}), "valid fixture rejected")
    bad = [(q.replace("PASS", r), c) for r in ("FAIL", "NOT_RUN", "STALE", "PARTIAL", "WAIVED")]
    bad += [(q.replace("CLOSED", "ACCEPTED").replace("PASS", "FAIL"), c),
            (q.replace("—", "B"), c), (q.replace("—", "missing"), c),
            (q.replace("| B |", "| A |"), c), (q, c.replace(row, row * 2)),
            (q, c.replace("#b", "#a")), (q.replace("BLOCKED", "DONE"), c),
            (q, c.replace(row, "")), (q, c.replace("test", "unknown")),
            (q, c.replace("[B](TASK_QUEUE.md#b)", "[A](TASK_QUEUE.md#a)"))]
    for queue, current in bad:
        try:
            check_tasks(queue, current, expected)
        except ValueError:
            continue
        raise ValueError("invalid task fixture accepted")
    path = SKILLS / "resume/README.md"
    check_skill("resume", path.read_text())
    try:
        check_skill("resume", path.read_text().replace("description:", "omitted:"))
    except ValueError:
        pass
    else:
        raise ValueError("missing description accepted")
    require(not missing(path, "project-resume"), "valid anchor rejected")
    require(missing(path, "no-such-section") == "anchor", "broken anchor accepted")
    require(missing(path / "absent", "") == "path", "broken path accepted")
    require(missing(Path(".."), "") == "outside", "path outside workspace accepted")
    print(f"positive fixtures passed, negative fixtures rejected={len(bad) + 4}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--self-test", action="store_true", help="only run in-memory fault cases")
    mode.add_argument("--migration", action="store_true", help="also compare the 2026-12-30 local baseline")
    args = cli.parse_args()
    if args.self_test:
        self_test()
        return
    check_registry()
    expected = check_migration() if args.migration else None
    count, routes = check_tasks((STATE / "TASK_QUEUE.md").read_text(),
                                (STATE / "CURRENT_STATE.md").read_text(), expected)
    print(f"tasks={count} routes={routes}")
    new = audit() - historical_gaps()
    require(not new, f"unexpected broken links: {new}")


if __name__ == "__main__":
    main()
