#pragma once

#include <cstdint>
#include <deque>
#include <optional>
#include <string>

// Polling 16550 subset with immediate TX and one outstanding AXI read.
class Uart {
    std::deque<uint8_t> rx;
    std::optional<uint8_t> pending;
    uint8_t dll = 0, dlm = 0, ier = 0, lcr = 0, mcr = 0, scr = 0;
    bool fifo = false;

public:
    std::string tx, received;
    uint64_t reads = 0, writes = 0;
    void push(uint8_t byte) { rx.push_back(byte); }
    unsigned divisor() const { return (unsigned(dlm) << 8) | dll; }

    // Reserve a byte at AR, once. Input arriving while R stalls cannot
    // change this response, even when the sampled RBR was empty.
    uint8_t begin_read(unsigned reg) {
        switch (reg) {
        case 0:
            if (lcr & 0x80) return dll;
            if (rx.empty()) return 0;
            pending = rx.front();
            rx.pop_front();
            return *pending;
        case 1: return lcr & 0x80 ? dlm : ier;
        case 2: return fifo ? 0xc1 : 0x01; // IIR, no interrupts
        case 3: return lcr;
        case 4: return mcr;
        case 5: return 0x60 | !rx.empty(); // TEMT, THRE, DR
        case 7: return scr;
        default: return 0;
        }
    }

    void finish_read() {
        ++reads;
        if (pending) received.push_back(*pending);
        pending.reset();
    }

    void write(unsigned reg, uint8_t value) {
        ++writes;
        switch (reg) {
        case 0:
            if (lcr & 0x80) dll = value;
            else tx.push_back(value);
            break;
        case 1:
            if (lcr & 0x80) dlm = value;
            else ier = value;
            break;
        case 2:
            fifo = value & 1;
            if (value & 2) rx.clear();
            break;
        case 3: lcr = value; break;
        case 4: mcr = value; break;
        case 7: scr = value; break;
        }
    }
};
