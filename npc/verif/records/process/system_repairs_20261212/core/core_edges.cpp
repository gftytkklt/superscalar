// Directed whole-core tests. Drive only reset and an AXI RAM. All CPU probes are read-only.
#include "Vysyx_22040750.h"
#include "Vysyx_22040750__Dpi.h"
#include "Vysyx_22040750___024root.h"
#include <array>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <stdexcept>

static int stops;
extern "C" void set_diff_ptr(svBit) {}
extern "C" void set_mmio_ptr(svBit) {}
extern "C" void set_gpr_ptr(const svOpenArrayHandle) {}
extern "C" void set_wb_pc_ptr(const svOpenArrayHandle) {}
extern "C" void set_wb_inst_ptr(const svOpenArrayHandle) {}
extern "C" void sim_end() { ++stops; }

using U = uint32_t;
using Q = uint64_t;
constexpr U base = 0x80000000u, ebreak = 0x00100073, fence = 0x100f;
constexpr Q timer = (Q{1} << 63) | 7;
using Image = std::array<U, 1024>;
static Image blank() {
    Image m;
    m.fill(0x13);
    return m;
}
static U addi(U rd, U rs, U imm) { return (imm << 20) | (rs << 15) | (rd << 7) | 0x13; }
static U csr(U rd, U num, U rs, U op = 2) {
    return (num << 20) | (rs << 15) | (op << 12) | (rd << 7) | 0x73;
}
static U store(U rs, U data, U disp = 0, U width = 3) {
    return ((disp >> 5) << 25) | (data << 20) | (rs << 15) |
           (width << 12) | ((disp & 31) << 7) | 0x23;
}
static U index_of(U addr, U len) {
    if (len || (addr & 3) || (addr - base) >= sizeof(Image)) {
        std::fprintf(stderr, "invalid external RAM addr=%08x len=%d\n", addr, len);
        throw std::runtime_error("unexpected external RAM access");
    }
    return (addr - base) >> 2;
}

#define TOP(x) d.rootp->ysyx_22040750__DOT__##x
#define CPU(x) TOP(cpu_core_e__DOT__##x)
struct Run {
    bool waiting = false, dropped = false, bad_vector = false;
    int deadline = -1, timer_wb = 0, visits = 0, pulses = 0, cycles = 0;
    int ar = 0, responses = 0, end = 0, csr_writes = 0;
    U trap_pc = 0, after = 0, seen = 0, ram = 0;
    Q mip_at_target = 0;
    bool selected = false, gap = false, slot = false;
    Q cause = 0, x8 = 0, x9 = 0, epc = 0, mcause = 0, count = 0;
};
// One independent reset per run. Read latency is 1+lag clocks, write response
// follows W. The bridge splits PSRAM cache lines into 32-bit single transfers.
static Run run(Vysyx_22040750& d, Image m, int lag, U target) {
    Run r;
    stops = 0;
    bool breakpoint_issued = false;
    bool reading = false, writing = false, responding = false, vector = false;
    U ri = 0, wi = 0;
    int delay = 0;
    for (int n = 0; n < 1200; ++n) {
        d.clock = 0;
        d.reset = n < 4;
        d.io_interrupt = 0;
        d.io_master_arready = !reading;
        d.io_master_rlast = d.io_master_rvalid = reading && !delay;
        d.io_master_rdata = vector ? 0x0000001300000013ULL :
                            m[ri & ~1u] | (Q(m[ri | 1]) << 32);
        d.io_master_awready = !writing && !responding;
        d.io_master_wready = writing;
        d.io_master_bvalid = responding;
        d.io_master_bid = d.io_master_rid = d.io_master_rresp = d.io_master_bresp = 0;
        d.eval();
        if (!d.reset) {
            if (d.io_master_arvalid && d.io_master_arready) {
                // A real EBREAK may already request reset mtvec before WB stops simulation.
                vector = d.io_master_araddr == 0 && !d.io_master_arlen;
                if (!vector) ri = index_of(d.io_master_araddr, d.io_master_arlen);
                reading = true;
                delay = lag;
            } else if (delay) --delay;
            else if (d.io_master_rvalid && d.io_master_rready) reading = false;
            if (d.io_master_awvalid && d.io_master_awready) {
                wi = index_of(d.io_master_awaddr, d.io_master_awlen);
                writing = true;
            }
            if (d.io_master_wvalid && d.io_master_wready) {
                if (!d.io_master_wlast) throw std::runtime_error("missing WLAST");
                for (U j = 0; j < 8; ++j) {
                    if (!(d.io_master_wstrb & (1 << j))) continue;
                    U shift = 8 * (j & 3);
                    U byte = (d.io_master_wdata >> (8 * j)) & 0xff;
                    U& word = m[(wi & ~1u) + (j >> 2)];
                    word = (word & ~(0xffu << shift)) | (byte << shift);
                }
                writing = false;
                responding = true;
            } else if (d.io_master_bvalid && d.io_master_bready) responding = false;
            if (TOP(clint_arvalid) && TOP(clint_arready)) ++r.ar;
            if (TOP(clint_rvalid) && TOP(clint_rready)) ++r.responses;
            if (CPU(IF_ID_pc) == base + 4 * target && CPU(IF_ID_valid) &&
                !CPU(IF_ID_bubble) && !CPU(ID_EX_allowin)) {
                if (CPU(IF_ID_timer_intr) && CPU(timer_intr)) r.waiting = true;
                if (r.waiting && !CPU(timer_intr)) r.dropped = true;
            }
            // EBREAK can request mtvec a cycle after issue when a fetch is pending.
            if (CPU(IF_ID_inst) == ebreak && CPU(IF_ID_valid) && CPU(ID_EX_allowin) &&
                !CPU(IF_ID_bubble) && !(CPU(IF_ID_timer_intr) && CPU(timer_intr)))
                breakpoint_issued = true;
            if (!breakpoint_issued && CPU(O_pc_valid) && CPU(I_pc_ready) && CPU(dnpc) == base + 128)
                r.bad_vector = true;
            if (CPU(IF_ID_pc) == base + 4 * target && CPU(IF_ID_valid) &&
                CPU(ID_EX_allowin) && !CPU(IF_ID_bubble)) {
                if (r.deadline < 0) {
                    r.deadline = TOP(clint_e__DOT__mtime);
                    r.mip_at_target = CPU(csr_e__DOT__mip);
                }
                if (CPU(IF_ID_timer_intr) && CPU(timer_intr)) {
                    r.selected = true;
                    r.gap = !CPU(O_pc_valid) && !CPU(I_pc_ready) &&
                            CPU(pc_e__DOT__IF_valid) && CPU(current_pc) == base + 4*(target+1) &&
                            !CPU(npc_e__DOT__dnpc_reg_valid);
                }
            }
            if (CPU(O_inst_fencei)) {
                ++r.pulses;
                r.slot |= CPU(pc_e__DOT__slot_valid);
            }
            if (CPU(MEM_WB_valid) && !CPU(MEM_WB_bubble)) {
                U pc = CPU(MEM_WB_pc);
                r.csr_writes += CPU(MEM_WB_csr_wen);
                r.cause = CPU(MEM_WB_csr_intr_no);
                if (r.timer_wb && !r.after) r.after = pc;
                if (r.cause == timer) {
                    ++r.timer_wb;
                    r.trap_pc = pc;
                } else if (pc == base + 4 * target) {
                    ++r.visits;
                    r.seen = CPU(MEM_WB_inst);
                }
            }
        }
        d.clock = 1;
        d.eval();
        r.cycles = n + 1;
        if (stops) break;
    }
    r.end = stops;
    r.ram = m[target];
    auto& x = CPU(gpr_e__DOT__gpr);
    r.x8 = x[8]; r.x9 = x[9]; r.epc = x[18]; r.mcause = x[19]; r.count = x[20];
    return r;
}

static Image irq_program(U deadline, bool interrupt_exit) {
    Image m = blank();
    m[0] = 0x297;                   // auipc t0,0
    m[1] = addi(5, 5, 128);
    m[2] = csr(0, 0x305, 5, 1);     // mtvec = base + 0x80
    m[3] = 0x02004337;              // t1 = &mtimecmp
    m[4] = addi(7, 0, deadline);
    m[5] = store(6, 7);
    m[6] = addi(5, 0, 128);
    m[7] = csr(0, 0x304, 5, 1);     // mie.MTIE
    m[8] = csr(0, 0x300, 8, 6);     // mstatus.MIE
    if (interrupt_exit) m[14] = ebreak;
    m[15] = addi(8, 8, 1);
    m[16] = addi(9, 9, 1);
    m[17] = ebreak;
    m[32] = csr(18, 0x341, 0);
    m[33] = csr(19, 0x342, 0);
    m[34] = addi(20, 20, 1);
    m[35] = addi(7, 0, -1);
    m[36] = store(6, 7);            // clear timer source
    m[37] = 0x30200073;             // mret
    return m;
}
static bool irq(Vysyx_22040750& d, int lag, bool at_exit) {
    U k = at_exit ? 14 : 15;
    Run control = run(d, irq_program(1900, at_exit), lag, k);
    int t = control.deadline;
    Run r;
    int deadline = t - 2;
    for (; deadline >= t - 8 && deadline > 0; --deadline) {
        r = run(d, irq_program(deadline, at_exit), lag, k);
        if (r.selected) break;
    }
    bool pass = control.end == 1 && control.cause == 3 && !control.timer_wb &&
                control.visits == 1 && control.x8 == !at_exit && control.x9 == !at_exit &&
                r.selected && (at_exit || r.gap) && r.timer_wb == 1 &&
                r.trap_pc == base + 4*k && r.after == base + 128 &&
                r.epc == base + 4*k && r.mcause == timer && r.count == 1 &&
                r.end == 1 && r.cause == 3 && r.visits == 1 &&
                r.x8 == !at_exit && r.x9 == !at_exit;
    std::printf("%s timer-%s lag=%d deadline=%d selected=%d gap=%d trap=%08x next=%08x "
                "mepc=%lx mcause=%lx handlers=%lu exit=%lx visits=%d x8/x9=%lu/%lu\n",
                pass ? "PASS" : "FAIL", at_exit ? "exit" : "redirect", lag,
                deadline, r.selected, r.gap, r.trap_pc, r.after, r.epc, r.mcause,
                r.count, r.cause, r.visits, r.x8, r.x9);
    return pass;
}
static bool withdraw(Vysyx_22040750& d, int lag) {
    Image m = irq_program(1900, false);
    m[9] = addi(7, 0, -1);
    m[12] = store(6, 7);
    m[13] = 0x0252ce33; // div t3,t0,t0
    m[14] = addi(8, 8, 1);
    m[15] = addi(9, 9, 1);
    m[16] = ebreak;
    m[32] = addi(20, 20, 1);
    m[33] = ebreak;
    int t = run(d, m, lag, 12).deadline;
    // Raise MTIP two instructions before the target enters ID, then let
    // the older SD clear it while the DIV keeps the target out of EX.
    m[4] = addi(7, 0, t);
    Run r = run(d, m, lag, 14);
    // Same wait, but without the older store: a still-pending interrupt
    // must be taken once, on ID issue, followed by MRET and both increments.
    Image held = irq_program(t, false);
    held[13] = m[13];
    held[14] = m[14];
    held[15] = m[15];
    held[16] = ebreak;
    Run h = run(d, held, lag, 14);
    bool held_ok = h.waiting && !h.dropped && h.selected && h.timer_wb == 1 &&
                   h.trap_pc == base + 56 && h.after == base + 128 && h.count == 1 &&
                   h.epc == h.trap_pc && h.mcause == timer && h.visits == 1 &&
                   h.end == 1 && h.cause == 3 && h.x8 == 1 && h.x9 == 1;
    bool pass = held_ok && t > 0 && r.waiting && r.dropped && !r.selected && !r.timer_wb &&
                !r.bad_vector && !r.count && r.visits == 1 && r.end == 1 &&
                r.cause == 3 && r.x8 == 1 && r.x9 == 1;
    std::printf("%s timer-withdraw lag=%d deadline=%d waiting=%d dropped=%d "
                "trap=%d stray_fetch=%d handlers=%lu x8/x9=%lu/%lu held_ok=%d\n",
                pass ? "PASS" : "FAIL", lag, t, r.waiting, r.dropped, r.timer_wb,
                r.bad_vector, r.count, r.x8, r.x9, held_ok);
    return pass;
}
static bool smc(Vysyx_22040750& d, int lag, U k, bool pair = false) {
    Image m = blank();
    m[0] = 0x297;
    m[1] = 0x00240337;
    m[2] = addi(6, 6, 0x413);       // 0x00240413 = addi s0,s0,2
    m[3] = store(5, 6, k*4, 2);
    if (pair) m[k-2] = fence;
    m[k-1] = fence;
    m[k] = addi(8, 8, 1);
    m[k+1] = ebreak;
    Run r = run(d, m, lag, k);
    bool pass = r.end == 1 && r.cause == 3 && r.pulses == 1+pair &&
                r.ram == addi(8, 8, 2) && r.seen == r.ram && r.visits == 1 && r.x8 == 2;
    std::printf("%s fence-next lag=%d word=%u pair=%d pulses=%d slot=%d "
                "ram=%08x wb=%08x visits=%d x8=%lu cycles=%d\n",
                pass ? "PASS" : "FAIL", lag, k, pair, r.pulses, r.slot,
                r.ram, r.seen, r.visits, r.x8, r.cycles);
    return pass;
}
static bool mip(Vysyx_22040750& d, int lag) {
    Image m = blank();
    m[0] = csr(0, 0x344, 0, 1);     // ignored write to hardware-driven MIP
    m[1] = csr(8, 0x344, 0);
    m[6] = csr(9, 0x344, 0);
    m[7] = ebreak;
    Run r = run(d, m, lag, 1);
    bool pass = r.end == 1 && r.cause == 3 && r.mip_at_target == 128 &&
                r.x8 == 128 && r.x9 == 128 && !r.csr_writes;
    std::printf("%s csr-mip lag=%d immediate=%lx delayed=%lx writes=%d\n",
                pass ? "PASS" : "FAIL", lag, r.x8, r.x9, r.csr_writes);
    return pass;
}
static bool mip_edge(Vysyx_22040750& d, int lag) {
    Image m = blank();
    m[0] = 0x02004337;
    m[1] = addi(7, 0, 1900);
    m[2] = store(6, 7);
    m[8] = csr(8, 0x344, 0);
    m[9] = csr(9, 0x344, 0);
    m[10] = ebreak;
    // MIP samples the comparator one cycle before the ID read.
    int t = run(d, m, lag, 9).deadline - 1;
    m[1] = addi(7, 0, t);
    Run r = run(d, m, lag, 9);
    bool pass = t > 0 && r.end == 1 && r.cause == 3 && r.mip_at_target == 128 &&
                !r.x8 && r.x9 == 128 && !r.csr_writes;
    std::printf("%s csr-edge lag=%d deadline=%d before=%lx after=%lx writes=%d\n",
                pass ? "PASS" : "FAIL", lag, t, r.x8, r.x9, r.csr_writes);
    return pass;
}
static bool mepc(Vysyx_22040750& d, int lag) {
    Image m = blank();
    m[0] = addi(6, 0, 256);
    m[1] = csr(0, 0x341, 6, 1);    // CSRRW
    m[2] = csr(8, 0x341, 0);
    m[3] = csr(9, 0x341, 0, 7);
    m[4] = csr(18, 0x341, 0, 3);
    m[5] = csr(19, 0x341, 0, 6);
    m[6] = csr(0, 0x341, 0, 5);    // CSRRWI zero is a real write
    m[7] = csr(20, 0x341, 0);
    m[8] = ebreak;
    Run r = run(d, m, lag, 2);
    bool pass = r.end == 1 && r.cause == 3 && r.x8 == 256 && r.x9 == 256 &&
                r.epc == 256 && r.mcause == 256 && !r.count && r.csr_writes == 2;
    std::printf("%s csr-mepc lag=%d reads=%lx/%lx/%lx/%lx final=%lx writes=%d\n",
                pass ? "PASS" : "FAIL", lag, r.x8, r.x9, r.epc, r.mcause, r.count, r.csr_writes);
    return pass;
}
static bool probe(Vysyx_22040750& d, U offset) {
    Image m = blank();
    m[0] = 0x02004337;
    m[1] = (offset << 20) | (6 << 15) | ((offset == 4 ? 6 : 3) << 12) | (8 << 7) | 3;
    m[2] = ebreak;
    Run r = run(d, m, 0, 1);
    std::printf("PROBE CLINT+%x ar=%d r=%d stops=%d cycles=%d\n",
                0x4000+offset, r.ar, r.responses, r.end, r.cycles);
    return r.ar == 1 && r.responses == 1 && r.end == 1 && r.cause == 3 && r.x8 == 0;
}
int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    Verilated::threadContextp()->threads(1);
    Vysyx_22040750 d;
    if (argc == 2 && !std::strcmp(argv[1], "--probe-clint")) {
        bool mapped = probe(d, 0), high = probe(d, 4), hole = probe(d, 8);
        d.final();
        return !mapped ? 1 : (!high || !hole) ? 2 : 0;
    }
    int failures = 0;
    for (int lag : {0, 2}) {
        failures += !withdraw(d, lag);
        failures += !irq(d, lag, false);
        failures += !irq(d, lag, true);
        failures += !mip(d, lag);
        failures += !mip_edge(d, lag);
        failures += !mepc(d, lag);
        for (U word : {5, 6, 7, 8}) failures += !smc(d, lag, word);
        failures += !smc(d, lag, 7, true);
    }
    d.final();
    return failures != 0;
}
