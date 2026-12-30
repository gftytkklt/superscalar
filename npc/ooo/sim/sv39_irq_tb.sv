// Flat single-hart memory. Hold each request for three wait cycles and
// assert MTIP during the fetch walk and the two AMOs' data walks.
module sv39_irq_tb;
    localparam [63:0] BOOT = 64'h30000000, ENTRY = 64'h70000080,
                      CODE = 64'h80000008, LEAF0 = 64'h80000010, LEAF1 = 64'h80000018,
                      DIRTY = 64'h200000c7, DATA = 64'h80010000;
    reg [31:0] rom [0:127];
    reg clk = 0, rst = 1, mtip = 0;
    reg [63:0] code_pte = 9, pte0 = 64'h20000007, pte1 = 64'h20000007, value = 0;
    integer stalled = 0, beats = 0, fetch_reads = 0;
    wire [63:0] imem_addr, dmem_addr, dmem_wdata, retire_pc, retire_data, complete_pc;
    wire [63:0] trap_pc, trap_target, trap_tval;
    wire [31:0] retire_insn;
    wire [4:0] retire_rd;
    wire [3:0] trap_cause;
    wire [1:0] dmem_size, priv_mode;
    wire imem_ready, imem_flush, dmem_valid, dmem_write, retire_valid, complete_valid;
    wire trap_valid, trap_irq, trap_to_s;
`ifdef VERILATOR
    wire kill_mdu;
`endif
    wire dmem_ready = stalled == 3;
    wire [63:0] dmem_rdata = !dmem_ready ? 64'hdeadbeef :
                             dmem_addr == CODE ? code_pte :
                             dmem_addr == LEAF0 ? pte0 :
                             dmem_addr == LEAF1 ? pte1 : value;
    ooo_core #(.ROB_DEPTH(4), .WIDTH(1), .PREDICT(0), .PRIVILEGED(1)) dut (
        .imem_valid1(1'b0), .imem_data1(32'b0), .imem_ready1(), .imem_next(),
        .retire_valid1(), .retire_pc1(), .retire_data1(), .retire_insn1(), .retire_rd1(),
        .fence_ready(1'b1), .fence_req(), .dmem_machine(),
        .imem_valid(1'b1), .imem_error(1'b0), .imem_bare(), .imem_data(rom[imem_addr[8:2]]),
        .dmem_error(1'b0), .*
    );

    always #5 clk = !clk;
    initial begin
        $readmemh("sv39_irq.hex", rom);
        repeat (3) @(negedge clk);
        rst = 0;
        repeat (2000) @(posedge clk);
        $fatal(1, "Sv39 IRQ watchdog");
    end

    task check_request(input wr, input [63:0] addr, input [63:0] data);
        if (dmem_write !== wr || dmem_addr !== addr || (wr && dmem_wdata !== data))
            $fatal(1, "beat=%0d addr=%h write=%b data=%h", beats, dmem_addr, dmem_write, dmem_wdata);
    endtask

    reg [128:0] held;
    wire [128:0] request = {dmem_addr, dmem_write, dmem_write ? dmem_wdata : 64'b0};
    always @(posedge clk) if (!rst) begin
        if (trap_valid && trap_irq) mtip <= 0;
        if (stalled != 0 && (dmem_valid !== 1 || request !== held))
            $fatal(1, "stalled transfer lost or changed");
        if (dmem_valid) begin
            if (priv_mode !== 1 || dmem_size !== 3) $fatal(1, "unexpected mode or width");
            held <= request;
            stalled <= dmem_ready ? 0 : stalled + 1;
            if (dmem_addr == CODE) begin
                if (dmem_write) begin
                    check_request(1, CODE, 'h49);
                    if (code_pte !== 9 || fetch_reads != 1) $fatal(1, "unexpected fetch A update");
                    if (dmem_ready) code_pte <= dmem_wdata;
                end else begin
                    if (fetch_reads == 0 && stalled == 0) mtip <= 1;
                    if (dmem_ready) fetch_reads <= fetch_reads + 1;
                end
            end else begin
                // Each AMO updates its own PTE before the read/write pair.
                // The signature store reuses an already dirty leaf.
                case (beats)
                    0, 8: check_request(0, LEAF0, 0);
                    1: check_request(1, LEAF0, DIRTY);
                    2, 6: check_request(0, DATA, 0);
                    3: check_request(1, DATA, 7);
                    4: check_request(0, LEAF1, 0);
                    5: check_request(1, LEAF1, DIRTY);
                    7: check_request(1, DATA, 14);
                    9: check_request(1, DATA+8, 'h600d);
                    default: $fatal(1, "extra transfer");
                endcase
                if (stalled == 0 && (beats == 0 || beats == 5)) mtip <= 1;
                if (dmem_ready) begin
                    beats <= beats + 1;
                    if (beats == 1) pte0 <= dmem_wdata;
                    if (beats == 5) pte1 <= dmem_wdata;
                    if (beats == 3 || beats == 7) value <= dmem_wdata;
                end
            end
        end
    end

    // All success-path branches fall through. The first interrupt must
    // preempt dispatch. The others must wait until each AMO has retired.
    integer irqs = 0, returns = 0, amos = 0;
    reg [63:0] next_pc = BOOT, resume = ENTRY;
    reg [1:0] mode = 3;
    always @(posedge clk) if (!rst) begin
        if (imem_ready && (imem_addr[63:9] !== BOOT[63:9] ||
                           (priv_mode == 1 && irqs == 0)))
            $fatal(1, "unexpected fetch %h", imem_addr);
        if (retire_valid) begin
            if (retire_pc !== next_pc || priv_mode !== mode || retire_insn !== rom[next_pc[8:2]])
                $fatal(1, "unexpected retirement %h expected=%h mode=%d", retire_pc, next_pc, priv_mode);
            next_pc <= next_pc + 4;
            if (retire_insn == 32'h30200073) begin
                if (returns != irqs || mode != 3) $fatal(1, "unexpected MRET");
                returns <= returns + 1;
                next_pc <= resume;
                mode <= 1;
            end
            if (retire_insn[6:0] == 7'h2f) begin
                if (!mtip || irqs != amos + 1 || beats != 4*irqs ||
                    retire_rd !== 5'd11 + amos[4:0] || retire_data !== 7*amos)
                    $fatal(1, "premature or duplicate AMO retirement");
                amos <= amos + 1;
            end
        end
        if (trap_valid) begin
            if (retire_valid || dmem_valid || priv_mode !== 1 || mode != 1 || trap_to_s !== 0 ||
                trap_pc !== next_pc || trap_target !== BOOT + 'h100)
                $fatal(1, "unexpected trap at %h expected=%h mode=%d dmem=%b retire=%b",
                       trap_pc, next_pc, priv_mode, dmem_valid, retire_valid);
            if (irqs < 3) begin
                if (!mtip || trap_irq !== 1 || trap_cause !== 7 || trap_tval !== 0 ||
                    trap_pc !== ENTRY + 4*irqs || amos != irqs || beats != 4*irqs ||
                    code_pte !== 'h49 || returns != irqs + 1)
                    $fatal(1, "imprecise MTIP %0d at %h", irqs, trap_pc);
                resume <= trap_pc;
                next_pc <= trap_target;
                mode <= 3;
                irqs <= irqs + 1;
            end else begin
                if (trap_irq !== 0 || trap_cause !== 3 || trap_pc !== ENTRY + 'h24 || trap_tval !== trap_pc ||
                    beats != 10 || value !== 14 || returns != 4 || amos != 2 || fetch_reads != 11)
                    $fatal(1, "incomplete Sv39 IRQ test");
                $display("PASS Sv39 IRQ MTIP=3 fetch-PTE=11 AMO=2 A/D-writes=3 xRET=4");
                $finish;
            end
        end
    end
endmodule
