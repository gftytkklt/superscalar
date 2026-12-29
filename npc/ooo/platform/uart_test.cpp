// Exercise the platform AXI model independently of the guest and caches.
#include "axi.h"
#include <iostream>
#include <sstream>

constexpr uint32_t UART = 0x10000000;

static void check(bool ok, const char *why) {
    if (!ok) throw std::logic_error(why);
}

template<class F> static void reject(const char *reason, F test) {
    try {
        test();
    } catch (const std::runtime_error &e) {
        if (std::string(e.what()).find(reason) != std::string::npos) return;
        throw;
    }
    throw std::logic_error(std::string("expected rejection: ") + reason);
}

// Same pin names and phase ordering as system/axi_test.cpp. Only UART
// singles are issued here except for explicit address rejection checks.
struct Master {
    std::ostringstream log;
    AxiRam ram;
    unsigned cycle = 0;
    uint32_t io_master_awaddr = UART, io_master_araddr = UART;
    uint64_t io_master_wdata = 0, io_master_rdata = 0;
    bool io_master_awready = false, io_master_awvalid = false;
    bool io_master_arready = false, io_master_arvalid = false;
    bool io_master_wready = false, io_master_wvalid = false, io_master_wlast = true;
    bool io_master_rready = false, io_master_rvalid = false, io_master_rlast = false;
    bool io_master_bready = false, io_master_bvalid = false;
    unsigned io_master_awid = 1, io_master_awlen = 0, io_master_awsize = 0, io_master_awburst = 0;
    unsigned io_master_arid = 2, io_master_arlen = 0, io_master_arsize = 0, io_master_arburst = 0;
    unsigned io_master_bid = 0, io_master_bresp = 0, io_master_wstrb = 1;
    unsigned io_master_rid = 0, io_master_rresp = 0;

    Master(unsigned delay, Uart &uart, const char *fault = "none")
        : ram({1}, delay, fault, log, &uart) {}

    void step() {
        ram.drive(*this);
        ram.sample(*this, ++cycle);
    }
    void handshake(bool &out, const bool &in) {
        out = true;
        unsigned start = cycle;
        do {
            check(cycle - start < 8, "handshake timeout");
            step();
        } while (!in);
        out = false;
    }
    void ar(uint32_t address) {
        io_master_araddr = address;
        handshake(io_master_arvalid, io_master_arready);
    }
    void r(uint64_t expected) {
        handshake(io_master_rready, io_master_rvalid);
        check(io_master_rlast && !io_master_rresp && io_master_rdata == expected, "R beat");
    }
    void write(unsigned reg, uint8_t data) {
        io_master_awaddr = UART + reg;
        handshake(io_master_awvalid, io_master_awready);
        io_master_wdata = uint64_t(data) << (8 * reg);
        io_master_wstrb = 1u << reg;
        handshake(io_master_wvalid, io_master_wready);
    }
    void b() { handshake(io_master_bready, io_master_bvalid); }
};

static void transfers(unsigned delay) {
    Uart uart;
    Master m(delay, uart);
    m.ram.preload(0x87ffffff, {0xab});
    reject("preload", [&] { m.ram.preload(0x87ffffff, {1, 2}); });
    reject("preload", [&] { m.ram.preload(0x187ffffffULL, {1}); });
    reject("preload", [&] { m.ram.preload(0x7fffffff, {1}); });
    m.ar(0x87ffffff);
    m.r(0xab00000000000000ULL);

    auto wr = [&](unsigned reg, uint8_t data) { m.write(reg, data); m.b(); };
    auto rd = [&](unsigned reg, uint8_t data) { m.ar(UART + reg); m.r(uint64_t(data) << (8 * reg)); };
    wr(3, 0x80);
    wr(0, 1);
    wr(1, 0x12);
    check(uart.divisor() == 0x1201 && uart.tx.empty(), "DLAB");
    rd(0, 1);
    rd(1, 0x12);
    wr(3, 3);
    rd(5, 0x60);
    m.ar(UART);                    // Empty snapshot must not consume a later byte.
    uart.push('K');
    m.r(0);
    rd(5, 0x61);
    m.ar(UART);
    uart.push(0);
    for (unsigned i = 0; i < delay + 6; ++i) {
        m.step();
        check(uart.received.empty(), "RX counted before R handshake");
        if (i >= delay) check(m.io_master_rvalid && m.io_master_rdata == 'K', "stalled R");
    }
    m.r('K');
    rd(0, 0);
    rd(5, 0x60);
    check(uart.received == std::string("K\0", 2), "RBR stalled or NUL input");
    m.write(0, 'K');
    for (unsigned i = 0; i < delay + 6; ++i) m.step();
    m.b();
    check(uart.tx == "K" && uart.reads == 8 && uart.writes == 5, "duplicate UART access");
    reject("invalid read", [&] { m.ar(0x88000000); });
}

static void polling(unsigned delay) {
    Uart uart;
    Master m(delay, uart);
    auto wr = [&](unsigned reg, uint8_t data) { m.write(reg, data); m.b(); };
    auto rd = [&](unsigned reg, uint8_t data) { m.ar(UART + reg); m.r(uint64_t(data) << (8 * reg)); };

    // 8250 probe, including the modem status loopback pattern.
    wr(1, 0xff);
    rd(1, 15);
    wr(1, 0);
    wr(4, 0xfa);
    rd(4, 0x1a);
    rd(6, 0x90);
    wr(4, 0x15);
    rd(6, 0x60);
    wr(2, 7);
    for (unsigned i = 0; i < 17; ++i) wr(0, i);
    check(!uart.room(), "loopback FIFO limit");
    reject("RX full", [&] { uart.push(0xff); });
    rd(2, 0xc1); // IER disabled
    for (unsigned i = 0; i < 16; ++i) rd(0, i);
    rd(5, 0x60);
    wr(4, 0);
    rd(6, 0);
    check(uart.tx.empty() && uart.received.empty(), "loopback leaked to console");

    // A stalled IIR response acknowledges THRE once, even if data arrives
    // before the R handshake.
    wr(1, 3);
    m.ar(UART + 2);
    uart.push('Q');
    for (unsigned i = 0; i < delay + 3; ++i) m.step();
    m.r(0xc2ULL << 16);
    rd(2, 0xc4);
    rd(0, 'Q');
    rd(2, 0xc1);
    wr(1, 3);
    rd(2, 0xc1);
    wr(1, 1);
    wr(1, 3);
    rd(2, 0xc2);
    wr(0, 'T');
    uart.push('R');
    rd(2, 0xc4); // RX priority over THRE
    rd(0, 'R');
    rd(2, 0xc2);
    rd(2, 0xc1);
    check(uart.tx == "T" && uart.received == "QR", "polled TX/RX");
    wr(2, 4);
    rd(2, 2);
    rd(2, 1);

    // A short command tail still wakes the poller below the FIFO trigger.
    constexpr unsigned trigger[] = {1, 4, 8, 14};
    for (unsigned i = 0; i < 4; ++i) {
        wr(2, 3 | (i << 6));
        check(uart.room() == 16, "RX clear");
        for (unsigned j = 1; j < trigger[i]; ++j) uart.push(j);
        rd(2, i ? 0xcc : 0xc1);
        uart.push(0);
        rd(2, 0xc4);
    }
    wr(2, 3);
    rd(2, 0xc1);
    check(uart.received == "QR", "discarded bytes counted as consumed");
}

static void faults(unsigned delay) {
    Uart uart;
    uart.push('X');
    reject("single byte", [&] {
        Master m(delay, uart);
        m.io_master_arsize = 1;
        m.ar(UART);
    });
    reject("single byte", [&] {
        Master m(delay, uart);
        m.io_master_awlen = m.io_master_awburst = 1;
        m.write(0, 'Y');
    });
    reject("WSTRB", [&] {
        Master m(delay, uart);
        m.handshake(m.io_master_awvalid, m.io_master_awready);
        m.io_master_wstrb = 2;
        m.handshake(m.io_master_wvalid, m.io_master_wready);
    });
    reject("RRESP", [&] {
        Master m(delay, uart, "rresp");
        m.ar(UART);
        m.r(0);
    });
    reject("BRESP", [&] {
        Master m(delay, uart, "bresp");
        m.write(0, 'Y');
        m.b();
    });
    {
        Master m(delay, uart, "timeout");
        m.ar(UART);
        m.write(0, 'Y');
        m.io_master_rready = m.io_master_bready = true;
        for (int i = 0; i < 10; ++i) {
            m.step();
            check(!m.io_master_rvalid && !m.io_master_bvalid, "timeout escaped");
        }
    }
    check(uart.tx.empty() && uart.received.empty() && !uart.reads && !uart.writes,
          "faulting device side effect");
    Master next(delay, uart);
    next.ar(UART);
    next.r('X');
    check(uart.received == "X", "lost RX on fault");
}

int main() try {
    std::ostringstream log;
    AxiRam bare({1}, 0, "none", log);
    check(!bare.byte(0x803fffff), "bare RAM end");
    reject("invalid read", [&] { bare.byte(0x80400000); });
    reject("invalid read", [&] { bare.byte(UART); });
    for (unsigned delay : {0u, 3u}) {
        transfers(delay);
        polling(delay);
        faults(delay);
        std::cout << "[PASS] UART/RAM delay=" << delay << '\n';
    }
} catch (const std::exception &e) {
    std::cerr << "[FAIL] UART/RAM " << e.what() << '\n';
    return 1;
}
