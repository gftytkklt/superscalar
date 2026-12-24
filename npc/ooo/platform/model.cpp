#include "observe.h"

static std::vector<uint8_t> image(const char *path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw std::runtime_error(std::string("cannot open ") + path);
    return {std::istreambuf_iterator<char>(file), {}};
}

static uint64_t value(const AxiRam &ram, uint32_t addr, unsigned bytes = 8) {
    uint64_t data = 0;
    for (unsigned i = 0; i < bytes; ++i)
        data |= uint64_t(ram.byte(addr + i)) << (8 * i);
    return data;
}

static void run(int argc, char **argv) {
    const bool translated = argc == 5 && std::string(argv[4]) == "--translated";
    if (argc != 4 && argc != 7 && !translated)
        throw std::runtime_error("expected prefix delay flash [--translated | firmware dtb probe]");
    const bool firmware = argc == 7;
    const uint32_t exit_pc = firmware ? 0x80200300 : translated ? 0x30000300 : 0x30000f00;
    const std::string prefix = argv[1];
    std::ofstream trace(prefix + ".trace"), bus(prefix + ".bus"), log(prefix + ".events");
    std::ofstream serial(prefix + ".uart", std::ios::binary);
    for (auto stream : {&trace, &bus, &log, &serial})
        stream->exceptions(std::ios::badbit | std::ios::failbit);
    Uart uart;
    AxiRam ram(image(argv[3]), std::stoul(argv[2]), "none", bus, &uart);
    if (firmware) {
        ram.preload(0x80000000, image(argv[4]));
        ram.preload(0x82200000, image(argv[5]));
        ram.preload(0x80200000, image(argv[6]));
    }
    Vp2_top d;
    d.test_clint = 1;
    uint64_t cmp = UINT64_MAX, reads = 0, writes = 0;
    unsigned started = 0, completed = 0, retired = 0;
    bool sent = false, entered = false, handed_off = false;
    const std::string prompt = "OOO RX> ";
    for (uint64_t cycle = 0; cycle < (firmware ? 200000000 : 100000); ++cycle) {
        d.clock = 0;
        d.reset = cycle < 10;
        ram.drive(d);
        d.eval();
        if (!d.reset) {
            size_t prev = uart.tx.size();
            ram.sample(d, cycle);
            // Preserve every event in the directed tests. During OpenSBI
            // setup retain entry, traps, FENCE.I and the final MRET.
            if (firmware && d.retire && d.priv_mode != 3) handed_off = true;
            if (!entered || handed_off || d.trap ||
                (d.retire && ((d.insn & 0x707f) == 0x100f || d.insn == 0x30200073)))
                observe(d, cycle, trace, true, true);
            if (firmware && d.retire && d.pc == 0x80000000) entered = true;
            if (d.mtime != cycle - 10 || d.mtip != (d.mtime >= d.mtimecmp))
                throw std::runtime_error("CLINT time or level mismatch");
            if (prev != uart.tx.size()) {
                serial.put(uart.tx.back()).flush();
                if (!sent && uart.tx.size() >= prompt.size() &&
                    uart.tx.compare(uart.tx.size() - prompt.size(), prompt.size(), prompt) == 0) {
                    sent = true;
                    uart.push('K');
                }
            }
            if (d.addr >= 0x10000000 && d.addr < 0x10000008) {
                reads += d.load_req;
                writes += d.store_req;
            }
            if (d.fence_start && ++started != completed + 1)
                throw std::runtime_error("overlapping FENCE.I");
            if (d.fence_done && ++completed != started)
                throw std::runtime_error("spurious fence completion");
            if (d.retire && (d.insn & 0x707f) == 0x100f && ++retired != completed)
                throw std::runtime_error("early FENCE.I retirement");

            if (d.mtimecmp != cmp || d.fence_start || d.fence_done || d.trap ||
                (d.retire && (d.pc == 0x80000000 || d.pc == 0x80200000))) {
                log << std::hex << cycle << ' ' << d.pc << ' ' << d.arg0 << ' ' << d.arg1
                    << ' ' << d.satp << ' ' << d.mtime << ' ' << d.mtimecmp << ' ' << unsigned(d.mtip)
                    << ' ' << unsigned(d.fence_start) << ' ' << unsigned(d.fence_done)
                    << ' ' << value(ram, 0x80200280, 4) << '\n';
                cmp = d.mtimecmp;
            }
            if (d.trap && d.cause == 3 && d.pc == exit_pc) {
                if (d.arg0 != 0) throw std::runtime_error("guest failure " + std::to_string(d.arg0));
                if (ram.write_pending() || d.io_master_awvalid || d.io_master_wvalid ||
                    value(ram, 0x0f000100) != 0x600d)
                    throw std::runtime_error("pending write or wrong SRAM signature");
                if (!retired || started != retired || completed != retired)
                    throw std::runtime_error("unbalanced FENCE.I");
                if (reads != uart.reads || writes != uart.writes)
                    throw std::runtime_error("UART transaction count");
                if (firmware) {
                    if (!sent || uart.received != "K" || uart.divisor() != 1)
                        throw std::runtime_error("UART RX or divisor");
                } else if (translated) {
                    if (reads != 1 || writes != 1 || !uart.tx.empty() || !uart.received.empty())
                        throw std::runtime_error("translated UART access");
                } else {
                    if (reads || writes) throw std::runtime_error("unexpected UART access");
                    unsigned n = 0;
                    for (uint32_t a : {0x80000000, 0x81fffff8, 0x82000000, 0x83fffff8, 0x84000000, 0x87fffff8})
                        if (value(ram, a) != ++n) throw std::runtime_error("RAM writeback");
                }
                d.clock = 1;
                d.eval();
                d.final();
                for (auto stream : {&trace, &bus, &log, &serial}) stream->close();
                std::cout << "[PASS] cycle=" << cycle << " fence.i=" << retired
                          << " uart_reads=" << reads << " uart_writes=" << writes
                          << " tx=" << uart.tx.size() << " signature=600d\n";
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
        run(argc, argv);
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "[FAIL] " << e.what() << '\n';
        return 1;
    }
}
