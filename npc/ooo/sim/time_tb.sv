// Read both CSRs around CLINT increments and after a second reset.
module time_tb;
    reg clk = 0, rst = 1;
    reg [63:0] timer = 0;
    reg [31:0] insn;
    wire [63:0] result;
    wire fault;
    ooo_priv dut (
        .clk(clk), .rst(rst), .mtip(1'b0), .retired(1'b0), .retired1(1'b0), .sys_commit(1'b0),
`ifdef OOO_EXTERNAL_TIME
        .platform_time(timer),
`endif
        .insn(insn), .rs1(64'b0), .trap_valid(1'b0), .trap_irq(1'b0),
        .trap_cause(4'b0), .trap_pc(64'b0), .trap_tval(64'b0),
        .result(result), .sys_fault(fault)
    );

    task automatic check(input [63:0] cycles);
        begin
            insn = 32'hc0002573; // rdcycle a0
            #1;
            if (fault || result !== cycles) $fatal(1, "cycle %d != %d", result, cycles);
            insn = 32'hc0102573; // rdtime a0
            #1;
`ifdef OOO_EXTERNAL_TIME
            if (fault || result !== timer) $fatal(1, "time %d != %d", result, timer);
`else
            if (fault || result !== cycles) $fatal(1, "time %d != %d", result, cycles);
`endif
        end
    endtask

    initial begin
        for (integer i = 0; i <= 1001; i = i + 1) begin
            rst = i == 0;
            timer = i / 500;
            #1 clk = 1;
            #1 clk = 0;
            check(i);
        end
        timer = 64'h0123456789abcdef;
        check(1001);
        rst = 1;
        timer = 0;
        #1 clk = 1;
        #1 clk = 0;
        check(0);
        $display("PASS cycle/time CSR reads, 500-cycle boundaries and reset");
        $finish;
    end
endmodule
