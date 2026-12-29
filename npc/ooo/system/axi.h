#pragma once

#include "tb_signatures.h"
#include "../platform/uart.h"
#include <algorithm>
#include <cstdint>
#include <ostream>
#include <stdexcept>
#include <string>
#include <vector>

// Bare-core AXI64 subordinate. One outstanding read and one write, AW before W.
// All addresses are physical byte addresses. Narrow data stays in its AXI lanes.
class AxiRam {
    static constexpr uint32_t SRAM = 8u << 10, PSRAM = 4u << 20, FLASH = 16u << 20;
    static constexpr uint32_t UART = 0x10000000u, BASE = 0x80000000u;
    Uart *const uart;
    const uint32_t capacity;
    std::vector<uint8_t> ram;
    Signature signature;
    const unsigned delay;
    const bool timeout, bad_r, bad_b;
    std::ostream &bus;
    const bool trace_bus;

    // Lay out SRAM first so Signature::check sees the same bytes as the bus.
    bool serial(uint32_t addr) const { return uart && addr - UART < 8; }
    unsigned offset(uint32_t addr, bool write = false) const {
        if (addr - Signature::base < SRAM) return addr - Signature::base;
        if (addr - BASE < capacity) return SRAM + (addr - BASE);
        if (!write && addr - 0x30000000u < FLASH) return SRAM + capacity + (addr - 0x30000000u);
        throw std::runtime_error(std::string(write ? "AXI invalid write " : "AXI invalid read ")
                                 + std::to_string(addr));
    }

    struct Burst {
        uint32_t addr = 0;
        unsigned id = 0, len = 0, size = 0, burst = 0;
        unsigned bytes() const { return 1u << size; }
        void advance() {
            addr += bytes();
            --len;
        }
    };
    Burst r, w;
    unsigned r_wait, w_wait;
    bool reading = false, writing = false, responding = false;
    uint64_t rdata = 0;

    void address(uint64_t cycle, const Burst &a, bool store) {
        if (trace_bus) bus << std::dec << cycle << (store ? " AW 0x" : " AR 0x") << std::hex << a.addr
            << std::dec << ' ' << a.id << ' ' << a.len << ' ' << a.size << ' ' << a.burst << '\n';
        // The burst converter emits FIXED singles. Cache lines use INCR.
        if (a.size > 3 || a.addr % a.bytes() || a.burst > 1 || (a.len && a.burst != 1))
            throw std::runtime_error("AXI invalid size, alignment or burst");
        unsigned span = (a.len + 1) * a.bytes();
        if ((a.addr & 4095u) + span > 4096)
            throw std::runtime_error("AXI burst crosses 4 KiB");
        if (serial(a.addr)) {
            if (span != 1) throw std::runtime_error("AXI UART requires a single byte");
            return;
        }
        offset(a.addr, store);
        offset(a.addr + span - 1, store);
    }

    // Snapshot on entering each beat, not on every drive. A simultaneous
    // write to the same location cannot change a stalled R response.
    void read_beat() {
        rdata = 0;
        if (serial(r.addr)) {
            if (!bad_r && !timeout)
                rdata = uint64_t(uart->begin_read(r.addr - UART)) << (8 * (r.addr & 7));
            return;
        }
        for (unsigned i = 0; i < r.bytes(); ++i)
            rdata |= uint64_t(byte(r.addr + i)) << (8 * ((r.addr & 7) + i));
    }

public:
    AxiRam(const std::vector<uint8_t> &image, unsigned cycles,
           const std::string &fault, std::ostream &log, Uart *port = nullptr, bool trace = true)
        : uart(port), capacity(port ? 128u << 20 : PSRAM),
          ram(SRAM + capacity + FLASH), delay(cycles), timeout(fault == "timeout"),
          bad_r(fault == "rresp"), bad_b(fault == "bresp"), bus(log), trace_bus(trace),
          r_wait(delay), w_wait(delay) {
        if (fault != "none" && !timeout && !bad_r && !bad_b)
            throw std::runtime_error("unknown AXI fault " + fault);
        if (image.empty() || image.size() > FLASH)
            throw std::runtime_error("AXI invalid flash image size");
        std::copy(image.begin(), image.end(), ram.begin() + SRAM + capacity);
    }

    void preload(uint64_t addr, const std::vector<uint8_t> &data) {
        if (addr - BASE >= capacity || data.size() > capacity - (addr - BASE))
            throw std::runtime_error("AXI preload outside main RAM");
        std::copy(data.begin(), data.end(), ram.begin() + SRAM + (addr - BASE));
    }

    bool write_pending() const { return writing || responding; }
    uint8_t byte(uint32_t addr) const { return ram[offset(addr)]; }
    bool signature_ok(const std::string &name) const {
        return signature.check(name, ram.data(), nullptr);
    }

    // Call before low-phase eval. Outputs depend only on the previous sample.
    template<class D> void drive(D &d) const {
        d.io_master_arready = !reading && !r_wait;
        d.io_master_rvalid = reading && !r_wait && !timeout;
        d.io_master_rid = r.id;
        d.io_master_rdata = rdata;
        d.io_master_rlast = d.io_master_rvalid && !r.len;
        d.io_master_rresp = bad_r && d.io_master_rvalid ? 2 : 0;
        d.io_master_awready = !writing && !responding && !w_wait;
        d.io_master_wready = writing && !w_wait;
        d.io_master_bvalid = responding && !w_wait && !timeout;
        d.io_master_bid = w.id;
        d.io_master_bresp = bad_b && d.io_master_bvalid ? 2 : 0;
    }

    // Sample settled pins just before the rising edge, once per active cycle.
    // Each offered address, W beat and pending response waits delay cycles.
    template<class D> void sample(const D &d, uint64_t cycle) {
        if (w_wait) {
            if (responding || (writing ? d.io_master_wvalid : d.io_master_awvalid)) --w_wait;
        } else if (d.io_master_awvalid && d.io_master_awready) {
            w = {d.io_master_awaddr, d.io_master_awid, d.io_master_awlen,
                 d.io_master_awsize, d.io_master_awburst};
            address(cycle, w, true);
            writing = true;
            w_wait = delay;
        } else if (d.io_master_wvalid && d.io_master_wready) {
            unsigned strb = d.io_master_wstrb;
            if (trace_bus) bus << std::dec << cycle << " W 0x" << std::hex << w.addr << std::dec << ' ' << w.id
                << " 0x" << std::hex << d.io_master_wdata << " 0x" << strb << std::dec
                << ' ' << unsigned(d.io_master_wlast) << '\n';
            if (bool(d.io_master_wlast) != (w.len == 0))
                throw std::runtime_error("AXI WLAST mismatch");
            unsigned lanes = ((1u << w.bytes()) - 1) << (w.addr & 7);
            if (strb & ~lanes) throw std::runtime_error("AXI WSTRB outside transfer");
            if (serial(w.addr)) {
                if (strb != lanes) throw std::runtime_error("AXI UART missing WSTRB");
                if (!bad_b && !timeout)
                    uart->write(w.addr - UART, d.io_master_wdata >> (8 * (w.addr & 7)));
            } else if (!bad_b) {
                for (unsigned i = 0; i < 8; ++i) if (strb & (1u << i)) {
                    uint32_t addr = (w.addr & ~7u) + i;
                    ram[offset(addr, true)] = d.io_master_wdata >> (8 * i);
                    signature.note(addr);
                }
            }
            if (w.len) w.advance();
            else {
                writing = false;
                responding = true;
            }
            w_wait = delay;
        } else if (d.io_master_bvalid && d.io_master_bready) {
            if (trace_bus) bus << std::dec << cycle << " B 0x" << std::hex << w.addr << std::dec << ' '
                << w.id << ' ' << unsigned(d.io_master_bresp) << '\n';
            if (d.io_master_bresp) throw std::runtime_error("AXI BRESP");
            responding = false;
            w_wait = delay;
        }

        if (r_wait) {
            if (reading || d.io_master_arvalid) --r_wait;
        } else if (d.io_master_arvalid && d.io_master_arready) {
            r = {d.io_master_araddr, d.io_master_arid, d.io_master_arlen,
                 d.io_master_arsize, d.io_master_arburst};
            address(cycle, r, false);
            reading = true;
            read_beat();
            r_wait = delay;
        } else if (d.io_master_rvalid && d.io_master_rready) {
            if (trace_bus) bus << std::dec << cycle << " R 0x" << std::hex << r.addr << std::dec << ' ' << r.id
                << " 0x" << std::hex << rdata << std::dec << ' ' << unsigned(d.io_master_rlast)
                << ' ' << unsigned(d.io_master_rresp) << '\n';
            if (d.io_master_rresp) throw std::runtime_error("AXI RRESP");
            if (serial(r.addr)) uart->finish_read();
            if (r.len) {
                r.advance();
                read_beat();
            } else reading = false;
            r_wait = delay;
        }
        if (!bus) throw std::runtime_error("AXI log write failed");
    }
};
