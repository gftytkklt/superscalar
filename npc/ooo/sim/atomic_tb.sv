// Exercise the flat core port directly. The cache cannot inject independent
// CPU-side errors at the read and write phases of the same instruction.
module atomic_tb;
    localparam [63:0] BOOT = 64'h30000000, RAM = 64'h80000000;
    localparam [63:0] OLD = 64'h12345678fffffffd;
    // amoadd.d x3,x2,(x1), lr.d x3,(x1), sc.d x3,x2,(x1)
    localparam [31:0] ADD = 32'h0020b1af, LR = 32'h1000b1af, SC = 32'h1820b1af;
    reg [31:0] rom [0:7];
    reg clk = 0, rst = 1;
    wire [63:0] imem_addr, dmem_addr, dmem_wdata, retire_pc, retire_data, trap_pc, complete_pc;
    wire [31:0] retire_insn;
    wire [4:0] retire_rd;
    wire [3:0] trap_cause;
    wire [1:0] dmem_size;
    wire imem_ready, imem_flush, dmem_valid, dmem_write, retire_valid, trap_valid, complete_valid;
    integer stalled, transfers, error_beat, retired, cases = 0;
    reg saw_wrong_path, finished;
    wire dmem_ready = stalled == 3;
    wire dmem_error = dmem_ready && transfers + 1 == error_beat;
    // A stalled reader and the subsequent writer must ignore unrelated data.
    wire [63:0] dmem_rdata = dmem_ready && !dmem_write ? OLD : ~OLD;
    ooo_core #(.ROB_DEPTH(4), .WIDTH(1), .PREDICT(0), .PRIVILEGED(0)) dut (
        .imem_valid1(1'b0), .imem_data1(32'b0), .imem_ready1(), .imem_next(),
        .retire_valid1(), .retire_pc1(), .retire_data1(), .retire_insn1(), .retire_rd1(),
        .fence_ready(1'b1), .fence_req(), .dmem_machine(),
        .mtip(1'b0), .trap_irq(), .trap_to_s(), .trap_tval(), .trap_target(), .priv_mode(),
        .imem_valid(1'b1), .imem_error(1'b0), .imem_bare(), .imem_data(rom[imem_addr[4:2]]), .*
    );

    always @(posedge clk) begin
        if (rst) begin
            stalled <= 0;
            transfers <= 0;
        end else if (dmem_valid) begin
            stalled <= dmem_ready ? 0 : stalled + 1;
            if (dmem_ready) transfers <= transfers + 1;
        end
    end

    task tick;
        begin
            #1 clk = 1;
            #1 clk = 0;
            #1;
        end
    endtask

    task run(input [31:0] op, input integer beats, input [3:0] cause);
        reg [63:0] result;
        integer cycles;
        begin
            cases = cases + 1;
            rom[3] = op;
            result = op == SC ? 1 : OLD;
            error_beat = cause == 3 ? 0 : beats;
            retired = 0;
            saw_wrong_path = 0;
            finished = 0;
            rst = 1;
            tick();
            rst = 0;
            #1;
            for (cycles = 0; cycles < 100 && !finished; cycles = cycles + 1) begin
                if (imem_ready && imem_addr == BOOT + 20) saw_wrong_path = 1;
                if (dmem_valid) begin
                    if (transfers >= beats || dmem_addr !== RAM || dmem_size !== 3 ||
                        dmem_write !== (transfers == 1) ||
                        (dmem_write && dmem_wdata !== OLD + 7))
                        $fatal(1, "case %0d bad request after %0d transfers", cases, transfers);
                end else if (stalled != 0)
                    $fatal(1, "case %0d dropped request", cases);
                if (complete_valid && complete_pc == BOOT + 12 &&
                    transfers + (dmem_valid && dmem_ready) != beats)
                    $fatal(1, "case %0d early completion", cases);
                if (retire_valid) begin
                    if (trap_valid || retired >= 6 ||
                        retire_pc !== BOOT + 4 * (retired == 5 ? 6 : retired) ||
                        retire_insn !== rom[retire_pc[4:2]])
                        $fatal(1, "case %0d unexpected retirement %h", cases, retire_pc);
                    if (retired == 3 && (error_beat != 0 || transfers != beats ||
                                         retire_rd !== 3 || retire_data !== result))
                        $fatal(1, "case %0d bad atomic retirement", cases);
                    if (retired == 5 && (retire_rd !== 4 || retire_data !== result + 1))
                        $fatal(1, "case %0d bad dependent result", cases);
                    retired = retired + 1;
                    // Reset directly after a successful LR, before any trap.
                    if (op == LR && retired == 4) finished = 1;
                end
                if (trap_valid) begin
                    if (trap_cause !== cause || transfers != beats ||
                        trap_pc !== BOOT + (error_beat ? 12 : 28) ||
                        retired != (error_beat ? 3 : 6) || (!error_beat && !saw_wrong_path))
                        $fatal(1, "case %0d unexpected trap %h cause=%d", cases, trap_pc, trap_cause);
                    finished = 1;
                end
                tick();
            end
            if (!finished) $fatal(1, "case %0d timeout", cases);
            if (op != LR || error_beat != 0) repeat (3) begin
                if (dmem_valid || retire_valid || trap_valid)
                    $fatal(1, "case %0d activity after trap", cases);
                tick();
            end
        end
    endtask

    initial begin
        rom[0] = 32'h00100093; // li x1,1
        rom[1] = 32'h01f09093; // slli x1,x1,31
        rom[2] = 32'h00700113; // li x2,7
        rom[4] = 32'h0080006f; // j +8
        rom[5] = ADD;          // wrong-path atomic
        rom[6] = 32'h00118213; // addi x4,x3,1
        rom[7] = 32'h00100073; // ebreak
        run(ADD, 2, 3);
        run(ADD, 1, 7);
        run(ADD, 2, 7);
        run(LR, 1, 5);
        run(LR, 1, 3);
        run(SC, 0, 3);
        $display("PASS atomic port cases=%0d", cases);
        $finish;
    end
endmodule
