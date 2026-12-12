"""Directed probes only. Build outside the tree and run positive and negative traces."""
import os
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise SystemExit("tests require assertions")
NPC = Path(__file__).resolve().parents[5]
PERF = NPC / 'verif/perf'
TEST = r"""
module probe_smoke;
  import "DPI-C" function void start_trace();
  import "DPI-C" function void end_trace();
  bit clk, rst=1, valid, decode, exe, stop, tail, discard, bubble;
  bit ready, readreq, writereq, rdmiss, wrmiss, wrwb, hit, resp;
  bit [31:0] addr;
  bit aw, ar, w, r, last;
  perf_counters cnt (
    .I_clk(clk), .I_rst(rst), .I_mem_ready(ready),
    .I_inst_valid(valid), .IF_ID_valid(decode), .ID_EX_allowin(1'b1),
    .IF_ID_bubble(bubble), .ID_EX_valid(exe), .EX_MEM_allowin(1'b1),
    .IF_ID_full(tail), .IF_slot(tail), .IF_discard(discard),
    .difftest_valid(stop), .ebreak(stop), .O_mem_addr(addr),
    .EX_MEM_mem_rd_en(readreq), .O_mem_wen(writereq));
  icache_stats ic(.I_clk(clk), .I_rst(rst), .rd_hit(hit),
    .O_cpu_rvalid(resp), .rd_miss(1'b0), .I_cpu_addr(addr));
  dcache_stats dc(.I_clk(clk), .I_rst(rst), .I_cpu_addr(addr),
    .I_cpu_rd_req(readreq), .I_cpu_wr_req(writereq), .O_cpu_mem_ready(ready),
    .rd_miss(rdmiss), .wr_miss(wrmiss), .wr_wb(wrwb));
  dcache_axi_probe bus(.I_clk(clk),.I_rst(rst), .O_mem_awaddr(addr),
    .O_mem_araddr(addr), .O_mem_awvalid(aw), .I_mem_awready(1'b1),
    .O_mem_arvalid(ar), .I_mem_arready(1'b1), .O_mem_wvalid(w),
    .I_mem_wready(1'b1), .I_mem_rvalid(r), .O_mem_rready(1'b1),
    .O_mem_wlast(last), .I_mem_rlast(last));
  task tick;
    #1; clk=1; #1; clk=0;
  endtask
  initial begin
    start_trace(); tick(); rst=0;
    if ($test$plusargs("snapshots")) repeat(10000001) tick();
    if ($test$plusargs("wrwb")) begin
      addr=32'h80000000; writereq=1; wrmiss=1; ready=1; tick();
      ready=0; wrwb=1; tick(); tick(); wrwb=0; ready=1; tick();
      // Leave the next write-back in flight. Its cycles must not reduce completed fill.
      ready=0; wrwb=1; tick(); tick(); tick();
      if (dc.wmp_n[1]!=1 || dc.wmp_total[1]!=3 || dc.wrmp_wb_total[1]!=2)
        $fatal(1,"in-flight write-back included");
      end_trace(); $finish;
    end
    addr=32'h80000000; readreq=1; rdmiss=1;
    hit=1; tick(); resp=1; tick(); ready=1; tick();
    hit=0; tick(); resp=0; readreq=0; rdmiss=0; tick();
    if (ic.c_hit!=3 || ic.hl_n!=3 || ic.hl_total!=3 ||
        dc.rmp_n[1]!=2 || dc.rmp_total[1]!=2) $fatal(1,"hit/miss back-to-back");
    writereq=1; wrmiss=1; ready=0; tick(); tick(); ready=1; tick(); tick();
    wrmiss=0; addr=32'h0f000000; tick(); tick();
    writereq=0; tick();
    if (dc.wmp_n[1]!=2 || dc.wmp_total[1]!=2 || dc.mmio_n[0]!=2 ||
        dc.c_rd_miss!=2 || dc.c_wr_miss!=2) $fatal(1,"write/MMIO/handshake");
    addr=32'ha1000020; ar=1; tick(); ar=0; addr=0; r=1; tick(); last=1; tick();
    r=0; last=0; addr=32'ha7000040; aw=1; w=1; tick();
    aw=0; addr=0; last=1; tick(); w=0;
    // One WB, one discarded fetch, two outstanding slots. Both discrepancy signs fail.
    valid=1; tick(); decode=1; tick(); decode=0; exe=1; tick(); exe=0;
    discard=1; tick(); discard=0; valid=0; tail=1;
    if ($test$plusargs("excess")) begin valid=1; tick(); valid=0; end
    if ($test$plusargs("missing")) begin bubble=1; decode=1; tick(); decode=0; end
    stop=1; tick(); end_trace(); $finish;
  end
endmodule
"""
with tempfile.TemporaryDirectory(prefix='npc-probe-') as td:
    root = Path(td)
    (root/'shim.cpp').write_text("""
void init_perf_traces(const char *, const char *);
void close_perf_traces();
void retire_trace(unsigned pc);
extern "C" void start_trace() {
    init_perf_traces("smoke.sv",nullptr);
    retire_trace(0x30000000);
    retire_trace(0x30000000);
}
extern "C" void end_trace() { close_perf_traces(); }
""")
    # Unit-level drivers replace only the bind statements. Separately lint production binds.
    sources = [PERF / (name + '.sv') for name in
               ('perf_counters', 'icache_stats', 'dcache_stats', 'dcache_axi_probe')]
    subprocess.run(['verilator', '--lint-only', '-Wno-NOTREDOP', '--top-module',
                    'ysyx_22040750', NPC / 'vsrc/ysyx_22040750.v', *sources], cwd=root, check=True)
    (root/'smoke.sv').write_text(''.join(p.read_text().split('\nbind ')[0] for p in sources) + TEST)
    subprocess.run(['verilator', '--binary', '--timing', '--top-module', 'probe_smoke',
                    '-Wno-PINMISSING', '-j', '2', 'smoke.sv', 'shim.cpp', NPC/'csrc/trace.cpp'],
                   cwd=root, check=True, env={**os.environ, 'CCACHE_DISABLE':'1'}, stdout=subprocess.DEVNULL)
    base_env = {k:v for k,v in os.environ.items() if k not in
                ('CACHESIM_TRACE','RETIRE_TRACE','PERF_CTR_TRACE')}
    subprocess.run([root/'obj_dir/Vprobe_smoke'], cwd=root, check=True,
                   env=base_env, stdout=subprocess.DEVNULL)
    for case in ('ok', 'excess', 'missing'):
        trace = root / (case + '.trace')
        log = subprocess.check_output([root/'obj_dir/Vprobe_smoke', '+' + case], cwd=root,
                                      env={**base_env, 'CACHESIM_TRACE':str(trace),
                                           'RETIRE_TRACE':'ret.trace'}, text=True)
        assert (root/'ret.trace').read_text().splitlines() == ['F 30000000']*2
        assert trace.read_text().splitlines() == ['R 80000000']*2 + ['W 80000000']*2 + ['W 0f000000']*2
        for key in ('DCR: addr=0xa1000020', 'DCR: addr=0xa1000028',
                    'DCW: addr=0xa7000040', 'DCW: addr=0xa7000048'):
            assert log.count(key) == 1, log
        assert log.count('PERF-CHECK FAIL') == int(case != 'ok'), log
        assert ('PERF-CHECK FAIL fetch:' in log) == (case != 'ok'), log
        print(case, next(line for line in log.splitlines() if ' fetch:' in line))

    snap = subprocess.check_output([root/'obj_dir/Vprobe_smoke','+snapshots'], cwd=root,
                                   env={**base_env, 'PERF_CTR_TRACE':'snap.csv'}, text=True)
    csv = (root/'snap.csv').read_text().splitlines()
    assert [int(row.split(',')[0]) for row in csv[1:]] == list(range(100000,10000001,100000))
    for n in (5000000,10000000):
        assert snap.count(f'PERF[snap @ {n}]: cycles={n} ') == 1
    print('100 regular CSV windows and two cumulative snapshots OK')
    wb = subprocess.check_output([root/'obj_dir/Vprobe_smoke','+wrwb'],cwd=root,env=base_env,text=True)
    assert 'DCACHE_WR_MISS_SPLIT: psram(fill_avg=1 wb_avg=2 n=1)' in wb, wb
    print('write-back split excludes pending sample')
    for bad in ({'RETIRE_TRACE':'missing/ret.trace'}, {'RETIRE_TRACE':'/dev/full'},
                {'CACHESIM_TRACE':'/dev/full'}, {'PERF_CTR_TRACE':'/dev/full'},
                {'RETIRE_TRACE':'same','CACHESIM_TRACE':'same'}, {'RETIRE_TRACE':'smoke.sv'}):
        run = subprocess.run([root/'obj_dir/Vprobe_smoke'], cwd=root, capture_output=True,
                             env={**base_env,**bad}, text=True)
        assert run.returncode == 2 and 'trace I/O error' in run.stderr, run
        print(bad, 'rejected')
