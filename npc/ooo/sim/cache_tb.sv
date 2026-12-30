// Exercise CPU-side cache handshakes directly, including returns without
// ready. The separate integration test supplies the actual cache and AXI.
module cache_tb #(parameter integer PIPE_FETCH = 1);
    localparam [31:0] BOOT = 32'h30000000, BREAK = 32'h00100073;
    reg clk = 0, rst = 1, pc_ready = 0, inst_valid = 0, mem_ready = 0;
    reg rd_valid = 0, wr_valid = 0, allow_request = 0;
    reg [31:0] inst;
    reg [63:0] rdata;
    wire [31:0] pc, addr;
    wire pc_valid, rd, wr;
    wire [63:0] wdata;
    wire [7:0] wmask, rmask;
    ooo_cache_core #(.ROB_DEPTH(2), .PRIVILEGED(0), .PIPE_FETCH(PIPE_FETCH), .WIDTH(1), .PREDICT(0)) dut (
        .I_sys_clk(clk), .I_rst(rst), .I_mtip(1'b0),
        .I_inst(inst), .I_inst1(32'b0), .I_inst_valid(inst_valid), .I_pc_ready(pc_ready),
        .O_pc(pc), .O_pc_valid(pc_valid), .I_mem_ready(mem_ready),
        .O_mem_addr(addr), .O_mem_rd_en(rd), .O_mem_wen(wr),
        .I_mem_rd_data(rdata), .I_mem_rd_data_valid(rd_valid),
        .I_mem_wr_data_valid(wr_valid), .O_mem_wr_data(wdata),
        .O_mem_wr_strb(wmask), .O_mem_rd_strb(rmask),
        .O_inst_fencei(), .O_mem_fencei()
    );

    integer cycles = 0, retired, faults = 0, cases = 0;
    reg [63:0] last_result;
    always @(posedge clk) begin
        cycles = cycles + 1;
        if (cycles > 1500) $fatal(1, "timeout in case %0d", cases + 1);
        if (rst)
            retired = 0;
        else begin
            if (pc_valid && (pc[31:24] !== 8'h30 || dut.core.imem_addr[63:32] !== 0))
                $fatal(1, "unauthorized I request");
            if ((rd || wr) && !(mem_ready && allow_request))
                $fatal(1, "unexpected D request");
            if (dut.core.imem_error && dut.core.imem_ready) faults = faults + 1;
            if (dut.core.retire_valid) begin
                retired = retired + 1;
                last_result = dut.core.retire_data;
            end
        end
    end

    task tick;
        begin
            #1 clk = 1;
            #1 clk = 0;
            #1;
        end
    endtask

    task restart;
        begin
            rst = 1;
            tick();
            rst = 0;
            #1;
        end
    endtask

    // Keep ready low until the requested PC is presented. A pending
    // redirect may cancel an unaccepted, sequential PC in the meantime.
    task request(input [31:0] expected_pc);
        begin
            while (!pc_valid || pc !== expected_pc) tick();
            pc_ready = 1;
            tick();
            pc_ready = 0;
        end
    endtask

    task respond(input [31:0] instruction);
        begin
            inst = instruction;
            inst_valid = 1;
            tick();
            inst_valid = 0;
            inst = 32'hffffffff;
            #1;
        end
    endtask

    task fetch(input [31:0] expected_pc, instruction);
        begin
            request(expected_pc);
            respond(instruction);
        end
    endtask

    task finish_case(input [3:0] cause, input [63:0] fault_pc,
                     input [31:0] instruction, input integer count);
        begin
            mem_ready = 1; // Illegal addresses must not leak a request even when ready.
            while (!dut.core.trap_valid) tick();
            if (dut.core.trap_cause !== cause || dut.core.trap_pc !== fault_pc ||
                dut.core.retire_insn !== instruction || retired != count || dut.core.retire_valid)
                $fatal(1, "case %0d pc=%h cause=%0d insn=%h retired=%0d",
                       cases + 1, dut.core.trap_pc, dut.core.trap_cause, dut.core.retire_insn, retired);
            repeat (3) begin
                tick();
                if (pc_valid || rd || wr || dut.core.trap_valid || dut.core.retire_valid)
                    $fatal(1, "activity after trap");
            end
            mem_ready = 0;
            cases = cases + 1;
        end
    endtask

    task transfer(input store, input [31:0] byte_addr, input [7:0] mask,
                  input [63:0] data);
        begin
            while (!dut.core.dmem_valid) tick();
            repeat (2) tick();
            allow_request = 1;
            mem_ready = 1;
            #1;
            if ({wr, rd} !== {store, !store} || addr !== byte_addr ||
                (store ? wmask : rmask) !== mask || (store && wdata !== data))
                $fatal(1, "bad D request addr=%h mask=%h data=%h", addr, store ? wmask : rmask, wdata);
            tick();
            allow_request = 0;
            // A pulse for the opposite direction must not complete this op.
            rd_valid = store;
            wr_valid = !store;
            repeat (3) begin
                #1;
                if (rd || wr || dut.core.dmem_ready || !dut.core.dmem_valid)
                    $fatal(1, "D request repeated or completed early");
                tick();
                rd_valid = 0;
                wr_valid = 0;
            end
            rdata = data;
            rd_valid = !store;
            wr_valid = store;
            #1;
            if (rd || wr || !dut.core.dmem_ready) $fatal(1, "D completion");
            tick();
            mem_ready = 0;
            rd_valid = 0;
            wr_valid = 0;
        end
    endtask

    initial begin
        // JAL +4 redirects to the same PC as a pending sequential request.
        // Poison the old response on the flush edge and again after a delay.
        for (integer delay = 0; delay <= 3; delay = delay + 3) begin
            restart();
            fetch(BOOT, 32'h0040006f);
            request(BOOT + 4);
            while (!dut.core.imem_flush) tick(); // bounded by the global timeout
            repeat (delay) begin
                tick();
                if (pc_valid) $fatal(1, "refetched before draining old response");
            end
            respond(32'hffffffff);
            fetch(BOOT + 4, BREAK);
            finish_case(3, BOOT + 4, BREAK, 1);
        end

        // A two-slot ROB fills behind DIV. The third return is a pulse.
        restart();
        fetch(BOOT, 32'h020041b3);     // div x3,x0,x0
        fetch(BOOT + 4, 32'h00500093); // addi x1,x0,5
        fetch(BOOT + 8, 32'h00608113); // addi x2,x1,6
        repeat (10) begin
            if (pc_valid || !dut.core.imem_valid || dut.core.imem_ready) $fatal(1, "lost held I data");
            tick();
        end
        fetch(BOOT + 12, BREAK);
        finish_case(3, BOOT + 12, BREAK, 3);
        if (last_result !== 11) $fatal(1, "held instruction changed");

        // The first invalid sequential PC after the final Flash word enters
        // the ROB. Only the taken jump can squash its pending access fault.
        restart();
        fetch(BOOT, 32'h310000b7);     // lui x1,0x31000
        fetch(BOOT + 4, 32'hffc08067); // jalr x0,-4(x1)
        fetch(32'h30fffffc, 32'hff808067); // jalr x0,-8(x1)
        fetch(32'h30fffff8, BREAK);
        finish_case(3, 32'h30fffff8, BREAK, 3);
        if (faults != 1) $fatal(1, "wrong-path fault not exercised");

        restart();
        fetch(BOOT, 32'h310000b7);
        fetch(BOOT + 4, 32'hffc08067);
        fetch(32'h30fffffc, 32'h00000013);
        finish_case(1, 32'h31000000, 0, 3);

        // A 64-bit alias must fault before the cache sees the low 32 bits.
        for (integer load = 0; load <= 1; load = load + 1) begin
            restart();
            fetch(BOOT, 32'h00100093);      // addi x1,x0,1
            fetch(BOOT + 4, 32'h02009093);  // slli x1,x1,32
            fetch(BOOT + 8, 32'h30000137);  // lui x2,0x30000
            fetch(BOOT + 12, 32'h002080b3); // add x1,x1,x2
            if (load) begin
                fetch(BOOT + 16, 32'h0000b203);
                finish_case(5, BOOT + 16, 32'h0000b203, 4);
            end else begin
                fetch(BOOT + 16, 32'h00008067);
                finish_case(1, 64'h130000000, 0, 5);
            end
        end

        restart();
        fetch(BOOT, 32'h300000b7);
        fetch(BOOT + 4, 32'h0000a023); // sw x0,0(x1) to Flash
        finish_case(7, BOOT + 4, 32'h0000a023, 1);

        restart();
        fetch(BOOT, 32'h0f0020b7);      // x1 = SRAM end, exclusive
        fetch(BOOT + 4, 32'hfff00113);  // x2 = -1
        fetch(BOOT + 8, 32'hfe208fa3);  // sb x2,-1(x1)
        transfer(1, 32'h0f001fff, 8'h80, 64'hff00000000000000);
        fetch(BOOT + 12, 32'hffe0d183);  // lhu x3,-2(x1)
        transfer(0, 32'h0f001ffe, 8'h03, 64'hdead000000000000);
        fetch(BOOT + 16, BREAK);
        finish_case(3, BOOT + 16, BREAK, 4);
        if (last_result !== 64'hdead) $fatal(1, "wrong load lane");

        restart();
        fetch(BOOT, 32'h402000b7);      // x1 = PSRAM end / 2
        fetch(BOOT + 4, 32'h00109093);  // slli x1,x1,1
        fetch(BOOT + 8, 32'hfff00113);
        fetch(BOOT + 12, 32'hfe20ae23); // sw x2,-4(x1)
        transfer(1, 32'h803ffffc, 8'hf0, 64'hffffffff00000000);
        fetch(BOOT + 16, 32'hffc0e283); // lwu x5,-4(x1)
        transfer(0, 32'h803ffffc, 8'h0f, 64'hffeeccaa12345678);
        fetch(BOOT + 20, 32'h0000a283); // lw x5,0(x1) outside PSRAM
        finish_case(5, BOOT + 20, 32'h0000a283, 5);
        if (last_result !== 64'hffeeccaa) $fatal(1, "wrong PSRAM load");

        restart();
        fetch(BOOT, 32'h310000b7);
        fetch(BOOT + 4, 32'hff80b103);  // ld x2,-8(x1) last Flash doubleword
        transfer(0, 32'h30fffff8, 8'hff, 64'h0123456789abcdef);
        fetch(BOOT + 8, BREAK);
        finish_case(3, BOOT + 8, BREAK, 2);
        if (last_result !== 64'h0123456789abcdef) $fatal(1, "wrong Flash load");
        if (cases != 11) $fatal(1, "missing bridge cases");
        $display("PASS cache bridge cases=%0d", cases);
        $finish;
    end
endmodule
