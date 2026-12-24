#pragma once
#include "Vp2_top.h"
#include "axi.h"
#include "svdpi.h"
#include <fstream>
#include <iostream>
#include <iterator>

extern "C" void set_gpr_ptr(const svOpenArrayHandle) {}
extern "C" void set_diff_ptr(unsigned char) {}
extern "C" void set_mmio_ptr(unsigned char) {}
extern "C" void set_wb_pc_ptr(const svOpenArrayHandle) {}
extern "C" void set_wb_inst_ptr(const svOpenArrayHandle) {}
extern "C" void sim_end() {} // Observe the terminal WB event directly.

static void observe(const Vp2_top &d, uint64_t cycle, std::ostream &trace, bool responses, bool priv) {
    if ((d.load_req && d.store_req) || (d.retire && d.trap))
        throw std::runtime_error("conflicting events");
    trace << std::hex;
    if (d.load_req || d.store_req) {
        unsigned lane = d.addr & 7;
        unsigned mask = d.mask;
        uint64_t data = 0;
        if (d.store_req) {
            mask >>= lane;
            if ((mask << lane) != d.mask) throw std::runtime_error("bad write lanes");
            for (unsigned i = 0; i + lane < 8; ++i)
                if (mask & (1u << i))
                    data |= (d.store_data >> (lane * 8)) & (0xffULL << (i * 8));
        }
        trace << cycle << (d.store_req ? (d.ptw ? " W " : " S ") : (d.ptw ? " P " : " L "))
              << "0 0 0 " << data
              << ' ' << d.addr << ' ' << mask << " 0\n";
    }
    if (responses && d.load_done)
        trace << cycle << (d.ptw ? " p " : " l ") << "0 0 0 " << d.load_data << " 0 0 0\n";
    if (responses && d.store_done)
        trace << cycle << (d.ptw ? " w " : " s ") << "0 0 0 0 0 0 0\n";
    if (d.retire) {
        trace << cycle << " R " << d.pc << ' ' << d.insn << ' ' << unsigned(d.rd)
              << ' ' << (d.rd ? d.result : 0) << " 0 0 0";
        if (priv) trace << ' ' << unsigned(d.priv_mode) << " 0 0";
        trace << '\n';
    }
    if (d.trap) {
        trace << cycle << " T " << d.pc << ' ' << d.insn << " 0 "
              << (priv ? d.tval : 0) << " 0 0 " << d.cause;
        if (priv) trace << ' ' << unsigned(d.priv_mode) << ' ' << unsigned(d.to_s)
                        << ' ' << d.trap_target;
        trace << '\n';
    }
}
