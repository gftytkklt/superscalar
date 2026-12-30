// Separate in-order load and store queues. AMOs (including LR/SC) occupy
// the store queue for their entire transaction. The AGU may fill entries
// out of order. Only the FIFO entry matching the ROB head can access the
// walker or data port, so partial aliases never need speculative forwarding.
module ooo_lsq #(
    parameter integer DEPTH = 4,
    parameter integer T = 3,
    localparam Q = $clog2(DEPTH)
) (
    input wire clk, clear,
    input wire push,
    input wire [T-1:0] owner, head,
    output wire full,
    output wire [Q-1:0] alloc,
    input wire fill,
    input wire [Q-1:0] index,
    input wire [63:0] address, data,
    input wire [3:0] fault,
    input wire pop,
    output wire active,
    output wire [63:0] va, rhs,
    output wire [3:0] cause
);
    reg [Q-1:0] front, back;
    reg [DEPTH-1:0] live, prepared;
    reg [T-1:0] rob [0:DEPTH-1];
    reg [63:0] addr [0:DEPTH-1], value [0:DEPTH-1];
    reg [3:0] exception [0:DEPTH-1];
    assign alloc = back;
    assign full = live[back];
    assign active = live[front] && prepared[front] && rob[front] == head;
    assign va = addr[front];
    assign rhs = value[front];
    assign cause = exception[front];

    always @(posedge clk) begin
        if (clear) begin
            live <= 0;
            prepared <= 0;
            front <= 0;
            back <= 0;
        end else begin
            if (push) begin
                live[back] <= 1;
                rob[back] <= owner;
                prepared[back] <= 0;
                back <= back + 1'b1;
            end
            if (fill) begin
                prepared[index] <= 1;
                addr[index] <= address;
                value[index] <= data;
                exception[index] <= fault;
            end
            if (pop) begin
                live[front] <= 0;
                front <= front + 1'b1;
            end
        end
    end
`ifdef VERILATOR
    always @(posedge clk) if (!clear) begin
        if (push) assert (!full);
        if (fill) assert (live[index] && !prepared[index]);
        if (pop) assert (active);
    end
`endif
endmodule
