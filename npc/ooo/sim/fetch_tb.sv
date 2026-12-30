// Exercise the single-word bridge with a one-cycle I-cache hit or a delayed
// pulse. The legacy bridge must run the same programs with separate requests.
module fetch_tb #(parameter integer PIPE_FETCH = 1);
    localparam [31:0] BOOT = 32'h30000000, BREAK = 32'h00100073, DIV = 32'h020041b3;
    localparam integer STRIDE = PIPE_FETCH ? 1 : 2;
    reg clk = 0, rst = 1, pc_ready = 0, inst_valid = 0, rd_valid = 0;
    reg [31:0] inst = 0;
    wire [31:0] pc, addr;
    wire pc_valid, rd, wr, i_fence, d_fence;
    ooo_cache_core #(.ROB_DEPTH(8), .PLATFORM(1), .PIPE_FETCH(PIPE_FETCH), .WIDTH(1), .PREDICT(0)) dut (
        .I_sys_clk(clk), .I_rst(rst), .I_mtip(1'b0),
        .I_inst(inst), .I_inst1(32'b0), .I_inst_valid(inst_valid), .I_pc_ready(pc_ready),
        .O_pc(pc), .O_pc_valid(pc_valid), .I_mem_ready(1'b1),
        .O_mem_addr(addr), .O_mem_rd_en(rd), .O_mem_wen(wr),
        .I_mem_rd_data(64'h59), // identity 1 GiB leaf, V|X|U|A
        .I_mem_rd_data_valid(rd_valid), .I_mem_wr_data_valid(1'b0),
        .O_mem_wr_data(), .O_mem_wr_strb(), .O_mem_rd_strb(),
        .O_inst_fencei(i_fence), .O_mem_fencei(d_fence)
    );

    function automatic [31:0] addi(input integer n);
        addi = (n << 20) | 32'h93; // addi x1,x0,n
    endfunction

    integer cycles = 0, cases = 0, retired, last_cycle, walks, fences;
    reg pending, stream = 0;
    reg [63:0] last_result;
    always @(posedge clk) begin
        cycles = cycles + 1;
        if (cycles > 1000) $fatal(1, "timeout in fetch case %0d", cases + 1);
        if (rst) begin
            pending = 0;
            retired = 0;
            walks = 0;
            fences = 0;
        end else begin
            if (inst_valid && !pending) $fatal(1, "unmatched return");
            if (pc_valid && (dut.core.imem_flush || (pending && !inst_valid)))
                $fatal(1, "offered PC during flush or before response");
            if (inst_valid) pending = 0;
            if (pc_ready && pc_valid) pending = 1;
            if (i_fence !== d_fence || (i_fence && (pc_valid || pending || inst_valid)))
                $fatal(1, "fence before drain");
            if (i_fence) fences = fences + 1;
            if (wr || (rd && (!dut.core.walk_request || addr !== 32'h80000000)))
                $fatal(1, "unexpected data request");
            if (rd) walks = walks + 1;
            if (dut.core.retire_valid) begin
                if (stream && (dut.core.retire_pc !== BOOT + 4*retired ||
                               dut.core.retire_insn !== addi(retired+1) ||
                               dut.core.retire_rd !== 1 || dut.core.retire_data !== retired+1 ||
                               (retired && cycles - last_cycle != STRIDE)))
                    $fatal(1, "bad stream retirement %0d at cycle %0d", retired, cycles);
                last_cycle = cycles;
                last_result = dut.core.retire_data;
                retired = retired + 1;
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

    task request(input [31:0] expected_pc);
        begin
            while (!pc_valid || pc !== expected_pc) tick();
            pc_ready = 1;
            tick();
            pc_ready = 0;
        end
    endtask

    task restart;
        begin
            rst = 1;
            tick();
            rst = 0;
            #1;
            request(BOOT);
        end
    endtask

    // Complete one response with ready high. A zero next PC forbids
    // overlap even on the new bridge. The held case has no second pulse.
    task reply(input [31:0] word, next_pc, input held);
        begin
            pc_ready = 1;
            inst_valid = !held;
            inst = word;
            #1;
            if (pc_valid !== (PIPE_FETCH && next_pc != 0) || (pc_valid && pc !== next_pc))
                $fatal(1, "case %0d unexpected overlap valid=%b pc=%h next=%h",
                       cases + 1, pc_valid, pc, next_pc);
            tick();
            pc_ready = 0;
            inst_valid = 0;
            inst = 32'hffffffff;
            #1;
            if (!PIPE_FETCH && next_pc != 0) request(next_pc);
        end
    endtask

    task pulse(input [31:0] word);
        begin
            inst = word;
            inst_valid = 1;
            tick();
            inst_valid = 0;
            inst = 32'hffffffff;
            #1;
        end
    endtask

    task finish_case(input [31:0] expected_pc, input integer count, result);
        begin
            pulse(BREAK);
            while (!dut.core.trap_valid) tick();
            if (pending || dut.core.trap_pc !== expected_pc || dut.core.trap_cause !== 3 ||
                dut.core.retire_insn !== BREAK || retired != count || last_result !== result)
                $fatal(1, "case %0d pc=%h retired=%0d result=%h", cases+1,
                       dut.core.trap_pc, retired, last_result);
            cases = cases + 1;
        end
    endtask

    // Set up translation using real instructions, waiting for CSR redirects.
    task setup_word(input [31:0] word, input integer index);
        begin
            if (index) request(BOOT + 4*index);
            pulse(word);
            while (retired == index) tick();
        end
    endtask

    task translated_request(input [31:0] expected_pc);
        begin
            while (!rd) begin
                if (pc_valid) $fatal(1, "fetch bypassed translation");
                tick();
            end
            tick();
            rd_valid = 1;
            tick();
            rd_valid = 0;
            request(expected_pc);
        end
    endtask

    initial begin
        // Three ROB wraps. Check every accepted address and retirement gap.
        restart();
        stream = 1;
        for (integer n = 1; n <= 24; n = n + 1)
            reply(addi(n), BOOT + 4*n, 0);
        finish_case(BOOT + 96, 24, 24);
        stream = 0;

        // No return for three cycles, then the next request is backpressured.
        restart();
        pc_ready = 1;
        repeat (3) tick();
        pc_ready = 0;
        pulse(addi(1));
        repeat (3) begin
            if (!pc_valid || pc !== BOOT + 4) $fatal(1, "lost stalled PC");
            tick();
        end
        request(BOOT + 4);
        reply(addi(2), BOOT + 8, 0);
        finish_case(BOOT + 8, 2, 2);

        // The ninth word arrives while the ROB is full behind DIV.
        restart();
        reply(DIV, BOOT + 4, 0);
        for (integer n = 2; n <= 8; n = n + 1)
            reply(addi(n), BOOT + 4*n, 0);
        if (dut.core.imem_ready) $fatal(1, "ROB did not fill");
        reply(addi(9), 0, 0);
        while (!dut.core.imem_ready) begin
            if (pc_valid || !dut.core.imem_valid) $fatal(1, "lost held word");
            tick();
        end
        reply(32'hffffffff, BOOT + 36, 1);
        finish_case(BOOT + 36, 9, 9);

        // JAL +4 targets the very PC already requested on the return.
        // Neither an on-flush nor a delayed poisoned word may be reused.
        for (integer delay = 0; delay <= 3; delay = delay + 3) begin
            restart();
            reply(32'h0040006f, BOOT + 4, 0);
            while (!dut.core.imem_flush) tick();
            repeat (delay) tick();
            reply(32'hffffffff, 0, 0);
            request(BOOT + 4);
            reply(addi(7), BOOT + 8, 0);
            finish_case(BOOT + 8, 2, 7);
        end

        // Last two words in one page, then a fresh request in the next.
        restart();
        pulse(32'h7f90006f); // jal x0,+0xff8
        request(BOOT + 'hff8);
        reply(addi(3), BOOT + 'hffc, 0);
        reply(addi(4), 0, 0);
        request(BOOT + 'h1000);
        reply(addi(5), BOOT + 'h1004, 0);
        finish_case(BOOT + 'h1004, 4, 5);

        // DIV keeps FENCE.I off the head until both bridges accept PC+8.
        restart();
        reply(DIV, BOOT + 4, 0);
        reply(32'h0000100f, BOOT + 8, 0);
        pc_ready = 1;
        while (!dut.fence_req) tick();
        repeat (3) tick();
        reply(32'hffffffff, 0, 0);
        pc_ready = 1;
        #1;
        if (!i_fence) $fatal(1, "no fence after drain");
        tick();
        pc_ready = 0;
        repeat (3) tick();
        if (retired != 1) $fatal(1, "early fence retirement");
        pc_ready = 1;
        tick();
        pc_ready = 0;
        request(BOOT + 8);
        reply(addi(6), BOOT + 12, 0);
        finish_case(BOOT + 12, 3, 6);
        if (fences != 1) $fatal(1, "fence count");

        // Sv39 in U mode. Even consecutive words in the same leaf require
        // distinct walks. Never issue PC+4 on the first translated return.
        restart();
        setup_word(addi(1),     0);
        setup_word(32'h03f09093, 1); // slli x1,x1,63
        setup_word(32'h00080137, 2); // lui x2,0x80
        setup_word(32'h0020e0b3, 3); // or x1,x1,x2
        setup_word(32'h18009073, 4); // csrw satp,x1
        setup_word(32'h300010b7, 5); // lui x1,0x30001
        setup_word(32'h34109073, 6); // csrw mepc,x1
        setup_word(32'h30001073, 7); // csrw mstatus,x0
        setup_word(32'h30200073, 8); // mret
        translated_request(BOOT + 'h1000);
        reply(addi(8), 0, 0);
        translated_request(BOOT + 'h1004);
        finish_case(BOOT + 'h1004, 10, 8);
        if (walks != 2 || dut.core.priv_mode !== 0) $fatal(1, "Sv39 coverage");

        if (cases != 8) $fatal(1, "missing fetch cases");
        $display("PASS fetch bridge PIPE_FETCH=%0d cases=%0d stream=24 stride=%0d walks=%0d",
                 PIPE_FETCH, cases, STRIDE, walks);
        $finish;
    end
endmodule

// Paired cache returns. POISON must never issue a data request, even when
// the first word redirects to its neighbour or a late return is discarded.
module wide_fetch_tb;
    localparam [31:0] BOOT = 32'h30000000, BREAK = 32'h00100073,
                      POISON = 32'h00002023, DIV = 32'h020041b3;
    reg clk = 0, rst = 1, ready = 0, valid = 0;
    reg [31:0] lo, hi;
    wire [31:0] pc;
    wire offer, rd, wr, i_fence, d_fence;
    ooo_cache_core #(.ROB_DEPTH(8), .PRIVILEGED(0), .PLATFORM(1), .WIDTH(2)) dut (
        .I_sys_clk(clk), .I_rst(rst), .I_mtip(1'b0),
        .I_inst(lo), .I_inst1(hi), .I_inst_valid(valid), .I_pc_ready(ready),
        .O_pc(pc), .O_pc_valid(offer), .I_mem_ready(1'b1),
        .O_mem_addr(), .O_mem_rd_en(rd), .O_mem_wen(wr),
        .I_mem_rd_data(64'b0), .I_mem_rd_data_valid(1'b0), .I_mem_wr_data_valid(1'b0),
        .O_mem_wr_data(), .O_mem_wr_strb(), .O_mem_rd_strb(),
        .O_inst_fencei(i_fence), .O_mem_fencei(d_fence)
    );

    function automatic [31:0] addi(input integer n);
        addi = (n << 20) | 32'h93;
    endfunction

    integer cycles = 0, cases = 0, retired, held = 0, pairs = 0, fences = 0;
    reg [63:0] last_result;
    always @(posedge clk) begin
        cycles = cycles + 1;
        if (cycles > 600) $fatal(1, "wide timeout in case %0d", cases + 1);
        if (rst) retired = 0;
        else begin
            if (rd || wr || dut.dmem_valid) $fatal(1, "wrong-path side effect");
            if (i_fence !== d_fence || (i_fence && (valid || offer)))
                $fatal(1, "wide fence did not drain");
            if (i_fence) fences = fences + 1;
            if (dut.imem_valid1 && (!dut.imem_bare || dut.imem_addr[4:2] == 7))
                $fatal(1, "lane 1 crossed line");
            if (dut.core.retire_valid1 && !dut.core.retire_valid) $fatal(1, "retire hole");
            if (dut.core.retire_valid) begin
                retired = retired + 1 + dut.core.retire_valid1;
                last_result = dut.core.retire_valid1 ? dut.core.retire_data1 : dut.core.retire_data;
                if (dut.core.retire_valid1) pairs = pairs + 1;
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

    task request(input [31:0] expected);
        begin
            while (!offer) tick();
            if (pc !== expected) $fatal(1, "wide fetch %h expected %h", pc, expected);
            ready = 1;
            tick();
            ready = 0;
        end
    endtask

    task restart;
        begin
            rst = 1;
            tick();
            rst = 0;
            #1;
            request(BOOT);
        end
    endtask

    // Zero next means no overlap. Count zero injects a delayed, discarded
    // return. Replace both words immediately after each pulse, even on HOLD.
    task respond(input [31:0] first, second, input integer count, input [31:0] next_pc);
        begin
            ready = 1;
            valid = 1;
            lo = first;
            hi = second;
            #1;
            while (count != 0 && !dut.imem_ready) begin
                if (offer || !dut.imem_valid || dut.imem_data !== first || dut.imem_data1 !== second)
                    $fatal(1, "lost held pair");
                tick();
                held = held + 1;
                valid = 0;
                lo = POISON;
                hi = POISON;
                #1;
            end
            if ((dut.imem_ready && dut.imem_valid) !== (count > 0) ||
                (dut.imem_ready1 && dut.imem_valid1) !== (count == 2) ||
                offer !== (next_pc != 0) || (offer && pc !== next_pc))
                $fatal(1, "wide case %0d at %h count=%0d next=%h observed %b %b %b %h",
                       cases+1, dut.imem_addr, count, next_pc, dut.imem_ready,
                       dut.imem_valid1 && dut.imem_ready1, offer, pc);
            tick();
            ready = 0;
            valid = 0;
            lo = POISON;
            hi = POISON;
            #1;
        end
    endtask

    task finish_case(input integer count, input [31:0] fault_pc);
        begin
            while (!dut.core.trap_valid) tick();
            if (dut.core.trap_cause !== 3 || dut.core.trap_pc !== fault_pc || retired != count)
                $fatal(1, "wide case %0d trap=%h retired=%0d", cases+1, dut.core.trap_pc, retired);
            cases = cases + 1;
        end
    endtask

    initial begin
        // JAL at slot 0 skips the poison. The last word in a line or page
        // cannot take a sibling. Slot 1 JAL targets the last word of a page.
        restart();
        respond(32'h01c0006f, POISON, 1, BOOT + 28);
        respond(addi(1), POISON, 1, BOOT + 32);
        respond(addi(2), 32'h7d90006f, 2, BOOT + 'hffc);
        respond(addi(3), POISON, 1, 0);
        request(BOOT + 'h1000);
        respond(addi(4), BREAK, 2, BOOT + 'h1008);
        finish_case(6, BOOT + 'h1004);
        if (last_result !== 4) $fatal(1, "lost page entry");

        // Indirect in either slot must not start a fall-through fill.
        // The second target is PC+4, requiring a fresh response.
        restart();
        respond(32'h300000b7, 32'h02008067, 2, 0);
        request(BOOT + 32);
        respond(32'h02408067, POISON, 1, 0);
        request(BOOT + 36);
        respond(addi(5), BREAK, 2, BOOT + 44);
        finish_case(4, BOOT + 40);

        // BNE x0,x0,-4 predicts taken. Hold both poisoned words across
        // recovery and return them after the redirect.
        restart();
        respond(addi(6), 32'hfe001ee3, 2, BOOT);
        while (!dut.imem_flush) tick();
        repeat (3) tick();
        respond(POISON, POISON, 0, 0);
        request(BOOT + 8);
        respond(addi(7), BREAK, 2, BOOT + 16);
        finish_case(3, BOOT + 12);

        // FENCE.I in slot 1 drains both stale words before invalidation.
        restart();
        respond(addi(1), 32'h0000100f, 2, BOOT + 8);
        while (!dut.fence_req) tick();
        repeat (3) tick();
        respond(POISON, POISON, 0, 0);
        ready = 1;
        tick();
        tick();
        ready = 0;
        request(BOOT + 8);
        respond(addi(8), BREAK, 2, BOOT + 16);
        finish_case(3, BOOT + 12);
        if (fences != 1 || last_result !== 8) $fatal(1, "wide fence replay");

        // DIV blocks retirement. The line end leaves an odd number of
        // free slots. Re-request the dropped suffix, then hold a full pair.
        restart();
        respond(32'h00c0006f, POISON, 1, BOOT + 12);
        respond(DIV, addi(1), 2, BOOT + 20);
        respond(addi(2), addi(3), 2, BOOT + 28);
        respond(addi(4), POISON, 1, BOOT + 32);
        respond(addi(5), addi(6), 2, BOOT + 40);
        respond(addi(7), POISON, 1, BOOT + 44);
        respond(addi(8), addi(9), 2, BOOT + 52);
        respond(addi(10), BREAK, 2, BOOT + 60);
        finish_case(12, BOOT + 56);
        if (!held || !pairs || last_result !== 10) $fatal(1, "missing wide coverage");
        $display("PASS wide fetch cases=%0d held=%0d dual_retire=%0d", cases, held, pairs);
        $finish;
    end
endmodule
