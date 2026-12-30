// Cycle-exact cases that cannot rely on the timing of cache refills.
module wide_tb;
    localparam [63:0] BOOT = 64'h30000000;
    localparam [31:0] DIV = 32'h020041b3, BREAK = 32'h00100073;
    reg clk = 0, rst = 1, mtip = 0;
    reg [31:0] rom [0:63];
    wire [63:0] addr;
    wire [5:0] idx = addr[7:2];
    integer scenario, retired, cycles = 0;
    integer divide_age;
    reg exhausted, collision, prepared_load, prepared_store, prepared_lr, queue_full;
    // In case 2 hold the next bundle until both ALUs will need the same
    // writeback edge as the divider. No internal state is overridden.
    wire supply = scenario != 2 || idx != 1 || divide_age == 62;
    ooo_core #(.PLATFORM(1)) dut (
        .clk(clk), .rst(rst), .mtip(mtip),
        .imem_addr(addr), .imem_valid(supply), .imem_error(1'b0), .imem_data(rom[idx]),
        .imem_valid1(supply && !(scenario == 2 && idx == 0)), .imem_data1(rom[idx+1'b1]),
        .fence_ready(1'b1), .dmem_ready(1'b1), .dmem_error(1'b0), .dmem_rdata(64'b0)
    );

    function automatic [31:0] li(input integer rd, value);
        li = (value << 20) | (rd << 7) | 32'h13;
    endfunction

    task automatic restart(input integer which);
        begin
            rst = 1;
            mtip = 0;
            scenario = which;
            for (integer i = 0; i < 64; i = i+1) rom[i] = BREAK;
            @(posedge clk);
            @(negedge clk);
            rst = 0;
        end
    endtask

    task automatic check_retire(input [63:0] pc, input [4:0] rd, input [63:0] value);
        reg [31:0] op;
        begin
            op = rom[retired];
            if (pc !== BOOT + 4*retired)
                $fatal(1, "case %0d retirement %0d pc=%h", scenario, retired, pc);
            if (op == DIV && (value !== ~64'd0 || rd !== 3))
                $fatal(1, "bad division result");
            if (op[6:0] == 7'h13 && (rd !== op[11:7] || value !== {52'b0,op[31:20]}))
                $fatal(1, "bad ADDI result at %h", pc);
            retired = retired + 1;
        end
    endtask

    always #5 clk = !clk;
    always @(posedge clk) begin
        if (rst || dut.start) divide_age <= 0;
        else if (dut.mdu_busy) divide_age <= divide_age + 1;
    end
    always @(posedge clk) begin
        cycles = cycles + 1;
        if (cycles > 500) $fatal(1, "timeout case %0d", scenario);
        if (rst) begin
            retired = 0;
            exhausted = 0;
            collision = 0;
            prepared_load = 0;
            prepared_store = 0;
            prepared_lr = 0;
            queue_full = 0;
        end else begin
            if (dut.dmem_valid) $fatal(1, "escaped a speculative or interrupted access");
            if (dut.retire_valid) check_retire(dut.retire_pc, dut.retire_rd, dut.retire_data);
            if (dut.retire_valid1) begin
                if (!dut.retire_valid) $fatal(1, "missing first lane");
                check_retire(dut.retire_pc1, dut.retire_rd1, dut.retire_data1);
            end
            if (dut.rename.free_list == 0) begin
                if (dut.imem_ready || !(&dut.live)) $fatal(1, "allocation at capacity");
                exhausted = 1;
            end
            if (dut.mdu_done && dut.executing1 && dut.executing) begin
                if (dut.advance || dut.complete1 || !dut.complete_valid || dut.wb != dut.mdu_tag)
                    $fatal(1, "write port collision");
                collision = 1;
            end
            if (dut.prepare && dut.agu_load) prepared_load = 1;
            if (dut.prepare && dut.ex_inst[6:0] == 7'h23) prepared_store = 1;
            if (dut.prepare && dut.ex_inst[6:0] == 7'h2f) prepared_lr = 1;
            if (scenario >= 5 && (dut.sq_full || dut.lq_full)) begin
                if (dut.imem_ready) $fatal(1, "accepted fifth memory operation");
                queue_full = 1;
            end
        end
    end

    initial begin
        // All 31 writable architectural registers mapped, eight new writers
        // held behind division. At least one more writer needs the freed tag.
        restart(1);
        for (integer i = 0; i < 31; i = i+1) rom[i] = li(i+1, i+1);
        rom[31] = DIV;
        for (integer i = 32; i < 48; i = i+1) rom[i] = li(1, i);
        wait (dut.trap_valid); #1;
        if (!exhausted || retired != 48 || dut.trap_cause !== 3)
            $fatal(1, "free list not exhausted/recovered");
        $display("PASS PRF full, WAW and wrap retired=%0d", retired);

        restart(2);
        rom[0] = DIV;
        rom[1] = li(4, 41);
        rom[2] = li(5, 42);
        wait (dut.trap_valid); #1;
        if (!collision || retired != 3 || dut.trap_cause !== 3)
            $fatal(1, "missing ALU/MDU collision or lost writeback");
        $display("PASS two ALUs held on MDU writeback retired=%0d", retired);

        restart(3);
        rom[0] = li(1, 128);
        rom[1] = 32'h30409073; // csrw mie,x1
        rom[2] = 32'h30046073; // csrsi mstatus,8
        rom[3] = li(10, 17);
        rom[4] = li(11, 18);
        rom[5] = 32'h00a03023; // sd a0,0(zero)
        wait (dut.retire_valid1 && dut.retire_pc == BOOT+12);
        @(posedge clk); #1;
        mtip = 1;
        #1;
        if (!dut.trap_irq || dut.trap_pc !== BOOT+20 || dut.trap_cause !== 7 ||
            retired != 5 || dut.with_priv.priv.instret !== 5 || dut.dmem_valid)
            $fatal(1, "IRQ boundary");
        @(posedge clk); #1;
        if (dut.arg0 !== 17 || dut.arg1 !== 18 || dut.with_priv.priv.mepc !== BOOT+20)
            $fatal(1, "IRQ did not preserve the committed pair");
        $display("PASS MTIP after pair mepc=%h instret=%0d", dut.with_priv.priv.mepc, retired);

        // Let both queues prepare device operations behind an older branch.
        // It must squash the UART read, timer write and atomic reservation.
        restart(4);
        rom[0] = 32'h100000b7; // lui x1,0x10000
        rom[1] = 32'h02004137; // lui x2,0x2004
        rom[2] = 32'h0f000337; // lui x6,0xf000
        rom[3] = DIV;
        rom[4] = 32'h00318863; // beq x3,x3,+16
        rom[5] = 32'h00008203; // lb x4,0(x1)
        rom[6] = 32'h00313023; // sd x3,0(x2)
        rom[7] = 32'h100332af; // lr.d x5,(x6) in valid SRAM
        wait (dut.trap_valid); #1;
        if (!prepared_load || !prepared_store || !prepared_lr || retired != 5 ||
            dut.trap_pc !== BOOT+32 || dut.trap_cause !== 3 || dut.atomic_unit.reserved)
            $fatal(1, "wrong-path memory coverage");
        $display("PASS wrong-path device operations suppressed");
        // The fifth memory operation cannot enter a four-entry FIFO.
        // Flush both full and backpressured state at the older branch.
        for (integer n = 5; n <= 6; n = n+1) begin
            restart(n);
            rom[0] = DIV;
            rom[1] = 32'h00318c63; // beq x3,x3,+24
            for (integer i = 2; i < 7; i = i+1)
                rom[i] = n == 5 ? 32'h00003203 : 32'h00403023;
            wait (dut.trap_valid); #1;
            if (!queue_full || retired != 2 || dut.trap_pc !== BOOT+28 ||
                dut.trap_cause !== 3 || dut.lq_full || dut.sq_full)
                $fatal(1, "LSQ capacity/recovery");
        end
        $display("PASS LQ and SQ full, backpressure and flush");
        $finish;
    end
endmodule
