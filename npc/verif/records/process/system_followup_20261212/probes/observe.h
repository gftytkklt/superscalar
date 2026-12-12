// Read-only observations, attached to a temporary copy of the official DIFF=1 host.
#include "VysyxSoCFull___024root.h"
#define ROOT(name) soc->rootp->ysyxSoCFull__DOT__asic__DOT__##name
#define CORE(name) ROOT(cpu__DOT__cpu__DOT__##name)
#define VGA(name) ROOT(lvga__DOT__mvga__DOT__##name)
static unsigned led=0, seg=0, tx=1, changes=0;
static int vga_cnt=0, vga_err=0, nframes=0;
static void observe() {
    if (soc->reset) return;
    if (!soc->clock) {  // Signals stable before the sampling edge.
        if (CORE(clint_e__DOT__ar_handshake))
            printf("\nOBS AR %08x\n", CORE(cache_araddr));
        if (CORE(clint_e__DOT__r_handshake)) printf("\nOBS R\n");
        return;
    }
    static bool captured=false;
    if (!captured && cpu_gpr[10]==0x9234567800000000ULL && cpu_gpr[11]==0x1122334455667788ULL) {
        printf("\nOBS LD %016lx %016lx\n",cpu_gpr[10],cpu_gpr[11]);
        captured=true;
    }
    if (tx!=soc->externalPins_uart_tx) {
        tx=soc->externalPins_uart_tx;
        if (++changes<=10) printf("\nOBS TX %lu %u\n",sim_time/2,tx);
    }
    if (led!=soc->externalPins_gpio_out || seg!=ROOT(lgpio__DOT__mgpio__DOT__seg_reg)) {
        led=soc->externalPins_gpio_out;
        seg=ROOT(lgpio__DOT__mgpio__DOT__seg_reg);
        printf("\nOBS G %04x %08x %02x%02x%02x%02x%02x%02x%02x%02x\n",led,seg,
               soc->externalPins_gpio_seg_7,soc->externalPins_gpio_seg_6,
               soc->externalPins_gpio_seg_5,soc->externalPins_gpio_seg_4,
               soc->externalPins_gpio_seg_3,soc->externalPins_gpio_seg_2,
               soc->externalPins_gpio_seg_1,soc->externalPins_gpio_seg_0);
    }
    // Compare every output pixel for whole raster frames. The first partial frame cannot pass.
    int x=VGA(h_cnt), y=VGA(v_cnt);
    if (x==0 && y==0) {
        if (vga_cnt==640*480 && !vga_err) nframes++;
        vga_cnt=0;
        vga_err=0;
    }
    if (soc->externalPins_vga_valid!=(x<640 && y<480)
       || soc->externalPins_vga_hsync!=(x>=640 && x<736)
       || soc->externalPins_vga_vsync!=(y>=480 && y<482)) vga_err++;
    if (soc->externalPins_vga_valid) {
        if (vga_cnt!=640*y+x || soc->externalPins_vga_r!=(x&255)
           ||soc->externalPins_vga_g!=(y&255)||soc->externalPins_vga_b!=(y&255)) vga_err++;
        vga_cnt++;
    }
}
static void conclude() {
    printf("\nOBS GPR %016lx %016lx WB %08x\n",cpu_gpr[10],cpu_gpr[11],*wb_pc);
    for (unsigned k=0;k<1024;k++) {
        if (k>=32 && (k<0x800/8||k>=0xd00/8)) continue;
        auto data=ROOT(axi4ram__DOT__mem_ext__DOT__Memory)[k];
        if (data) printf("OBS SRAM %04x %016lx\n",8*k,(uint64_t)data);
    }
    int bad=0;
    for(unsigned i=0;i<640*480;i++) {
        unsigned y=i/640,x=i%640;
        if (VGA(fb)[i]!=(((x&255)<<16)|((y&255)*257))) bad++;
    }
    printf("OBS VGA bad=%d frames=%d\n",bad,nframes);
}
