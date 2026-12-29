#pragma once

#include <cstdint>
#include <deque>
#include <optional>
#include <stdexcept>
#include <string>

// Polling 16550 subset with immediate TX and one outstanding AXI read.
class Uart {
    struct Byte { uint8_t data; bool external; };
    std::deque<Byte> rx;
    std::optional<Byte> pending;
    uint8_t dll = 0, dlm = 0, ier = 0, lcr = 0, mcr = 0, scr = 0, fcr = 0;
    bool thre_pending = false;

    // Linux's IRQ=0 poll timer still reads IIR. Match the P8 serial model:
    // report sub-trigger RX as a timeout immediately, without an IRQ wire.
    uint8_t iir() {
        static constexpr unsigned trigger[] = {1, 4, 8, 14};
        uint8_t fifo = (fcr & 1) ? 0xc0 : 0;
        if ((ier & 1) && !rx.empty())
            return fifo | (rx.size() >= trigger[fcr >> 6] ? 4 : 12);
        if ((ier & 2) && thre_pending) {
            thre_pending = false;
            return fifo | 2;
        }
        return fifo | 1;
    }

public:
    std::string tx, received;
    uint64_t reads = 0, writes = 0;
    unsigned room() const { return 16 - rx.size(); }
    void push(uint8_t byte) {
        if (!room()) throw std::runtime_error("UART RX full");
        rx.push_back({byte, true});
    }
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
            return pending->data;
        case 1: return lcr & 0x80 ? dlm : ier;
        case 2: return iir();
        case 3: return lcr;
        case 4: return mcr;
        case 5: return 0x60 | !rx.empty(); // TEMT, THRE, DR
        case 6:
            if (!(mcr & 0x10)) return 0;
            return ((mcr & 2) << 3) | ((mcr & 1) << 5) | ((mcr & 0xc) << 4);
        case 7: return scr;
        default: return 0;
        }
    }

    void finish_read() {
        ++reads;
        // Internal loopback during serial probing isn't console input.
        if (pending && pending->external) received.push_back(pending->data);
        pending.reset();
    }

    void write(unsigned reg, uint8_t value) {
        ++writes;
        switch (reg) {
        case 0:
            if (lcr & 0x80) { dll = value; break; }
            if (mcr & 0x10) {
                if (room()) rx.push_back({value, false});
            } else tx.push_back(value);
            thre_pending = true;
            break;
        case 1:
            if (lcr & 0x80) dlm = value;
            else {
                if ((value & 2) && !(ier & 2)) thre_pending = true;
                ier = value & 15;
            }
            break;
        case 2:
            fcr = value;
            if (value & 2) rx.clear();
            if (value & 4) thre_pending = true;
            break;
        case 3: lcr = value; break;
        case 4: mcr = value & 31; break;
        case 7: scr = value; break;
        }
    }
};
