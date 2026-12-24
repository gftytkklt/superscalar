// Sequential RV64 model for the test programs. No ROB or pipeline state.
#pragma once
#include <array>
#include <cstdint>
#include <unordered_map>

using U = uint64_t;
using S = int64_t;
using Registers = std::array<U, 32>;
using Memory = std::unordered_map<U, uint8_t>;
constexpr U error_addr = 0x80;  // artificial access fault in the flat test RAM

struct Event {
    U pc, next;
    uint32_t insn;
    unsigned rd;
    U data = 0;
    int cause = -1;
    bool mem = false, store = false;
    unsigned size = 0;
    U addr = 0, bus_data = 0;
};

static U mask(unsigned bits) {
    return ~U(0) >> (64 - bits);
}

static U sext(U x, unsigned bits) {
    U sign = U(1) << (bits - 1);
    return ((x & mask(bits)) ^ sign) - sign;
}

static U muldiv(U a, U b, unsigned op, bool word) {
    // Wider signed math also handles INT_MIN / -1 without C++ overflow.
    if (word) {
        a = (op & 1) ? uint32_t(a) : sext(a, 32);
        b = (op & 1) ? uint32_t(b) : sext(b, 32);
    }
    const __int128 sa = S(a), sb = S(b);
    switch (op) {
        case 0: return a * b;
        case 1: return (sa * sb) >> 64;
        case 2: return (sa * b) >> 64;
        case 3: return (static_cast<unsigned __int128>(a) * b) >> 64;
        case 4: return b ? U(sa / sb) : ~U(0);
        case 5: return b ? a / b : ~U(0);
        case 6: return b ? U(sa % sb) : a;
        default: return b ? a % b : a;
    }
}

// Arithmetic input streams contain legal encodings. This deliberately only
// decodes the exercised subset, including the specific fault probes below.
static Event predict(U pc, uint32_t i, const Registers &x, Memory &ram) {
    unsigned op = i & 127, f = i >> 12 & 7;
    Event e{pc, pc + 4, i, i >> 7 & 31};
    U a = x[i >> 15 & 31], b = x[i >> 20 & 31], imm = sext(i >> 20, 12);
    switch (op) {
        case 0x37: case 0x17:
            e.data = sext(i & ~4095u, 32) + (op == 0x17 ? pc : 0);
            break;
        case 0x13: case 0x1b: case 0x33: case 0x3b: {
            bool word = op & 8, reg = op & 32, alt = (i >> 30) & 1;
            if (!reg) b = imm;
            unsigned sh = b & (word ? 31 : 63);
            if (reg && (i >> 25) == 1) {
                if (word && f >= 1 && f <= 3) {
                    e.cause = 2;
                    break;
                }
                e.data = muldiv(a, b, f, word);
            } else switch (f) {
                case 0: e.data = reg && alt ? a - b : a + b; break;
                case 1: e.data = a << sh; break;
                case 2: e.data = S(a) < S(b); break;
                case 3: e.data = a < b; break;
                case 4: e.data = a ^ b; break;
                case 5:
                    if (word) a = alt ? sext(a, 32) : uint32_t(a);
                    e.data = alt ? U(S(a) >> sh) : a >> sh;
                    break;
                case 6: e.data = a | b; break;
                case 7: e.data = a & b; break;
            }
            if (word) e.data = sext(e.data, 32);
            break;
        }
        case 0x63: {
            e.rd = 0;
            bool cond = f < 4 ? a == b : f < 6 ? S(a) < S(b) : a < b;
            if (cond != bool(f & 1))
                e.next = pc + sext((i >> 31 << 12) | ((i & 128) << 4) |
                                  ((i >> 20) & 0x7e0) | ((i >> 7) & 30), 13);
            break;
        }
        case 0x6f: case 0x67:
            e.data = pc + 4;
            e.next = op == 0x67 ? (a + imm) & ~U(1) :
                pc + sext((i >> 31 << 20) | (i & 0xff000) |
                          ((i >> 9) & 0x800) | ((i >> 20) & 0x7fe), 21);
            break;
        case 0x03: case 0x23: {
            e.store = op == 0x23;
            if (f == 7 || (e.store && f >= 4)) {
                e.cause = 2;
                break;
            }
            e.size = f & 3;
            unsigned bytes = 1u << e.size;
            e.addr = a + (e.store ? sext((i >> 25 << 5) | e.rd, 12) : imm);
            if (e.store) e.rd = 0;
            if (e.addr & (bytes - 1)) {
                e.cause = e.store ? 6 : 4;
                break;
            }
            e.mem = true;
            if (e.addr == error_addr) e.cause = e.store ? 7 : 5;
            if (e.store) {
                e.bus_data = b & mask(8 * bytes);
            } else {
                for (unsigned j = 0; j < bytes; ++j)
                    e.bus_data |= U(ram[e.addr + j]) << (8 * j);
                e.data = f & 4 ? e.bus_data : sext(e.bus_data, 8 * bytes);
            }
            break;
        }
        case 0x0f:
            e.rd = 0;
            if (f) e.cause = 2;
            break;
        default:
            e.cause = i == 0x00100073 ? 3 : i == 0x73 ? 11 : 2;
    }
    if (e.next & 3) e.cause = 0;
    return e;
}
