// Flat RV64 port with three wait cycles on every transfer. Inject the same
// level interrupt in different phases of two consecutive AMOADD instructions.
module priv_irq_tb;
    localparam [63:0] BOOT = 64'h30000000, RAM = 64'h80000000;
    reg [31:0] rom [0:255];
    reg clk = 0, rst = 1, mtip = 0;
    reg [63:0] ram_value = 0;
    integer stalled = 0, beats = 0;
    wire [63:0] imem_addr, dmem_addr, dmem_wdata, retire_pc, retire_data, complete_pc;
    wire [63:0] trap_pc, trap_target, trap_tval;
    wire [31:0] retire_insn;
    wire [4:0] retire_rd;
    wire [3:0] trap_cause;
    wire [1:0] dmem_size, priv_mode;
    wire imem_ready, imem_flush, dmem_valid, dmem_write, retire_valid, complete_valid;
    wire trap_valid, trap_irq, trap_to_s;
    wire dmem_ready = stalled == 3;
    ooo_core #(.ROB_DEPTH(4), .WIDTH(1), .PREDICT(0), .PRIVILEGED(1)) dut (
        .imem_valid1(1'b0), .imem_data1(32'b0), .imem_ready1(), .imem_next(),
        .retire_valid1(), .retire_pc1(), .retire_data1(), .retire_insn1(), .retire_rd1(),
        .fence_ready(1'b1), .fence_req(), .dmem_machine(),
        .imem_valid(1'b1), .imem_error(1'b0), .imem_bare(), .imem_data(rom[imem_addr[9:2]]),
        .dmem_rdata(ram_value), .dmem_error(1'b0), .*
    );

    always #5 clk = !clk;
    initial begin
        $readmemh("priv_irq.hex", rom);
        repeat (3) @(negedge clk);
        rst = 0;
        repeat (2000) @(posedge clk);
        $fatal(1, "IRQ watchdog");
    end

    // Exactly two read/modify/write pairs, two LRs and a signature store.
    // Neither SC may write. Drop MTIP only at the observed entry edge.
    always @(posedge clk) if (!rst) begin
        if (trap_valid && trap_irq && trap_cause == 7) mtip <= 0;
        if (dmem_valid) begin
            if (beats > 6 || dmem_size !== 3 || dmem_addr !== (beats == 6 ? RAM+8 : RAM) ||
                dmem_write !== (beats == 1 || beats == 3 || beats == 6))
                $fatal(1, "bad request beat=%0d addr=%h write=%b", beats, dmem_addr, dmem_write);
            if (dmem_write && dmem_wdata !== (beats == 6 ? 64'h600d : ram_value + 7))
                $fatal(1, "bad write beat=%0d data=%h", beats, dmem_wdata);
            if (stalled == 0 && (beats == 0 || beats == 3)) mtip <= 1;
            if (dmem_ready) begin
                if (dmem_write && beats != 6) ram_value <= dmem_wdata;
                beats <= beats + 1;
                stalled <= 0;
            end else stalled <= stalled + 1;
        end else if (stalled != 0) $fatal(1, "dropped stalled request");
    end

    integer traps = 0, returns = 0, amos = 0, failed_sc = 0;
    reg [63:0] next_pc = BOOT;
    reg [1:0] next_mode = 3;
    reg expect_irq = 0;

    task check_trap(input irq, input [3:0] cause, input [63:0] epc,
                    input [63:0] target, input to_s);
        begin
            if (trap_irq !== irq || trap_cause !== cause || trap_pc !== BOOT + epc ||
                trap_target !== BOOT + target || trap_to_s !== to_s ||
                (irq && trap_tval !== 0) || priv_mode !== (traps >= 3 ? 1 : 3))
                $fatal(1, "trap %0d irq=%b cause=%d pc=%h target=%h mode=%d",
                       traps, trap_irq, trap_cause, trap_pc, trap_target, priv_mode);
            next_pc = trap_target;
            next_mode = to_s ? 1 : 3;
        end
    endtask

    always @(posedge clk) if (!rst) begin
        if (trap_valid) begin
            if (retire_valid || dmem_valid || next_pc != 0 || trap_irq !== expect_irq)
                $fatal(1, "trap out of order at %h", trap_pc);
            case (traps)
                0: check_trap(1, 7, 'h44, 'h21c, 0);
                1: check_trap(1, 7, 'h64, 'h21c, 0);
                2: check_trap(0, 11, 'h84, 'h200, 0);
                3: check_trap(1, 1, 'he4, 'h304, 1);
                4: begin
                    check_trap(0, 3, 'h108, 'h200, 0);
                    if (beats != 7 || ram_value !== 14 || amos != 2 || failed_sc != 2 ||
                        returns != 5) $fatal(1, "incomplete IRQ test");
                    $display("PASS priv IRQ MTIP=2 SSIP=1 AMO=2 SC-fail=2 xRET=5");
                    $finish;
                end
                default: $fatal(1, "extra trap");
            endcase
            traps = traps + 1;
            expect_irq = 0;
        end
        if (retire_valid) begin
            if (expect_irq || (next_pc != 0 && (retire_pc !== next_pc || priv_mode !== next_mode)))
                $fatal(1, "unexpected retirement %h expected=%h mode=%d", retire_pc, next_pc, priv_mode);
            next_pc = 0;
            if (retire_insn[6:0] == 7'h2f) case (retire_insn[31:27])
                0: begin
                    if (!mtip || traps != amos || beats != 2*amos + 2 || retire_data !== 7*amos)
                        $fatal(1, "premature or duplicate AMO retirement");
                    amos = amos + 1;
                    expect_irq = 1;
                end
                2: if (retire_data !== 14) $fatal(1, "unexpected LR value");
                3: begin
                    if (retire_data !== 1) $fatal(1, "reservation survived entry/return");
                    failed_sc = failed_sc + 1;
                end
                default: $fatal(1, "unexpected atomic");
            endcase
            if (retire_pc == BOOT + 'he0) expect_irq = 1; // SIE enabled
            if (retire_insn == 32'h30200073 || retire_insn == 32'h10200073) begin
                case (returns)
                    0: next_pc = BOOT + 'h44;
                    1: next_pc = BOOT + 'h64;
                    2: next_pc = BOOT + 'h88;
                    3: next_pc = BOOT + 'hd0;
                    4: next_pc = BOOT + 'he4;
                    default: $fatal(1, "extra xRET");
                endcase
                next_mode = returns >= 3 ? 1 : 3;
                returns = returns + 1;
            end
        end
    end
endmodule
