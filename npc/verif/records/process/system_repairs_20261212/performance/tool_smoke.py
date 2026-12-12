"""Read-only replay on an existing PERF=1 PERF_R45=1 DIFF=1 build and rv64ui-p-add/sw."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

npc = Path(__file__).resolve().parents[5]
perf = npc/'verif/perf'
sys.path.insert(0, str(perf))
from amat_report import parse_log

if len(sys.argv) != 3 or not __debug__:
    raise SystemExit("python3 -B tool_smoke.py path/to/ysyxSoCFull path/to/ref.so")
soc, ref = [Path(p).resolve() for p in sys.argv[1:]]
elf = npc.parent/'am-kernels/tests/riscv-tests/isa/npc/rv64ui-p-add'
image = elf.with_suffix(".bin")
sw = elf.with_name("rv64ui-p-sw")
for src in (soc, ref, elf, image, sw, sw.with_suffix(".bin")):
    print(src.name, hashlib.sha256(src.read_bytes()).hexdigest())

with tempfile.TemporaryDirectory(prefix='npc-perf-') as td:
    root = Path(td)
    env = {k:v for k,v in os.environ.items() if k not in
           ("CACHESIM_TRACE","RETIRE_TRACE","PERF_CTR_TRACE","SIM_END","WAVE_ON")}
    env.update(PYTHONDONTWRITEBYTECODE='1', MPLCONFIGDIR=td, PYTHONPATH=str(perf))

    def cli(cmd, rc=0, match="", extra=None):
        result = subprocess.run(cmd, env={**env, **(extra or {})}, cwd=root,
                                capture_output=True, text=True, timeout=30)
        out = result.stdout + result.stderr
        assert result.returncode == rc and match in out, (cmd, result.returncode, out)
        return out

    def tool(name, *args, **kwargs):
        return cli([sys.executable, '-B', perf/(name+'.py'), *args], **kwargs)

    dut = [soc, image, ref]
    out = cli(dut, extra=dict(CACHESIM_TRACE="cache", RETIRE_TRACE="wb", PERF_CTR_TRACE="ct"))
    (root/'run.log').write_text(out)
    (root/'dump').write_text(cli(['riscv64-linux-gnu-objdump','-d',elf]))
    for opts in (dict(RETIRE_TRACE='/dev/full'),dict(CACHESIM_TRACE='/dev/full'),
                 dict(PERF_CTR_TRACE='/dev/full'),dict(RETIRE_TRACE='bad/path')):
        cli(dut, rc=2, match='trace I/O error',extra=opts)
    print('DUT trace failures rejected 4/4')
    run = parse_log(out)
    assert (run['cycles'], run['retire'], run['tmt']) == (296548, 508, 296004)
    assert run['amat'] == (480+296004)/534
    tool('amat_report','run.log',match='AMAT=555.21')
    cases = [
        out + 'BAD TRAP', out + 'DIFF ABORT', out + 'SIM_END', out + 'TIMEOUT',
        out + 'PERF-CHECK FAIL', out + out, out.replace("bye ysyx!", ""),
        out.replace("ICACHE_SAMPLES:","MISSING:"), out.replace("hit_pending=0", "hit_pending=1"),
        out.replace("deliver=534 decode=", "deliver=532 decode="),
        out.replace("cycles=296548", "cycles=296549"), out.replace("eq_viol=0", "eq_viol=2"),
        out.replace("PERF[final]:", "PERF[final]:\nPERF[final]:"), out.replace("PERF[final]:", ""),
        out.replace('hit_cycles=480','hit_cycles=0'), out + '$finish',
        out.replace("retire=508 ifu_deliver=534", "retire=508 ifu_deliver=535"),
        out+"PERF-CHECK OK duplicate",
        out.replace('rd_cycles=0','rd_cycles=1'), out.replace('tmt_sum=296004','tmt_sum=2'),
    ]
    for bad in cases:
        assert bad != out
        (root/'bad.log').write_text(bad)
        tool("amat_report", "bad.log", rc=2, match='error:')
    print('AMAT accepted 1/1 and rejected', len(cases), 'bad logs')
    pair = ['--trace','cache','--retire-trace','wb','--objdump','dump','--out','report']
    tool("b4_quant_eval",*pair,match="matched=508 unmatched=26")
    tool("branchsim",*pair,match='final 周期=n/a')
    tool("branchsim",*pair,"--perf-log","run.log",match='taken=21 not-taken=54')
    tool("store_path_analysis",*pair,match="store 指令 0 / W 记录 0")
    tool("trace_locality","cache","--out","report",match="accesses=534")
    tool("trace_compress","cache","--out","report",match="dseg")
    tool("ctr_trace_plot","ct","--out","report",match="cycles=200,000")
    ct = (root/'ct').read_text().splitlines()
    assert len(ct)==3
    (root/'ct').write_text('\n'.join(ct[:2])+'\n')
    tool("ctr_trace_plot","ct","--out","report",match="points=1")
    (root/'ct').write_text(ct[0]+'\n')
    tool("ctr_trace_plot","ct",rc=1, match="空 CSV")
    (root/'ct').write_text('\n'.join(ct[:2]+ct[1:2])+'\n')
    tool("ctr_trace_plot","ct",rc=2,match="不递增")
    print("paired traces, real plots, empty / one / two / duplicated snapshots OK")
    out = cli([soc, sw.with_suffix(".bin"), ref], extra=dict(CACHESIM_TRACE="cache", RETIRE_TRACE="wb"))
    (root/'dump').write_text(cli(['riscv64-linux-gnu-objdump','-d',sw]))
    (root/'run.log').write_text(out)
    assert "st_region: psram=0 sram=40 mmio=0 sdram=0 flash=0" in out
    tool("branchsim",*pair,"--perf-log","run.log",match="taken=18 not-taken=54")
    table = tool("store_path_analysis",*pair,match="store 指令 40 / W 记录 40")
    assert "| wr_hit / wr_miss | 0 / 0 |" in table
    print("rv64ui-p-sw: all 40 W matched and classified as noncacheable SRAM")
    (root/'dump').write_text('30000000: 00002023 sw zero,0(zero)\n30000004: 00100073 ebreak\n')
    pc = 'F 30000000\nF 30000004\n'
    (root/'wb').write_text(pc)
    (root/'cache').write_text(pc+'W 80000000\n')
    tool("store_path_analysis",*pair,match='| sw | 1 | 4 |')
    tool("branchsim",*pair,"--perf-log","run.log",rc=2,match="不符")
    for count in (0, 2):
        (root/'cache').write_text(pc+'W 80000000\n'*count)
        tool("store_path_analysis",*pair,rc=2,match="W 记录")
    (root/'cache').write_text('F 30000004\n')
    for name in ('b4_quant_eval','branchsim','store_path_analysis'):
        tool(name,*pair,rc=1,match="对齐失败")
    (root/'cache').write_text(pc+'R broken\n')
    for name in ('trace_locality','trace_compress'):
        tool(name,'cache',rc=1,match="截断")
    (root/'cache').write_text(pc+'R 8fffffff\nW 00000000\n')
    for fault in ("C.CODECS=[('x',C.enc_text,lambda d:([],[]))]",
                  "C.GENERAL=[('x',lambda d:d,lambda d:b'wrong')]"):
        cli([sys.executable,'-B','-O','-c',f"import trace_compress as C; {fault}; C.main()",
             'cache'],rc=2,match="roundtrip FAIL")
    print('store widths, mispair, invalid records and injected codec failures OK')
