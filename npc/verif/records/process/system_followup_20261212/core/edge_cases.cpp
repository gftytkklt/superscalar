// Reuse the archived AXI host and 22 existing cases unchanged.
#define main prior_cases
#include "../../system_repairs_20261212/core/core_edges.cpp"
#undef main

static U load(U d, U reg, U offset, U size) {
    return (offset << 20) | (reg << 15) | (size << 12) | (d << 7) | 3;
}

static bool test_mepc(Vysyx_22040750& d, int lag, unsigned low) {
    Image m = blank();
    m[0] = addi(6, 0, 0x100 + low);
    m[1] = csr(0, 0x341, 6, 1); // write and read by EX/MEM/WB bypass, then CSR array
    m[2] = csr(8, 0x341, 0);
    m[3] = csr(9, 0x341, 0);
    m[4] = csr(18, 0x341, 0);
    m[8] = csr(19, 0x341, 3, 6); // CSRRSI attempts to set both low bits
    m[9] = csr(20, 0x341, 0);
    m[10] = ebreak;
    Run r = run(d,m,lag,2);
    bool ok=r.end==1 && r.cause==3 && r.csr_writes==2 && r.x8==256 &&
            r.x9==256 && r.epc==256 && r.mcause==256 && r.count==256;
    printf("%s mepc low=%u lag=%d reads=%lx/%lx/%lx/%lx/%lx writes=%d\n",
           ok?"PASS":"FAIL", low, lag, r.x8, r.x9, r.epc, r.mcause, r.count,r.csr_writes);
    return ok;
}

static bool test_mret(Vysyx_22040750& d, int lag, unsigned low) {
    Image m = blank();
    m[0]=0x317; // auipc x6,0
    m[1]=addi(6,6,32+low);
    m[2]=csr(0,0x341,6,1);
    m[3]=0x30200073;
    m[4]=addi(9,0,1); // must be skipped
    m[8]=addi(8,0,1);
    m[9]=ebreak;
    Run r=run(d,m,lag,8);
    bool ok=r.end==1 && r.cause==3 && r.x8==1 && r.x9==0 && r.visits==1;
    printf("%s mret low=%u lag=%d targetVisits=%d x8=%lx x9=%lx\n",ok?"PASS":"FAIL",low,lag,r.visits,r.x8,r.x9);
    return ok;
}

static bool test_cmp(Vysyx_22040750& d, int lag) {
    Image m=blank();
    m[0]=0x02004337; // lui x6,0x2004 (mtimecmp)
    m[1]=addi(7,0,0x137);
    m[2]=store(6,7,0,2);
    m[3]=addi(7,0,-2);
    m[4]=store(6,7,4,2);
    m[5]=load(8,6,4,6); // LWU
    m[6]=load(9,6,4,2); // LW
    m[7]=load(18,6,0,3);
    m[8]=addi(7,0,0x5a);
    m[9]=store(6,7,5,0);
    m[10]=store(6,7,2,1);
    m[11]=load(19,6,0,3);
    m[12]=load(20,6,0,6);
    m[13]=ebreak;
    Run r=run(d,m,lag,5);
    bool ok=r.end==1 && r.cause==3 && r.ar==5 && r.responses==5 &&
        r.x8==0xfffffffe && r.x9==~Q{1} && r.epc==0xfffffffe00000137ULL &&
        r.mcause==0xffff5afe005a0137ULL && r.count==0x005a0137;
    printf("%s mtimecmp lag=%d AR/R=%d/%d data=%lx/%lx/%lx/%lx/%lx\n",
           ok?"PASS":"FAIL",lag,r.ar,r.responses,r.x8,r.x9,r.epc,r.mcause,r.count);
    return ok;
}

static bool test_time(Vysyx_22040750& d, int lag) {
    Image m=blank();
    m[0]=0x0200c337; // mtime = x6 - 8
    m[1]=addi(7,0,0x321);
    m[2]=store(6,7,0xffc,2);
    m[3]=load(8,6,-4,6);
    m[4]=load(9,6,-8,3);
    m[5]=addi(7,0,-1);
    m[6]=store(6,7,0xff8,2); // force carry into high half
    m[7]=load(18,6,-4,6);
    m[8]=load(19,6,-8,3);
    m[9]=ebreak;
    Run r=run(d,m,lag,3);
    bool ok=r.end==1 && r.cause==3 && r.ar==4 && r.responses==4 && r.x8==0x321 &&
            (r.x9>>32)==0x321 && r.epc==0x322 && (r.mcause>>32)==0x322;
    printf("%s mtime lag=%d AR/R=%d/%d high=%lx full=%lx after-carry=%lx/%lx\n",
           ok?"PASS":"FAIL",lag,r.ar,r.responses,r.x8,r.x9,r.epc,r.mcause);
    return ok;
}

int main(int argc, char** argv) {
    if (argc==1 || (argc==2 && !strcmp(argv[1],"--probe-clint"))) return prior_cases(argc,argv);
    if (argc!=2 || strcmp(argv[1],"--new")) return 64;
    Verilated::commandArgs(argc,argv);
    Verilated::threadContextp()->threads(1);
    Vysyx_22040750 d;
    int fails=0;
    for (int lag: {0,2}) {
        fails+=!test_cmp(d,lag);
        fails+=!test_time(d,lag);
        for(unsigned low=0;low<4;low++){
            fails+=!test_mepc(d,lag,low);
            fails+=!test_mret(d,lag,low);
        }
    }
    d.final();
    return fails!=0;
}
