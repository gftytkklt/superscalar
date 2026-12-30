// One pre-edge sample per cycle. Commit and memory have separate checks.
#include "Vooo_core.h"
#include "reference.h"
#include "tb_signatures.h"
#include <algorithm>
#include <fstream>
#include <random>
#include <stdexcept>
#include <tuple>
#include <vector>

using Code = std::vector<uint32_t>;
constexpr U boot = 0x30000000;
constexpr uint32_t ebreak = 0x00100073;

static void check(bool ok, const char *what) {
    if (!ok) throw std::runtime_error(what);
}

static Code image(const std::string &path) {
    std::ifstream file(path, std::ios::binary);
    check(file.good(), "cannot open image");
    Code code;
    uint8_t b[4];
    while (file.read(reinterpret_cast<char *>(b), 4))
        code.push_back(b[0] | (b[1] << 8) | (b[2] << 16) | (uint32_t(b[3]) << 24));
    check(file.eof() && !file.gcount() && !code.empty(), "empty or truncated image");
    return code;
}

static void edge(Vooo_core &dut) {
    dut.clk = 1;
    dut.eval();
    dut.clk = 0;
    dut.eval();
}

static void run(Vooo_core &dut, const std::string &name, const Code &code,
                int cause = 3, bool signature = false, bool inject = false, bool wide = false) {
    Registers x{};
    Memory ram;
    Signature sig;
    dut.clk = dut.imem_valid = dut.imem_error = dut.dmem_ready = dut.dmem_error = 0;
    dut.imem_valid1 = 0;
    dut.imem_data1 = dut.imem_data = dut.dmem_rdata = 0;
    dut.rst = 1;
    dut.eval();  // Establish a low clock before the first synchronous reset.
    edge(dut);
    dut.rst = 0;
    dut.eval();
    check(dut.imem_addr == boot && dut.imem_ready, "reset PC or fetch stalled");
    unsigned retired = 0, fetched = 0, peak = 0, mem = 0, wait = 0;
    unsigned div_done = 0, dep_done = 0, waw_done = 0, div_ret = 0, waw_ret = 0;
    unsigned pairs = 0;
    bool transferred = false, killed_mdu = false;
    std::tuple<U,U,unsigned,bool> held{};
    Event e = predict(boot, code.at(0), x, ram);

    for (unsigned cycle = 1; cycle <= 500000; ++cycle) {
        // Give the DUT no lookahead information about future branch targets.
        U index = (dut.imem_addr - boot) / 4;
        dut.imem_valid = name != "random" || cycle % 7 != 0;
        dut.imem_data = index < code.size() ? code[index] : 0;
        dut.imem_valid1 = wide && dut.imem_valid && index + 1 < code.size() &&
                          index % 8 != 7 && (name != "random" || cycle % 5 != 0);
        dut.imem_data1 = dut.imem_valid1 ? code[index + 1] : 0;
        unsigned latency = name == "random_nowait" ? 0 :
                           name == "random_stress" ? (mem * 5 + 1) % 8 : 3;
        dut.dmem_ready = wait == latency;
        dut.dmem_error = dut.dmem_ready && e.addr == error_addr;
        dut.dmem_rdata = e.bus_data | ~mask(8u << e.size);
        dut.eval();
        try {
            check(!Verilated::gotFinish(), "unexpected finish");
            check(!(dut.trap_valid && dut.retire_valid), "trap also retired");
            check(!dut.dmem_write || dut.dmem_valid, "write without request");
            killed_mdu |= dut.kill_mdu;
            if (dut.imem_valid && dut.imem_ready) {
                check(!(dut.imem_addr & 3), "unaligned fetch");
                fetched += 1 + (dut.imem_valid1 && dut.imem_ready1);
            }
            if (dut.complete_valid) {
                if (dut.complete_pc == boot + 8)  div_done = cycle;
                if (dut.complete_pc == boot + 12) dep_done = cycle;
                if (dut.complete_pc == boot + 16) waw_done = cycle;
            }
            auto payload = std::make_tuple(U(dut.dmem_addr), U(dut.dmem_wdata),
                                           unsigned(dut.dmem_size), bool(dut.dmem_write));
            if (wait) check(dut.dmem_valid && held == payload, "unstable stalled request");
            if (dut.dmem_valid) {
                check(e.mem && !transferred, "unexpected or repeated memory request");
                check(dut.dmem_write == e.store && dut.dmem_addr == e.addr &&
                      dut.dmem_size == e.size, "wrong memory operation");
                unsigned bytes = 1u << e.size;
                if (e.store)
                    check((dut.dmem_wdata & mask(bytes * 8)) == e.bus_data, "store data");
                if (!dut.dmem_ready) {
                    held = payload;
                    ++wait;
                } else {
                    transferred = true;
                    wait = 0;
                    ++mem;
                    if (e.store && !dut.dmem_error) {
                        for (unsigned j = 0; j < bytes; ++j) {
                            U addr = e.addr + j;
                            ram[addr] = dut.dmem_wdata >> (8 * j);
                            if (addr <= UINT32_MAX) sig.note(addr);
                        }
                    }
                }
            }
            if (dut.retire_valid || dut.trap_valid)
                check(e.mem == transferred, "missing memory handshake");
            check(!dut.retire_valid1 || (wide && dut.retire_valid), "invalid retirement pair");
            pairs += dut.retire_valid1;
            for (int slot = 0; slot < dut.retire_valid + dut.retire_valid1; ++slot) {
                U pc = slot ? dut.retire_pc1 : dut.retire_pc;
                uint32_t insn = slot ? dut.retire_insn1 : dut.retire_insn;
                check(!slot || !e.mem, "second slot memory operation");
                check(e.cause < 0 && pc == e.pc && insn == e.insn,
                      "retire sequence");
                check((slot ? dut.retire_rd1 : dut.retire_rd) == e.rd, "retire_rd");
                if (e.rd) {
                    U actual = (slot ? dut.retire_data1 : dut.retire_data) ^ U(inject);
                    if (actual != e.data) {
                        fprintf(stderr, "x%u expected=%016llx actual=%016llx\n", e.rd,
                                (unsigned long long)e.data, (unsigned long long)actual);
                        throw std::runtime_error("retire_data");
                    }
                    x[e.rd] = e.data;
                }
                if (e.pc == boot + 8) div_ret = cycle;
                if (e.pc == boot + 16) waw_ret = cycle;
                ++retired;
                transferred = false;
                check((e.next - boot) / 4 < code.size(), "PC outside test");
                e = predict(e.next, code[(e.next - boot) / 4], x, ram);
            }
            if (name == "window") {
                check(fetched >= retired && fetched - retired <= ROB_DEPTH, "ROB occupancy");
                peak = std::max(peak, fetched - retired);
            }
            if (dut.trap_valid) {
                check(e.cause == cause && dut.trap_cause == cause &&
                      dut.trap_pc == e.pc, "unexpected trap");
                for (unsigned n = 0; n < 70; ++n) {
                    edge(dut);
                    check(!dut.trap_valid && !dut.retire_valid && !dut.dmem_valid &&
                          !dut.imem_ready && !dut.complete_valid, "activity after trap");
                }
                if (name == "window") {
                    check(peak == ROB_DEPTH && retired > 2 * ROB_DEPTH, "ROB full/wrap");
                    check(waw_done && waw_done < div_done && div_done < dep_done &&
                          div_done < div_ret && div_ret < waw_ret, "OoO witness");
                    printf("  peak=%u complete(DIV,RAW,WAW)=%u,%u,%u retire(DIV,WAW)=%u,%u\n",
                           peak, div_done, dep_done, waw_done, div_ret, waw_ret);
                }
                if (name == "redirect")
                    check(waw_done && waw_done < div_done, "no wrong-path completion");
                if (name == "flush_mdu")
                    check(killed_mdu, "no in-flight MDU cancellation");
                if (wide && !signature) {
                    check(pairs > 0, "missing dual retirement");
                    printf("  double retirements=%u\n", pairs);
                }
                if (signature) {
                    uint8_t sram[32];
                    for (unsigned j = 0; j < sizeof sram; ++j) sram[j] = ram[sig.base + j];
                    check(sig.check(name, sram, x.data()), "missing write or wrong signature");
                }
                printf("[PASS] %s cycles=%u retired=%u transfers=%u trap=%d%s\n",
                       name.c_str(), cycle, retired, mem, cause, signature ? " signature=ok" : "");
                return;
            }
        } catch (...) {
            fprintf(stderr, "%s cycle=%u expected pc=%llx insn=%08x\n",
                    name.c_str(), cycle, (unsigned long long)e.pc, e.insn);
            throw;
        }
        edge(dut);
    }
    throw std::runtime_error("cycle limit: " + name);
}

static uint32_t addi(unsigned d, unsigned a, unsigned imm) {
    return (imm << 20) | (a << 15) | (d << 7) | 0x13;
}

static uint32_t reg(unsigned d, unsigned a, unsigned b, unsigned f,
                    unsigned high = 0, bool word = false) {
    return (high << 25) | (b << 20) | (a << 15) | (f << 12) | (d << 7) | (word ? 0x3b : 0x33);
}

static Code random_code() {
    std::mt19937 rng(0x5eed);
    Code code{addi(1, 0, -1), addi(2, 0, 1), 0x03f11113, 0x800001b7}; // x2=INT64_MIN
    for (unsigned f = 0; f < 8; ++f) {
        for (unsigned b : {0u, 1u, 2u}) {
            code.push_back(reg(4, 2, b, f, 1));
            if (f == 0 || f >= 4) code.push_back(reg(5, 3, b, f, 1, true));
        }
    }
    for (int n = 0; n < 4096; ++n) {
        unsigned a = rng() % 16, b = rng() % 16, d = rng() % 16, f = rng() % 8;
        bool word = rng() & 1;
        unsigned op = rng() % 8;
        if (op == 0) {
            code.push_back(reg(d, a, b, word && f < 4 ? 0 : f, 1, word));
        } else if (op <= 2) {
            unsigned size = f & 3, addr = 0x200 + ((rng() % 32) & ~((1u << size) - 1));
            if (op == 1)
                code.push_back((addr << 20) | ((f == 7 ? 3 : f) << 12) | (d << 7) | 3);
            else
                code.push_back((addr >> 5 << 25) | (b << 20) | (size << 12) | ((addr & 31) << 7) | 0x23);
        } else if (op <= 4) {
            if (word && f != 1 && f != 5) f = 0;
            bool alt = (f == 0 || f == 5) && (rng() & 1);
            code.push_back(reg(d, a, b, f, alt ? 32 : 0, word));
        } else {
            if (word && f != 1 && f != 5) f = 0;
            unsigned imm = rng() % 4096;
            if (f == 1 || f == 5) imm &= (word ? 31 : 63) | (f == 5 ? 1024 : 0);
            code.push_back(addi(d, a, imm) | (f << 12) | (word ? 8 : 0));
        }
    }
    code.push_back(ebreak);
    return code;
}

int main(int argc, char **argv) try {
    bool inject = argc == 3 && std::string(argv[2]) == "--inject";
    bool wide = argc == 3 && std::string(argv[2]) == "--wide";
    check(argc == 2 || inject || wide, "usage: tb <images> [--inject|--wide]");
    Vooo_core dut;
    if (wide) {
        const Code random = random_code();
        for (auto name : {"random", "random_nowait", "random_stress"})
            run(dut, name, random, 3, false, false, true);
        for (std::string name : {"shift_fwd", "bug3_div", "lduse_fwd"})
            run(dut, name, image(std::string(argv[1]) + "/" + name + ".bin"), 3, true, false, true);
        dut.final();
        return 0;
    }
    const auto div3 = reg(3, 1, 2, 4, 1);
    const Code init{addi(1, 0, 100), addi(2, 0, 3), div3};
    Code window = init;
    window.insert(window.end(), {addi(4, 3, 1), addi(3, 0, 77), addi(0, 3, 2),
                                 reg(5, 4, 3, 0), addi(6, 0, 99)});
    for (int n = 0; n < 16; ++n) {
        window.push_back(div3);
        for (int j = 0; j < 6; ++j) window.push_back(addi(1, 1, 1));
    }
    window.push_back(ebreak);
    run(dut, "window", window, 3, false, inject);
    check(!inject, "negative control escaped");

    auto probe = [&](const char *name, Code body, int cause = 3) {
        Code code = init;
        code.insert(code.end(), body.begin(), body.end());
        code.insert(code.end(), {ebreak, 0x00103023}); // younger store must not escape
        run(dut, name, code, cause);
    };
    // DIV keeps the BEQ off the head while a younger ADDI overwrites x3.
    // After recovery both the ALU and the divisor must see 33, not 1.
    probe("redirect", {0x00318663, addi(3, 0, 1), 0x00103023,
                       addi(4, 3, 2), reg(6, 1, 3, 4, 1)});
    probe("flush_mdu", {addi(5, 0, 44), 0x0080036f, div3, reg(4, 5, 2, 6, 1), addi(7, 6, 0)});
    // AUIPC, JALR (+13 clears bit 0), then a backwards BNE loop and a FENCE.
    probe("control", {0x00000297, 0x00d28367, 0x00103023, addi(2, 2, -1), 0xfe011ee3, 0x0ff0000f});
    probe("bad_target", {0x002000ef}, 0);
    probe("illegal", {0xffffffff}, 2);
    probe("reserved_m", {reg(6, 1, 2, 1, 1, true)}, 2);
    probe("reserved_load", {0x00107083}, 2);
    probe("fence_i", {0x0000100f}, 2);
    probe("misaligned_ld", {0x00103083}, 4);
    probe("misaligned_sd", {0x001030a3}, 6);
    probe("ld_error", {0x08003083}, 5);
    probe("sd_error", {0x08103023}, 7);
    probe("ecall", {0x00000073}, 11);
    const Code random = random_code();
    run(dut, "random", random);
    run(dut, "random_nowait", random);
    run(dut, "random_stress", random);
    for (std::string name : {"shift_fwd", "bug3_div", "lduse_fwd"})
        run(dut, name, image(std::string(argv[1]) + "/" + name + ".bin"), 3, true);
    dut.final();
    return 0;
} catch (const std::exception &error) {
    fprintf(stderr, "[FAIL] %s\n", error.what());
    return 1;
}
