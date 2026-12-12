#!/usr/bin/env python3
"""读取单次 PERF 延迟仿真。报告按请求分类，AMAT 与 TMT 只用已完成样本。"""
import argparse
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse_log(raw):
    log = re.sub(r"\x1b\[[0-9;]*m", "", raw)
    failure = re.search(r"PERF-CHECK FAIL|BAD TRAP|ABORT|SIM_END|HANG|STUCK|"
                        r"TIMEOUT|\$finish|trace I/O error|Assertion failed", log, re.I)
    require(failure is None, f"仿真失败标记 {failure and failure[0]}")

    def one(pattern):
        matches = re.findall(pattern, log, re.MULTILINE)
        require(len(matches) == 1, f"应唯一出现 {pattern}，找到 {len(matches)} 处")
        return matches[0]

    # NEMU 也会打印 HIT GOOD TRAP，只有数字时间戳开头的才是 DUT 终态。
    pc = int(one(r"^\d+: HIT GOOD TRAP at pc = 0x([0-9a-fA-F]+)$"), 16)
    one(r"^hello ysyx!$")
    one(r"^bye ysyx!$")

    def row(label, keys):
        line = one("^" + re.escape(label) + r"(.*)$")
        fields = {}
        for key in keys.split():
            values = re.findall(r"(?:^| )" + key + r"=(\d+)(?= |\(|$)", line)
            require(len(values) == 1, f"{label} 字段缺失或重复 {key}")
            fields[key] = int(values[0])
        return fields

    apb = row("APBDLY_CHECK:", "n_txn eq_viol")
    axi = row("AXIDLY_CHECK:", "n_rbeats n_b eq_viol_r eq_viol_b burst_mismatch")
    require(apb["n_txn"] + axi["n_rbeats"] + axi["n_b"] > 0 and not
            (apb["eq_viol"] or axi["eq_viol_r"] or axi["eq_viol_b"] or axi["burst_mismatch"]),
            "缺少延迟校验事务或延迟等式、突发长度检查失败，请使用 PERF=1 的日志")

    end = row("PERF[ebreak]:", "cycles retire ifu_deliver exu lsu")
    final = row("PERF[final]:", "cycles retire ifu_deliver exu lsu ifu_miss mul_cyc lsu_lat_total st_lat_total")
    pipe = row("PERF-CHECK OK pipeline:", "decode exu retire ex_tail mem_tail")
    fetch = row("PERF-CHECK OK fetch:", "deliver decode bubble discarded tail")
    require(len(re.findall(r"^PERF-CHECK ", log, re.MULTILINE)) == 3, "检查项缺失或重复")
    cat = int(one(r"^PERF-CHECK OK cat_sum==decode==(\d+)$"))
    classes = row("PERF[ebreak]  classes:", "mem csr branch compute other bubble")
    require(final["cycles"] == end["cycles"] + 1 and
            0 < final["retire"] <= final["cycles"] and
            all(0 <= final[k] - end[k] <= 1 for k in ("ifu_deliver", "exu", "lsu")) and
            final["retire"] == end["retire"] == pipe["retire"], "终态计数不一致")
    require(pipe["ex_tail"] <= 1 and pipe["mem_tail"] <= 1 and fetch["tail"] <= 2 and
            pipe["decode"] == cat == fetch["decode"] == sum(classes.values()) - classes["bubble"] and
            pipe["decode"] == pipe["exu"] + pipe["ex_tail"] and
            pipe["exu"] == end["exu"] == pipe["retire"] + pipe["mem_tail"] and
            classes["bubble"] == fetch["bubble"] and
            end["ifu_deliver"] == fetch["deliver"] ==
            cat + fetch["bubble"] + fetch["discarded"] + fetch["tail"], "流水计数不守恒")

    def regions(label, names, cycles):
        line = one("^" + re.escape(label) + r"(.*)$")
        data = {}
        for name in names.split():
            pair = re.findall(r"(?:^| )" + name + r"\(avg=(\d+) n=(\d+)(?: peak=\d+)?\)", line)
            require(len(pair) == 1, f"{label} 分区缺失或重复 {name}")
            avg, n = map(int, pair[0])
            require((n == 0) == (avg == 0), f"{label} {name} 非法均值")
            data[name] = (avg, n)
        # RTL 分区均值向下取整。用原始总和算 AMAT，仅用均值的上下界检查总和。
        low = sum(avg * n for avg, n in data.values())
        high = low + sum(max(0, n - 1) for _, n in data.values())
        require(low <= cycles <= high, f"{label} 延迟总和与分区不符")
        return sum(n for _, n in data.values()), data

    ic = row("ICACHE_STAT:", "hit miss tmt_sum")
    ix = row("ICACHE_SAMPLES:", "hit_pending miss_pending hit_cycles")
    hits, _ = regions("ICACHE_STAT:", "hit_lat", ix["hit_cycles"])
    misses, im = regions("ICACHE_MISS_PENALTY:", "psram flash sdram sram_mmio other_mmio", ic["tmt_sum"])
    require(ix["hit_pending"] + ix["miss_pending"] <= 1 and hits + misses == final["ifu_deliver"] > 0 and
            hits + ix["hit_pending"] == ic["hit"] and misses + ix["miss_pending"] == ic["miss"],
            "I-cache 计数不守恒")
    dc = row("DCACHE_STAT:", "rd_hit rd_miss wr_hit wr_miss rd_wb_cyc wr_wb_cyc")
    dx = row("DCACHE_SAMPLES:", "rd_pending wr_pending mmio_pending rd_cycles wr_cycles mmio_cycles")
    require(dx["rd_pending"] + dx["wr_pending"] + dx["mmio_pending"] <= 1,
            "D-cache 同时有多笔未完成请求")
    details = {"I": im}
    for op in ("rd", "wr"):
        count, details[op] = regions(f"DCACHE_{op.upper()}_MISS_PENALTY:", "psram flash sdram", dx[op + "_cycles"])
        require(count + dx[op + "_pending"] == dc[op + "_miss"], f"D-cache {op} 计数不守恒")
    _, details["MMIO"] = regions("DCACHE_MMIO_LAT:", "sram other", dx["mmio_cycles"])
    return dict(final, pc=pc, ic=ic, ix=ix, dc=dc, dx=dx, details=details,
                amat=(ix["hit_cycles"] + ic["tmt_sum"]) / (hits + misses),
                tmt=ic["tmt_sum"] + dx["rd_cycles"] + dx["wr_cycles"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("log", type=Path)
    ap.add_argument("tag", nargs="?", default="run")
    args = ap.parse_args()
    try:
        run = parse_log(args.log.read_text())
    except (ValueError, OSError) as exc:
        ap.error(str(exc))
    ic, ix, dc, dx = (run[key] for key in ("ic", "ix", "dc", "dx"))
    cycles, retire = run["cycles"], run["retire"]
    print(f"== AMAT/TMT 报告 [{args.tag}] ==")
    print(f"final cycles={cycles:,}  retire={retire:,}  IPC={retire/cycles:.4f}")
    for name, hit, miss in (("I", ic["hit"], ic["miss"]), ("D rd", dc["rd_hit"], dc["rd_miss"]),
                            ("D wr", dc["wr_hit"], dc["wr_miss"])):
        rate = f"{miss/(hit+miss):.2%}" if hit + miss else "n/a"
        print(f"{name} hit={hit:,} miss={miss:,} 缺失率={rate}")
    print(f"未完成 I hit={ix['hit_pending']} miss={ix['miss_pending']} D rd_miss={dx['rd_pending']} "
          f"wr_miss={dx['wr_pending']} MMIO={dx['mmio_pending']}")
    print(f"I-cache AMAT={run['amat']:.2f} cyc/已完成取指，D-cache 未采集命中延迟")
    for group, regions in run["details"].items():
        print(group, "分区均值(取整)", " ".join(f"{key}={a}(n={n})" for key, (a, n) in regions.items() if n) or "n/a")
    print(f"TMT={run['tmt']:,} cyc（I 缺失 {ic['tmt_sum']:,} + D 读缺失 {dx['rd_cycles']:,} "
          f"+ D 写缺失 {dx['wr_cycles']:,}，含回写）")
    print(f"D MMIO 另计 {dx['mmio_cycles']:,} cyc。服务时间可与流水重叠，不能按节省周期解读。")


if __name__ == "__main__":
    main()
