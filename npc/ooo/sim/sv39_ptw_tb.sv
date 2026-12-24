// Exercise the physical PTW handshake independently of the cache's AXI
// failure policy. All three access types use root[1] with A/D initially clear.
module sv39_ptw_tb;
    localparam [63:0] PTE_ADDR = 64'h80000008;
    reg clk = 0, rst = 1, start = 0, consume = 0;
    reg ready = 0, error = 0, fetch, store, sc, match_lr;
    wire [63:0] va = fetch ? 64'h70000080 : 64'h40010000;
    wire [63:0] rdata = fetch ? 64'h9 : 64'h20000007;
    wire [63:0] pa, addr, wdata;
    wire [3:0] cause;
    wire busy, finished, request, write;
    integer leaks = 0;
    ooo_sv39 dut (.root_ppn(44'h80000), .atomic(sc), .user_mode(1'b0),
                  .sum(1'b0), .mxr(1'b0), .access_size(2'd3), .*);

    task tick;
        begin
            #5 clk = 1;
            #5 clk = 0;
        end
    endtask

    task begin_walk(input [3:0] access, input is_sc, input hit);
        begin
            fetch = access == 1;
            store = access == 7;
            sc = is_sc;
            match_lr = hit;
            start = 1;
            tick();
            start = 0;
            if ({busy, finished, request, write} !== 4'b1010 || addr !== PTE_ADDR)
                $fatal(1, "missing PTE read");
        end
    endtask

    task reach_update(input [63:0] expected);
        begin
            ready = 1;
            tick();
            ready = 0;
            tick();
            if ({busy, finished, request, write} !== 4'b1011 ||
                addr !== PTE_ADDR || wdata !== expected)
                $fatal(1, "PTE update %h expected %h", wdata, expected);
        end
    endtask

    task complete_walk(input [3:0] expected);
        begin
            error = expected != 0;
            ready = 1;
            tick();
            ready = 0;
            error = 0;
            if ({busy, finished, request, write} !== 4'b0100 || cause !== expected ||
                (sc && pa !== 64'h80010000))
                $fatal(1, "PTW cause=%d expected=%d pa=%h", cause, expected, pa);
            consume = 1;
            tick();
            consume = 0;
            if ({busy, finished, request, write} !== 0) $fatal(1, "stale result");
        end
    endtask

    task access_errors(input [3:0] access, input [63:0] expected);
        begin
            begin_walk(access, 0, 0);
            complete_walk(access);
            begin_walk(access, 0, 0);
            reach_update(expected);
            complete_walk(access);
        end
    endtask

    // A ready peer samples request at the reset edge, before state clears.
    task reset_walk(input updating);
        begin
            begin_walk(7, 0, 0);
            if (updating) reach_update('h200000c7);
            rst = 1;
            ready = 1;
            #1;
            if ({request, write} !== 2'b00) begin
                $display("reset leak update=%b request=%b write=%b addr=%h", updating, request, write, addr);
                leaks = leaks + 1;
            end
            tick();
            rst = 0;
            ready = 0;
            #1;
            if ({busy, finished, request, write, cause} !== 0) $fatal(1, "stale walk after reset");
        end
    endtask

    initial begin
        tick();
        rst = 0;
        reset_walk(0);
        reset_walk(1);
        if (leaks != 0) $fatal(1, "PTW transfers during reset: %0d", leaks);
        access_errors(1, 'h49);
        access_errors(5, 'h20000047);
        access_errors(7, 'h200000c7);
        begin_walk(7, 1, 0);
        reach_update('h20000047);
        complete_walk(0);
        begin_walk(7, 1, 1);
        reach_update('h200000c7);
        complete_walk(0);
        $display("PASS Sv39 PTW reset=2 access-errors=6 SC=2");
        $finish;
    end
endmodule
