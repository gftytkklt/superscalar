// Independently allocated reservation stations. ROB age is modulo DEPTH.
// Lane 0 takes the oldest ready operation, lane 1 the oldest remaining
// simple integer operation. Deallocation is at issue, not retirement.
module ooo_iq #(
    parameter integer DEPTH = 8,
    parameter integer WIDTH = 2,
    parameter integer PHYS = 32 + DEPTH,
    localparam T = $clog2(DEPTH), P = $clog2(PHYS)
) (
    input wire clk, clear, enable, mdu_available,
    input wire [PHYS-1:0] ready,
    input wire [T-1:0] head, tail,
    input wire push, push1, control, control1, muldiv, muldiv1, memory, memory1,
    input wire [P-1:0] a, b, a1, b1,
    output wire issue, issue1,
    output wire [T-1:0] slot, slot1,
    output wire [P-1:0] x, y, x1, y1
);
    reg [DEPTH-1:0] valid, serial, mdu, simple;
    reg [T-1:0] rob [0:DEPTH-1];
    reg [P-1:0] src_a [0:DEPTH-1], src_b [0:DEPTH-1];
    wire [DEPTH-1:0] eligible, first, second, remaining;
    wire [T-1:0] age [0:DEPTH-1];
    for (genvar i = 0; i < DEPTH; i = i+1) begin : select_ready
        assign age[i] = rob[i] - head;
        assign eligible[i] = valid[i] && ready[src_a[i]] && ready[src_b[i]] &&
                             (!serial[i] || rob[i] == head) && (!mdu[i] || mdu_available);
        wire [DEPTH-1:0] older;
        for (genvar j = 0; j < DEPTH; j = j+1)
            assign older[j] = age[j] < age[i];
        assign first[i] = eligible[i] && !(|(eligible & older));
        assign second[i] = remaining[i] && !(|(remaining & older));
    end
    assign remaining = simple & eligible & ~first;
    function automatic [T-1:0] index_of(input [DEPTH-1:0] mask);
        begin
            index_of = 0;
            for (integer k = DEPTH-1; k >= 0; k = k-1)
                if (mask[k]) index_of = k[T-1:0];
        end
    endfunction
    wire [T-1:0] q = index_of(first), q1 = index_of(second);
    assign issue = enable && |first;
    assign issue1 = WIDTH == 2 && issue && |second;
    assign {slot, x, y} = {rob[q], src_a[q], src_b[q]};
    assign {slot1, x1, y1} = {rob[q1], src_a[q1], src_b[q1]};

    // At most one entry per live instruction, so ROB space implies IQ space.
    wire [T-1:0] w = index_of(~valid);
    wire [T-1:0] w1 = index_of(~valid & ~({{(DEPTH-1){1'b0}},1'b1} << w));
    always @(posedge clk) begin
        if (clear) valid <= 0;
        else begin
            if (issue) valid[q] <= 0;
            if (issue1) valid[q1] <= 0;
            if (push) begin
                valid[w] <= 1;
                rob[w] <= tail;
                src_a[w] <= a;
                src_b[w] <= b;
                serial[w] <= control;
                mdu[w] <= muldiv;
                simple[w] <= !(control || muldiv || memory);
            end
            if (push1) begin
                valid[w1] <= 1;
                rob[w1] <= tail + 1'b1;
                src_a[w1] <= a1;
                src_b[w1] <= b1;
                serial[w1] <= control1;
                mdu[w1] <= muldiv1;
                simple[w1] <= !(control1 || muldiv1 || memory1);
            end
        end
    end
`ifdef VERILATOR
    always @(posedge clk) if (!clear) begin
        if (push) assert (!valid[w]);
        if (push1) assert (push && w != w1 && !valid[w1]);
        if (issue1) assert (age[q] < age[q1] && simple[q1]);
    end
`endif
endmodule
