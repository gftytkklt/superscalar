// Drop-in CPU-side adapter for ysyx_22040750_cache. Each port accepts one
// request at a time. The cache retains responsibility for all AXI traffic.
module ooo_cache_core #(
    parameter integer ROB_DEPTH = 8,
    parameter integer PRIVILEGED = 1,
    parameter integer PLATFORM = 0
) (
    input  wire        I_sys_clk, I_rst, I_mtip,
`ifdef OOO_EXTERNAL_TIME
    input  wire [63:0] platform_time,
`endif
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
    wire fence_req, fence_ready, dmem_machine;
    wire [63:0] imem_addr, dmem_addr, dmem_wdata, dmem_rdata;
    wire [31:0] imem_data;
    wire imem_valid, imem_ready, imem_flush, imem_error;
    wire dmem_valid, dmem_ready, dmem_write, dmem_error;
    wire [1:0] dmem_size;
    ooo_core #(.ROB_DEPTH(ROB_DEPTH), .PRIVILEGED(PRIVILEGED), .PLATFORM(PLATFORM)) core (
        .clk(I_sys_clk), .rst(I_rst), .mtip(I_mtip),
`ifdef OOO_EXTERNAL_TIME
        .platform_time(platform_time),
`endif
        .fence_ready(fence_ready), .fence_req(fence_req), .dmem_machine(dmem_machine),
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
    wire ram, data_flash, executable, uart;
    ooo_ram_map #(.PLATFORM(PLATFORM)) data_region (
        .addr(dmem_addr), .allowed(ram), .flash(data_flash), .executable(), .uart(uart)
    );
    ooo_ram_map #(.PLATFORM(PLATFORM)) code_region (
        .addr(imem_addr), .allowed(), .flash(), .executable(executable), .uart()
    );
    // Match only implemented CLINT registers, including 32-bit high halves.
    // mtime and the time CSR both count from reset and cannot be written.
    wire [63:0] beat = {dmem_addr[63:3], 3'b0};
    wire timer = PLATFORM != 0 && dmem_machine && dmem_size[1] &&
                 (beat == 64'h0200_4000 || (beat == 64'h0200_bff8 && !dmem_write));
    wire d_allowed = ram || (data_flash && !dmem_write) || timer || (uart && dmem_size == 0);

    // I-cache responses are pulses. Hold a return while the ROB is full.
    // Drain an accepted wrong-path request even when the new PC is identical.
    localparam [1:0] IDLE = 0, WAIT_INST = 1, HOLD = 2, DROP = 3;
    reg [1:0] fetch_state;
    reg [31:0] held_inst;
    wire fetch_idle = !I_rst && !imem_flush && fetch_state == IDLE;
    assign O_pc = imem_addr[31:0];
    assign O_pc_valid = fetch_idle && executable;
    assign imem_error = fetch_idle && !executable;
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

    // The ROB head or a translation walk owns the D port until completion.
    // Address, data and direction stay stable through the response, including
    // WR_HIT where no external AXI B is required. Never reissue on that edge.
    reg d_pending;
    // First drain any accepted I request. A late refill must not repopulate
    // an invalidated line. Both caches then sample exactly one fence pulse.
    // I-cache ready stays low until D-cache completes the last dirty write.
    reg fencing;
    wire ports_idle = fetch_state == IDLE && !d_pending && I_pc_ready && I_mem_ready;
    assign O_inst_fencei = fence_req && !fencing && ports_idle;
    assign O_mem_fencei = O_inst_fencei;
    assign fence_ready = fencing && ports_idle;
    always @(posedge I_sys_clk) begin
        if (I_rst || fence_ready) fencing <= 0;
        else if (O_inst_fencei) fencing <= 1;
    end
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
