// Physical regions in the bare system. Check all 64 address bits before driving
// the cache. Both regions end on 8-byte boundaries, accesses are aligned.
module ooo_ram_map #(
    parameter integer PLATFORM = 0
) (
    input wire [63:0] addr,
    output wire allowed, flash, executable, uart
);
    // The firmware harness replaces the 4 MiB PSRAM with its own AXI RAM.
    localparam [63:0] RAM_END = PLATFORM != 0 ? 64'h8800_0000 : 64'h8040_0000;
    wire main_ram = addr >= 64'h8000_0000 && addr < RAM_END;
    wire sram  = addr >= 64'h0f00_0000 && addr < 64'h0f00_2000;
    assign allowed = main_ram || sram;
    assign flash = addr >= 64'h3000_0000 && addr < 64'h3100_0000;
    assign executable = flash || (PLATFORM != 0 && main_ram);
    assign uart = PLATFORM != 0 && addr[63:3] == (61'h1000_0000 >> 3);
endmodule
