// Run from the directory populated by exec_vectors.py.
module exec_tb;
    localparam integer EXEC_CASES = 9610, MDU_CASES = 3250;
    reg clk = 0, rst = 1, start = 0;
    reg [31:0] insn;
    reg [63:0] src1, src2;
    wire [63:0] exec_result, target, addr, result;
    wire redirect, trap, busy, done;
    wire [3:0] cause;

    ooo_execute execute (.pc(64'h30000000), .result(exec_result), .*);
    ooo_mdu mdu (.*);

    task step;
        begin
            #1 clk = 1;
            #1 clk = 0;
            #1;
        end
    endtask

    task check_execute;
        integer fd, count, fields;
        reg check_value, check_addr, exp_trap, exp_redirect;
        reg [3:0] exp_cause;
        reg [63:0] value, exp_addr, exp_target;
        begin
            fd = $fopen("ex.vec", "r");
            if (!fd) $fatal(1, "cannot open ex.vec");
            count = 0;
            while (!$feof(fd)) begin
                count = count + 1;
                fields = $fscanf(fd, "%h %h %h %h %h %h %h %h %h %h %h\n",
                    insn, src1, src2, check_value, value, exp_trap, exp_cause,
                    exp_redirect, exp_target, check_addr, exp_addr);
                if (fields != 11 || ^{insn, src1, src2, check_value, value, exp_trap,
                        exp_cause, exp_redirect, exp_target, check_addr, exp_addr} === 1'bx)
                    $fatal(1, "malformed ex.vec row %0d", count);
                #1;
                if ((check_value && exec_result !== value) ||
                    trap !== exp_trap || (exp_trap && cause !== exp_cause) ||
                    redirect !== exp_redirect || (exp_redirect && target !== exp_target) ||
                    (check_addr && addr !== exp_addr)) begin
                    $display("actual   result=%h trap=%b cause=%d redirect=%b target=%h addr=%h",
                             exec_result, trap, cause, redirect, target, addr);
                    $display("expected result=%h trap=%b cause=%d redirect=%b target=%h addr=%h",
                             value, exp_trap, exp_cause, exp_redirect, exp_target, exp_addr);
                    $fatal(1, "ex.vec row %0d insn=%h src1=%h src2=%h", count, insn, src1, src2);
                end
            end
            $fclose(fd);
            if (count != EXEC_CASES) $fatal(1, "ex.vec has %0d rows, expected %0d", count, EXEC_CASES);
        end
    endtask

    task check_mdu;
        integer fd, count, fields, cycles;
        reg [31:0] op;
        reg [63:0] a, b, value;
        begin
            fd = $fopen("m.vec", "r");
            if (!fd) $fatal(1, "cannot open m.vec");
            count = 0;
            while (!$feof(fd)) begin
                count = count + 1;
                fields = $fscanf(fd, "%h %h %h %h\n", op, a, b, value);
                if (fields != 4 || ^{op, a, b, value} === 1'bx)
                    $fatal(1, "malformed m.vec row %0d", count);
                if ({busy, done} !== 2'b00) $fatal(1, "MDU not idle before row %0d", count);
                insn = op;
                src1 = a;
                src2 = b;
                // Periodically squash a live request, then immediately retry.
                if ((count - 1) % 13 == 0) begin
                    start = 1;
                    step();
                    start = 0;
                    rst = 1;
                    step();
                    rst = 0;
                    if ({busy, done} !== 2'b00) $fatal(1, "MDU reset failed at row %0d", count);
                end
                start = 1;
                step();
                start = 0;
                // Count rising edges *after* acceptance. While busy the MDU
                // must ignore both changes on the operands and new starts.
                cycles = 0;
                while (done === 1'b0 && cycles < 70) begin
                    if (busy !== 1'b1) $fatal(1, "MDU dropped request at row %0d", count);
                    src1 = {$random, $random};
                    src2 = {$random, $random};
                    insn = $random;
                    start = cycles % 3 == 1;
                    step();
                    start = 0;
                    cycles = cycles + 1;
                end
                if ({busy, done} !== 2'b11 || result !== value)
                    $fatal(1, "m.vec row %0d op=%h a=%h b=%h cycles=%0d result=%h expected=%h",
                           count, op, a, b, cycles, result, value);
                if (op[14] && cycles != 64)
                    $fatal(1, "m.vec row %0d division took %0d cycles, expected 64", count, cycles);
                step();
            end
            $fclose(fd);
            if (count != MDU_CASES) $fatal(1, "m.vec has %0d rows, expected %0d", count, MDU_CASES);
            if ({busy, done} !== 2'b00) $fatal(1, "MDU not idle after last completion");
        end
    endtask

    initial begin
        step();
        rst = 0;
        check_execute();
        check_mdu();
        $display("PASS execute=%0d mdu=%0d div/rem latency=64", EXEC_CASES, MDU_CASES);
        $finish;
    end
endmodule
