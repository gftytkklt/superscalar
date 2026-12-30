#include "observe.h"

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
    std::ofstream witness;
    if (name == "ipc") {
        witness.exceptions(std::ios::badbit | std::ios::failbit);
        witness.open(std::string(argv[2]) + ".slots");
        witness << std::hex;
    }
    for (uint64_t cycle = 0; cycle < 100000; ++cycle) {
        d.clock = 0;
        d.reset = cycle < 10;
        ram.drive(d);
        d.eval();
        if (!d.reset) {
            ram.sample(d, cycle);
            observe(d, cycle, trace, atomic || priv, priv);
            if (witness.is_open()) {
                auto slot = [&](const char *tag, uint64_t seq, uint64_t pc) {
                    witness << cycle << tag << seq << ' ' << pc << '\n';
                };
                if (d.issue) slot(" I 0 ", d.issue_seq, d.issue_pc);
                if (d.issue1) slot(" I 1 ", d.issue_seq1, d.issue_pc1);
                if (d.retire) slot(" R 0 ", d.retire_seq, d.pc);
                if (d.retire1) slot(" R 1 ", d.retire_seq1, d.pc1);
            }
            // The directed faults image also handles a real guest EBREAK.
            const bool exit_pc = name != "priv_faults" || d.pc == 0x30000600;
            if (d.trap && (!priv || (d.cause == 3 && exit_pc))) {
                const auto cause = d.cause;
                if (ram.write_pending() || d.io_master_awvalid || d.io_master_wvalid)
                    throw std::runtime_error("trap with pending AXI write");
                d.clock = 1;
                d.eval(); // Include the terminal edge and its assertions.
                if (witness.is_open()) witness.close();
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
                } else if (!priv && name != "exception" && name != "ipc" && !ram.signature_ok(name)) {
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
