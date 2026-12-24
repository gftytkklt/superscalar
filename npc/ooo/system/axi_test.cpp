// Isolate the AXI memory model from both CPU implementations.
#include "axi.h"
#include <iostream>
#include <sstream>

constexpr uint32_t SRAM = 0x0f000000, PSRAM = 0x80000000, FLASH = 0x30000000;

static void check(bool ok, const char *message) {
    if (!ok) throw std::logic_error(message);
}

template<class F> static void reject(const std::string &reason, F run) {
    try {
        run();
    } catch (const std::runtime_error &e) {
        if (std::string(e.what()).find(reason) != std::string::npos) return;
        throw;
    }
    throw std::logic_error("expected rejection: " + reason);
}

struct Master {
    std::ostringstream log;
    AxiRam ram;
    unsigned cycle = 0;
    uint32_t io_master_awaddr = 0, io_master_araddr = 0;
    uint64_t io_master_wdata = 0, io_master_rdata = 0;
    bool io_master_awready = false, io_master_awvalid = false;
    bool io_master_arready = false, io_master_arvalid = false;
    bool io_master_wready = false, io_master_wvalid = false, io_master_wlast = false;
    bool io_master_rready = false, io_master_rvalid = false, io_master_rlast = false;
    bool io_master_bready = false, io_master_bvalid = false;
    uint8_t io_master_awid = 1, io_master_awlen = 0, io_master_awsize = 0, io_master_awburst = 0;
    uint8_t io_master_arid = 2, io_master_arlen = 0, io_master_arsize = 0, io_master_arburst = 0;
    uint8_t io_master_bid = 0, io_master_bresp = 0, io_master_wstrb = 0;
    uint8_t io_master_rid = 0, io_master_rresp = 0;

    explicit Master(unsigned delay, const char *fault = "none")
        : ram({1, 2, 3, 4, 0xff, 0xfe, 0xfd, 0xfc}, delay, fault, log) {}

    void step() {
        ram.drive(*this);
        ram.sample(*this, ++cycle);
    }

    void handshake(bool &output, const bool &input) {
        output = true;
        unsigned start = cycle;
        do {
            check(cycle - start < 8, "handshake timeout");
            step();
        } while (!input);
        output = false;
    }

    void ar(uint32_t addr, unsigned size, unsigned len = 0, unsigned burst = 0) {
        io_master_araddr = addr;
        io_master_arsize = size;
        io_master_arlen = len;
        io_master_arburst = burst;
        handshake(io_master_arvalid, io_master_arready);
    }

    void aw(uint32_t addr, unsigned size, unsigned len = 0, unsigned burst = 0) {
        io_master_awaddr = addr;
        io_master_awsize = size;
        io_master_awlen = len;
        io_master_awburst = burst;
        handshake(io_master_awvalid, io_master_awready);
        check(ram.write_pending(), "no pending write after AW");
    }

    void w(uint64_t data, unsigned strb, bool last = true) {
        io_master_wdata = data;
        io_master_wstrb = strb;
        io_master_wlast = last;
        handshake(io_master_wvalid, io_master_wready);
        check(ram.write_pending(), "write cleared before B");
    }

    void b() {
        handshake(io_master_bready, io_master_bvalid);
        check(io_master_bid == 1 && !io_master_bresp && !ram.write_pending(), "B response");
    }

    void r(uint64_t expected, bool last = true) {
        handshake(io_master_rready, io_master_rvalid);
        check(io_master_rid == 2 && !io_master_rresp && io_master_rlast == last, "R response");
        check(io_master_rdata == expected, "R data");
    }
};

static void transfers(unsigned delay) {
    Master m(delay);
    check(!m.ram.write_pending() && !m.ram.byte(FLASH + 0xffffff), "initial state");
    m.ar(FLASH + 4, 2);
    m.r(0xfcfdfeff00000000ULL);
    check(m.cycle == 2 * (delay + 1), "AR/R delay");

    constexpr uint64_t old = 0x4433221100000000ULL;
    m.aw(PSRAM + 4, 2);
    m.w(old, 0xf0);
    m.b();
    check(m.cycle == 5 * (delay + 1), "AW/W/B delay");

    // Stall the read while a sparse write changes the same upper word.
    m.ar(PSRAM + 4, 2);
    for (unsigned i = 0; i <= delay; ++i) m.step();
    check(m.io_master_rvalid && m.io_master_rdata == old, "first R");
    m.aw(PSRAM + 4, 2);
    m.w(0x8877665500000000ULL, 0x50);
    for (unsigned i = 0; i < delay + 3; ++i) {
        m.step();
        check(m.io_master_rvalid && m.io_master_rlast && m.io_master_rdata == old, "held R");
        check(m.io_master_bvalid == (i >= delay) && m.ram.write_pending(), "held B");
    }
    m.b();
    m.r(old);
    m.ar(PSRAM + 4, 2);
    m.r(0x4477225500000000ULL);

    constexpr uint32_t line = PSRAM + 0x3fffe0;
    constexpr uint64_t data = 0x123456789abcdef0ULL;
    m.aw(line, 3, 3, 1);
    for (unsigned i = 0; i < 4; ++i) m.w(data + i, 0xff, i == 3);
    m.b();
    m.ar(line, 3, 3, 1);
    for (unsigned i = 0; i < 4; ++i) m.r(data + i, i == 3);

    m.aw(SRAM + 8191, 0);
    m.w(0x7800000000000000ULL, 0x80);
    m.b();
    m.ar(SRAM + 8191, 0);
    m.r(0x7800000000000000ULL);
}

static void signatures(unsigned delay) {
    Master m(delay);
    m.aw(SRAM, 2);
    m.w(0, 0x0f);
    m.b();
    m.aw(SRAM + 8, 2);
    m.w(0x8000, 0x0f);
    m.b();
    check(m.ram.signature_ok("shift_fwd"), "shift_fwd signature");
    m.aw(SRAM, 3);
    m.w(0x600d000000000001ULL, 0xff);
    m.b();
    check(m.ram.signature_ok("lduse_fwd"), "lduse_fwd signature");
    m.aw(SRAM, 3, 3, 1);
    m.w(~0ULL, 0xff, false);
    m.w(~4ULL, 0xff, false);
    m.w(~0ULL, 0xff, false);
    m.w(0, 0xff);
    m.b();
    check(m.ram.signature_ok("bug3_div"), "bug3_div signature");
}

static void faults(unsigned delay) {
    for (auto a : {0x2ffffffcu, 0x31000000u, 0x80400000u, 0x0f002000u, 0xffffffffu})
        reject("invalid read", [&] { Master(delay).ar(a, 0); });
    reject("invalid write", [&] { Master(delay).aw(FLASH, 2); });
    reject("size", [&] { Master(delay).ar(PSRAM, 4); });
    reject("alignment", [&] { Master(delay).ar(SRAM + 1, 1); });
    reject("burst", [&] { Master(delay).ar(SRAM, 2, 3, 2); });
    reject("4 KiB", [&] { Master(delay).aw(PSRAM + 0xff8, 3, 1, 1); });
    reject("WSTRB", [&] {
        Master m(delay);
        m.aw(PSRAM + 4, 2);
        m.w(0xff, 1);
    });
    reject("WLAST", [&] {
        Master m(delay);
        m.aw(PSRAM, 3, 3, 1);
        m.w(0x1234, 0xff);
    });

    // An error response must be held until its handshake, then fail the run.
    Master rd(delay, "rresp");
    rd.ar(FLASH, 2);
    for (unsigned i = 0; i < delay + 2; ++i) rd.step();
    check(rd.io_master_rvalid && rd.io_master_rresp == 2, "missing read error");
    reject("RRESP", [&] { rd.r(0); });
    Master wr(delay, "bresp");
    wr.aw(SRAM, 3);
    wr.w(~0ULL, 0xff);
    for (unsigned i = 0; i < delay + 2; ++i) wr.step();
    check(wr.io_master_bvalid && wr.io_master_bresp == 2 && !wr.ram.byte(SRAM), "write error");
    reject("BRESP", [&] { wr.b(); });
    Master stall(delay, "timeout");
    stall.ar(FLASH, 2);
    stall.io_master_rready = true;
    for (int i = 0; i < 10; ++i) {
        stall.step();
        check(!stall.io_master_rvalid && !stall.io_master_arready, "timeout escaped");
    }
}

int main() try {
    for (unsigned delay : {0u, 3u}) {
        transfers(delay);
        signatures(delay);
        faults(delay);
        std::cout << "[PASS] AXI delay=" << delay << '\n';
    }
} catch (const std::exception &error) {
    std::cerr << "[FAIL] AXI " << error.what() << '\n';
    return 1;
}
