// Drop-in CPU-side adapter for ysyx_22040750_cache. Each port accepts one
// request at a time. The cache retains responsibility for all AXI traffic.
module ooo_cache_core #(
    parameter integer ROB_DEPTH = 8,
    parameter integer PRIVILEGED = 1
) (
    input  wire        I_sys_clk, I_rst, I_mtip,
    input  wire [31:0] I_inst,
    input  wire        I_inst_valid, I_pc_ready, I_mem_ready,
    output wire [31:0] O_pc,
    output wire        O_pc_valid,
    output wire [31:0] O_mem_addr,
    output wire        O_mem_rd_en, O_mem_wen,
    input  wire [63:0] I_mem_rd_data,
    input  wire        I_mem_rd_data_valid, I_mem_wr_data_valid,
    output wire [63:0] O_mem_wr_data,
    output wire [7:0]  O_mem_wr_strb, O_mem_rd_strb,
    output wire        O_inst_fencei, O_mem_fencei
);
    // No writable executable pages in the current Flash-only frontend.
    assign O_inst_fencei = 1'b0;
    assign O_mem_fencei = 1'b0;

    wire [63:0] imem_addr, dmem_addr, dmem_wdata, dmem_rdata;
    wire [31:0] imem_data;
    wire imem_valid, imem_ready, imem_flush, imem_error;
    wire dmem_valid, dmem_ready, dmem_write, dmem_error;
    wire [1:0] dmem_size;
    ooo_core #(.ROB_DEPTH(ROB_DEPTH), .PRIVILEGED(PRIVILEGED)) core (
        .clk(I_sys_clk), .rst(I_rst), .mtip(I_mtip),
        .imem_addr(imem_addr), .imem_ready(imem_ready), .imem_flush(imem_flush),
        .imem_valid(imem_valid), .imem_error(imem_error), .imem_data(imem_data),
        .dmem_valid(dmem_valid), .dmem_write(dmem_write), .dmem_size(dmem_size),
        .dmem_addr(dmem_addr), .dmem_wdata(dmem_wdata), .dmem_ready(dmem_ready),
        .dmem_error(dmem_error), .dmem_rdata(dmem_rdata),
        .retire_valid(), .retire_pc(), .retire_data(), .retire_insn(), .retire_rd(),
        .trap_valid(), .trap_cause(), .trap_pc(), .trap_tval(), .trap_target(),
        .trap_irq(), .trap_to_s(), .priv_mode(),
`ifdef VERILATOR
        .kill_mdu(),
`endif
        .complete_valid(), .complete_pc()
    );

    // Check the entire address before narrowing to the cache pins. All
    // regions end on eight-byte boundaries and the core rejects misalignment,
    // so a legal first byte implies that the entire access fits.
    function automatic in_flash(input [63:0] addr);
        in_flash = addr >= 64'h3000_0000 && addr < 64'h3100_0000;
    endfunction
    wire ram;
    ooo_ram_map data_region (.addr(dmem_addr), .allowed(ram));
    wire d_allowed = ram || (in_flash(dmem_addr) && !dmem_write);

    // I-cache responses are pulses. Hold a return while the ROB is full.
    // Drain an accepted wrong-path request even when the new PC is identical.
    localparam [1:0] IDLE = 0, WAIT_INST = 1, HOLD = 2, DROP = 3;
    reg [1:0] fetch_state;
    reg [31:0] held_inst;
    wire fetch_idle = !I_rst && !imem_flush && fetch_state == IDLE;
    assign O_pc = imem_addr[31:0];
    assign O_pc_valid = fetch_idle && in_flash(imem_addr);
    assign imem_error = fetch_idle && !in_flash(imem_addr);
    assign imem_valid = imem_error || (fetch_state == WAIT_INST && I_inst_valid) ||
                        fetch_state == HOLD;
    assign imem_data = fetch_state == HOLD ? held_inst : I_inst;

    always @(posedge I_sys_clk) begin
        if (I_rst)
            fetch_state <= IDLE;
        else case (fetch_state)
            IDLE: if (O_pc_valid && I_pc_ready) fetch_state <= WAIT_INST;
            WAIT_INST: begin
                if (imem_flush)
                    fetch_state <= I_inst_valid ? IDLE : DROP;
                else if (I_inst_valid) begin
                    fetch_state <= imem_ready ? IDLE : HOLD;
                    held_inst <= I_inst;
                end
            end
            HOLD: if (imem_flush || imem_ready) fetch_state <= IDLE;
            DROP: if (I_inst_valid) fetch_state <= IDLE;
        endcase
    end

    // A D request belongs to the irrevocable ROB head. Its address, data
    // and direction stay stable until the matching CPU response, including
    // WR_HIT where no external AXI B is required. Never reissue on that edge.
    reg d_pending;
    wire d_accept = dmem_valid && d_allowed && !d_pending && I_mem_ready;
    wire d_response = d_pending && (dmem_write ? I_mem_wr_data_valid : I_mem_rd_data_valid);
    assign O_mem_rd_en = d_accept && !dmem_write;
    assign O_mem_wen = d_accept && dmem_write;
    assign dmem_error = dmem_valid && !d_allowed;
    assign dmem_ready = d_response || dmem_error;
    always @(posedge I_sys_clk) begin
        if (I_rst) d_pending <= 0;
        else if (d_accept) d_pending <= 1;
        else if (d_response) d_pending <= 0;
    end

    // The legacy cache takes an unshifted read width, lane-positioned
    // writes, and returns the full 64-bit beat. The core uses low bits.
    wire [7:0] mask = dmem_size == 0 ? 8'h01 : dmem_size == 1 ? 8'h03 :
                      dmem_size == 2 ? 8'h0f : 8'hff;
    wire [2:0] lane = dmem_addr[2:0];
    assign O_mem_addr = dmem_addr[31:0];
    assign O_mem_rd_strb = mask;
    assign O_mem_wr_strb = mask << lane;
    assign O_mem_wr_data = dmem_wdata << {lane, 3'b0};
    assign dmem_rdata = I_mem_rd_data >> {lane, 3'b0};
endmodule
