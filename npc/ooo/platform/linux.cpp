// Live UART on stdin/stdout. Keep progress and trap diagnostics on stderr.
#include "observe.h"
#include <cerrno>
#include <poll.h>
#include <unistd.h>

static std::vector<uint8_t> image(const char *path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw std::runtime_error(std::string("cannot open ") + path);
    return {std::istreambuf_iterator<char>(file), {}};
}

static bool input(Uart &uart) {
    struct pollfd fd{STDIN_FILENO, POLLIN, 0};
    if (!uart.room()) return true;
    int rc = poll(&fd, 1, 0);
    if (!rc || (rc < 0 && errno == EINTR)) return true;
    if (rc < 0 || (fd.revents & (POLLERR | POLLNVAL)))
        throw std::runtime_error("UART input poll failed");
    uint8_t buf[16];
    ssize_t n = read(fd.fd, buf, uart.room());
    if (n < 0 && errno == EINTR) return true;
    if (n < 0) throw std::runtime_error("UART input read failed");
    for (int i = 0; i < n; ++i) uart.push(buf[i]);
    return n != 0;
}

static void run(int argc, char **argv) {
    if (argc != 7) throw std::runtime_error("expected boot firmware dtb Image cycles rx-file");
    const uint64_t limit = std::stoull(argv[5]);
    Uart uart;
    AxiRam ram(image(argv[1]), 0, "none", std::cerr, &uart, false);
    ram.preload(0x80000000, image(argv[2]));
    ram.preload(0x82200000, image(argv[3]));
    ram.preload(0x80200000, image(argv[4]));
    std::ofstream rx(argv[6], std::ios::binary);
    rx.exceptions(std::ios::badbit | std::ios::failbit);
    std::cout.exceptions(std::ios::badbit | std::ios::failbit);
    Vp2_top d;
    d.test_clint = 1;
    uint64_t cycle = 0, pc = 0, retired = 0, user = 0, traps = 0, sret = 0;
    uint64_t mt = 0, st = 0, cmp = UINT64_MAX, updates = 0, last = 0;
    uint64_t expiries = 0, retries = 0, dual = 0;
    bool fw = false, kernel = false, sv39 = false;
    auto progress = [&](const char *type) {
        std::cerr << type << " cycle=" << cycle << " pc=0x" << std::hex << pc << std::dec
                  << " retired=" << retired << " dual=" << dual << " user=" << user << " traps=" << traps
                  << " mt=" << mt << " st=" << st << " sret=" << sret << " updates=" << updates
                  << " mtime=" << d.mtime << " cmp=" << d.mtimecmp << " tx=" << uart.tx.size()
                  << " rx=" << uart.received.size() << '\n';
    };
    for (; cycle < limit; ++cycle) {
        d.clock = 0;
        d.reset = cycle < 10;
        ram.drive(d);
        d.eval();
        if (!d.reset) {
            size_t tx_count = uart.tx.size(), rx_count = uart.received.size();
            ram.sample(d, cycle);
            if (d.mtime != (cycle - 10) / 500 || d.mtip != (d.mtime >= d.mtimecmp))
                throw std::runtime_error("CLINT time or level mismatch");
            if (cmp != d.mtimecmp) {
                cmp = d.mtimecmp;
                if (++updates <= 16) progress("compare");
            }
            if ((d.retire && d.trap) || (d.retire1 && !d.retire))
                throw std::runtime_error("invalid retirement prefix");
            dual += d.retire1;
            for (int slot = 0; slot < d.retire + d.retire1; ++slot) {
                pc = slot ? d.pc1 : d.pc;
                const uint32_t insn = slot ? d.insn1 : d.insn;
                // The PRF observation is the committed state before this edge.
                const uint64_t a0 = slot && d.rd == 10 ? d.result : d.arg0;
                const uint64_t a1 = slot && d.rd == 11 ? d.result : d.arg1;
                ++retired;
                last = cycle;
                if (retired == 1 && (pc != 0x30000000 || d.priv_mode != 3))
                    throw std::runtime_error("Flash reset");
                if (!fw && pc == 0x80000000) {
                    if (retired != 7 || d.priv_mode != 3 || a0 || a1 != 0x82200000 || d.satp)
                        throw std::runtime_error("FW_JUMP entry");
                    fw = true;
                    progress("firmware");
                }
                if (!kernel && d.priv_mode != 3) {
                    if (!fw || pc != 0x80200000 || d.priv_mode != 1 || a0 ||
                        a1 != 0x82200000 || d.satp)
                        throw std::runtime_error("Linux entry");
                    kernel = true;
                    progress("kernel");
                }
                if (!sv39 && d.priv_mode == 1 && d.satp >> 60 == 8) {
                    sv39 = true;
                    progress("sv39");
                }
                if (d.priv_mode == 0 && ++user == 1) progress("userspace");
                if (insn == 0x10200073) ++sret;
                // Pinned P8 Image. Observe clockevents_program_event returning
                // to tick_handle_periodic. Repeated -ETIME is not idle time.
                if (d.priv_mode == 1 && pc == 0xffffffff8003f4e4ULL && insn == 0x00050a63) {
                    if (a0 == uint64_t(-62)) ++retries;
                    else retries = 0;
                    if (++expiries <= 16 || (retries && !(retries % 128))) {
                        progress("tick");
                        std::cerr << "tick_result=" << int64_t(a0) << " retries=" << retries << '\n';
                    }
                    if (retries >= 1024)
                        throw std::runtime_error("tick watchdog: 1024 consecutive -ETIME");
                }
            }
            if (d.trap) {
                ++traps;
                if (d.cause == 0x8000000000000007ULL) {
                    if (!d.mtip || d.to_s) throw std::runtime_error("MTIP delivery");
                    if (++mt <= 8) progress("mtip");
                } else if (d.cause == 0x8000000000000005ULL) {
                    if (!d.to_s || ++st > mt) throw std::runtime_error("STIP delivery");
                    if (st <= 8) progress("stip");
                }
                if (kernel && traps <= 128) observe(d, cycle, std::cerr, true, true);
                std::cerr << std::dec;
            }
            if (tx_count != uart.tx.size()) std::cout.put(uart.tx.back()).flush();
            if (rx_count != uart.received.size()) {
                if (!rx_count) progress("first_rx");
                rx.put(uart.received.back()).flush();
            }
            if (cycle % 10000000 == 0) progress("running");
            if (cycle - last > 1000000) throw std::runtime_error("retirement timeout");
            if (!(cycle % 1024) && !input(uart)) {
                progress("host_stop");
                d.final();
                rx.close();
                return;
            }
        }
        d.clock = 1;
        d.eval();
    }
    progress("limit");
    throw std::runtime_error("cycle budget exhausted");
}

int main(int argc, char **argv) try {
    run(argc, argv);
    return 0;
} catch (const std::exception &e) {
    std::cerr << "[FAIL] " << e.what() << '\n';
    return 1;
}
