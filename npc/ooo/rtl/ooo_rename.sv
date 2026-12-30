// Speculative and committed maps point into one physical register file.
// Initially all architectural registers read p0. The extra DEPTH entries
// allow one new destination for every live ROB entry, even after 31 writes.
module ooo_rename #(
    parameter integer PHYS = 40,
    localparam P = $clog2(PHYS)
) (
    input wire clk, rst, flush,
    input wire push, push1,
    input wire [4:0] rs1, rs2, rd, rs11, rs21, rd1,
    output wire [P-1:0] a, b, dst, old, a1, b1, dst1, old1,
    output wire room, room1,
    output reg [PHYS-1:0] ready,
    input wire [P-1:0] x, y, x1, y1,
    output wire [63:0] src1, src2, src11, src21,
    input wire wb, wb1,
    input wire [P-1:0] tag, tag1,
    input wire [63:0] result, result1,
    input wire retire, retire1,
    input wire [4:0] arch, arch1,
    input wire [P-1:0] cur, prev, cur1, prev1,
    output wire [63:0] data, data1, arg0, arg1
);
    reg [P-1:0] spec [0:31], committed [0:31];
    reg [63:0] prf [0:PHYS-1];
    reg [PHYS-1:0] free_list, architectural;
    localparam [PHYS-1:0] ZERO = {{(PHYS-1){1'b0}},1'b1};

    function automatic [P-1:0] pick(input [PHYS-1:0] mask);
        begin
            pick = 0;
            for (integer i = PHYS-1; i > 0; i = i-1)
                if (mask[i]) pick = i[P-1:0];
        end
    endfunction
    wire [PHYS-1:0] second = free_list & (free_list - 1'b1);
    assign room = rd == 0 || |free_list;
    assign room1 = rd1 == 0 || (rd == 0 ? |free_list : |second);
    assign dst = rd == 0 ? 0 : pick(free_list);
    assign dst1 = rd1 == 0 ? 0 : rd == 0 ? pick(free_list) : pick(second);
    assign {a,b,old} = {spec[rs1],spec[rs2],spec[rd]};
    assign a1 = rs11 == rd ? dst : spec[rs11];
    assign b1 = rs21 == rd ? dst : spec[rs21];
    assign old1 = rd1 == rd ? dst : spec[rd1];

    assign src1 = x == 0 ? 0 : prf[x];
    assign src2 = y == 0 ? 0 : prf[y];
    assign src11 = x1 == 0 ? 0 : prf[x1];
    assign src21 = y1 == 0 ? 0 : prf[y1];
    assign data = cur == 0 ? 0 : prf[cur];
    assign data1 = cur1 == 0 ? 0 : prf[cur1];
    assign arg0 = committed[10] == 0 ? 0 : prf[committed[10]];
    assign arg1 = committed[11] == 0 ? 0 : prf[committed[11]];

    wire [PHYS-1:0] allocated = (push ? ZERO << dst : 0) | (push1 ? ZERO << dst1 : 0);
    wire [PHYS-1:0] released = (retire ? ZERO << prev : 0) | (retire1 ? ZERO << prev1 : 0);
    wire [PHYS-1:0] installed = (retire ? ZERO << cur : 0) | (retire1 ? ZERO << cur1 : 0);
    // On a double WAW the first new mapping is also the second old mapping.
    wire [PHYS-1:0] committed_next = ((architectural | installed) & ~released) | ZERO;
    always @(posedge clk) begin
        if (rst) begin
            ready <= ZERO;
            architectural <= ZERO;
            free_list <= ~ZERO;
            for (integer i = 0; i < 32; i = i+1) begin
                spec[i] <= 0;
                committed[i] <= 0;
            end
        end else begin
            architectural <= committed_next;
            if (retire) committed[arch] <= cur;
            if (retire1) committed[arch1] <= cur1;
            if (flush) begin
                // A mispredicted JALR keeps its just-committed link.
                free_list <= ~committed_next;
                ready <= committed_next;
                for (integer i = 0; i < 32; i = i+1)
                    spec[i] <= committed[i];
                if (retire) spec[arch] <= cur;
                if (retire1) spec[arch1] <= cur1;
            end else begin
                free_list <= (free_list | released) & ~(allocated | ZERO);
                if (push && rd != 0) begin
                    spec[rd] <= dst;
                    ready[dst] <= 0;
                end
                if (push1 && rd1 != 0) begin
                    spec[rd1] <= dst1;
                    ready[dst1] <= 0;
                end
                if (wb && tag != 0) begin
                    prf[tag] <= result;
                    ready[tag] <= 1;
                end
                if (wb1 && tag1 != 0) begin
                    prf[tag1] <= result1;
                    ready[tag1] <= 1;
                end
            end
        end
    end
`ifdef VERILATOR
    always @(posedge clk) if (!rst) begin
        assert (ready[0] && !free_list[0] && spec[0] == 0 && committed[0] == 0);
        assert (!(|(free_list & architectural)));
        if (push && |dst) assert (free_list[dst]);
        if (push1 && |dst1) assert (free_list[dst1] && dst != dst1);
        if (retire) assert (ready[cur] && committed[arch] == prev);
        if (retire1) assert (ready[cur1] && (arch1 == arch ? cur : committed[arch1]) == prev1);
        if (wb && |tag) assert (!free_list[tag] && !ready[tag]);
        if (wb1 && |tag1) assert (!free_list[tag1] && !ready[tag1] && (!wb || tag1 != tag));
    end
`endif
endmodule
