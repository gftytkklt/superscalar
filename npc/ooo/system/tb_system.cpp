#include "Vp2_top.h"
#include "axi.h"
#include "svdpi.h"
#include <fstream>
#include <iostream>
#include <iterator>

extern "C" void set_gpr_ptr(const svOpenArrayHandle) {}
extern "C" void set_diff_ptr(unsigned char) {}
extern "C" void set_mmio_ptr(unsigned char) {}
extern "C" void set_wb_pc_ptr(const svOpenArrayHandle) {}
extern "C" void set_wb_inst_ptr(const svOpenArrayHandle) {}
extern "C" void sim_end() {} // Observe the terminal WB event directly.

static void observe(const Vp2_top &d, uint64_t cycle, std::ostream &trace, bool responses, bool priv) {
    if ((d.load_req && d.store_req) || (d.retire && d.trap))
        throw std::runtime_error("conflicting events");
    trace << std::hex;
    if (d.load_req || d.store_req) {
        unsigned lane = d.addr & 7;
        unsigned mask = d.mask;
        uint64_t data = 0;
        if (d.store_req) {
            mask >>= lane;
            if ((mask << lane) != d.mask) throw std::runtime_error("bad write lanes");
            for (unsigned i = 0; i + lane < 8; ++i)
                if (mask & (1u << i))
                    data |= (d.store_data >> (lane * 8)) & (0xffULL << (i * 8));
        }
        trace << cycle << (d.store_req ? (d.ptw ? " W " : " S ") : (d.ptw ? " P " : " L "))
              << "0 0 0 " << data
              << ' ' << d.addr << ' ' << mask << " 0\n";
    }
    if (responses && d.load_done)
        trace << cycle << (d.ptw ? " p " : " l ") << "0 0 0 " << d.load_data << " 0 0 0\n";
    if (responses && d.store_done)
        trace << cycle << (d.ptw ? " w " : " s ") << "0 0 0 0 0 0 0\n";
    if (d.retire) {
        trace << cycle << " R " << d.pc << ' ' << d.insn << ' ' << unsigned(d.rd)
              << ' ' << (d.rd ? d.result : 0) << " 0 0 0";
        if (priv) trace << ' ' << unsigned(d.priv_mode) << " 0 0";
        trace << '\n';
    }
    if (d.trap) {
        trace << cycle << " T " << d.pc << ' ' << d.insn << " 0 "
              << (priv ? d.tval : 0) << " 0 0 " << d.cause;
        if (priv) trace << ' ' << unsigned(d.priv_mode) << ' ' << unsigned(d.to_s)
                        << ' ' << d.trap_target;
        trace << '\n';
    }
}

static void run(char **argv, bool clint) {
    std::ifstream image(argv[1], std::ios::binary);
    if (!image) throw std::runtime_error("cannot open image");
    std::vector<uint8_t> rom(std::istreambuf_iterator<char>{image}, {});
    std::ofstream trace(argv[2]), bus(argv[3]);
    trace.exceptions(std::ios::badbit | std::ios::failbit);
    bus.exceptions(std::ios::badbit | std::ios::failbit);
    AxiRam ram(rom, std::stoul(argv[4]), argv[5], bus);
    const std::string name = argv[6];
    const bool ua = name.rfind("ua_", 0) == 0;
    const bool atomic = ua || name == "atomic_probe" || name == "atomic_jobs";
    const bool sv39 = name.rfind("sv39", 0) == 0;
    const bool priv = name.rfind("m1_", 0) == 0 || name == "priv_faults" || sv39;
    Vp2_top d;
    d.test_clint = clint;
    for (uint64_t cycle = 0; cycle < 100000; ++cycle) {
        d.clock = 0;
        d.reset = cycle < 10;
        ram.drive(d);
        d.eval();
        if (!d.reset) {
            ram.sample(d, cycle);
            observe(d, cycle, trace, atomic || priv, priv);
            // The directed faults image also handles a real guest EBREAK.
            const bool exit_pc = name != "priv_faults" || d.pc == 0x30000600;
            if (d.trap && (!priv || (d.cause == 3 && exit_pc))) {
                const auto cause = d.cause;
                if (ram.write_pending() || d.io_master_awvalid || d.io_master_wvalid)
                    throw std::runtime_error("trap with pending AXI write");
                d.clock = 1;
                d.eval(); // Include the terminal edge and its assertions.
                trace.close();
                bus.close();
                if (name == "cache_probe") {
                    const uint64_t expected = 0x5a22334412347788ULL;
                    for (unsigned i = 0; i < 8; ++i) {
                        auto b = uint8_t(expected >> (8 * i));
                        if (ram.byte(0x0f000000 + i) != b || ram.byte(0x80000000 + i) != b)
                            throw std::runtime_error("SRAM signature or PSRAM writeback");
                    }
                    if (ram.byte(0x0f001fff) != 0x88)
                        throw std::runtime_error("last SRAM byte");
                } else if (atomic || sv39) {
                    const uint64_t expected = name == "atomic_jobs" ? 11440 : 0x600d;
                    const uint32_t signature = ua ? 0x0f001ff8 : 0x0f000100;
                    for (unsigned i = 0; i < 8; ++i)
                        if (ram.byte(signature + i) != uint8_t(expected >> (8 * i)))
                            throw std::runtime_error("atomic SRAM signature");
                } else if (!priv && name != "exception" && !ram.signature_ok(name)) {
                    throw std::runtime_error("missing or incorrect signature");
                }
                std::cout << "[PASS] model " << (d.is_ooo ? "ooo" : "old")
                          << " cycle=" << cycle << " cause=" << cause << '\n';
                d.final();
                return;
            }
        }
        d.clock = 1;
        d.eval();
    }
    throw std::runtime_error("watchdog timeout");
}

int main(int argc, char **argv) {
    try {
        if (argc != 7 && !(argc == 8 && std::string(argv[7]) == "--no-clint"))
            throw std::runtime_error("expected image trace bus delay fault name [--no-clint]");
        run(argv, argc == 7);
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "[FAIL] " << e.what() << '\n';
        return 1;
    }
}
