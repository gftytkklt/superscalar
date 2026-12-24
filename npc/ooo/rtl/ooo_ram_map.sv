// Physical regions in the bare system. Check all 64 address bits before driving
// the cache. Both regions end on 8-byte boundaries, accesses are aligned.
module ooo_ram_map (
    input wire [63:0] addr,
    output wire allowed, flash
);
    wire psram = addr >= 64'h8000_0000 && addr < 64'h8040_0000;
    wire sram  = addr >= 64'h0f00_0000 && addr < 64'h0f00_2000;
    assign allowed = psram || sram;
    assign flash = addr >= 64'h3000_0000 && addr < 64'h3100_0000;
endmodule
