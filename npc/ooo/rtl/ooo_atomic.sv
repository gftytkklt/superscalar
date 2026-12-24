// Single hart, no other RAM writers. The head slot owns the data port and
// keeps both operands stable through completion, including both AMO phases.
// All aq/rl encodings use the same serialized path in this memory-only domain.
module ooo_atomic #(
    parameter integer PLATFORM = 0
) (
    input  wire        clk, rst, active, store_done,
    input  wire [31:0] insn,
    input  wire [63:0] addr, rhs, rdata,
    input  wire        ready, error,
    output wire        request, write, done, pre_fault, match_lr,
    output wire [63:0] wdata, result,
    output wire [3:0]  cause
);
    localparam [4:0] ADD = 0, SWAP = 1, LR = 2, SC = 3, XOR_OP = 4,
                     OR_OP = 8, AND_OP = 12, MIN = 16, MAX = 20, MINU = 24, MAXU = 28;
    wire [4:0] op = insn[31:27];
    wire word_op = insn[14:12] == 3'b010;
    wire lr = op == LR;
    wire sc = op == SC;
    wire amo = !lr && !sc;
    wire valid_op = (lr && insn[24:20] == 0) || sc || op == ADD || op == SWAP ||
                    op == XOR_OP || op == OR_OP || op == AND_OP ||
                    op == MIN || op == MAX || op == MINU || op == MAXU;
    wire illegal = !valid_op || !(word_op || insn[14:12] == 3'b011);
    wire misaligned = word_op ? |addr[1:0] : |addr[2:0];
    wire ram;
    ooo_ram_map #(.PLATFORM(PLATFORM)) region (
        .addr(addr), .allowed(ram), .flash(), .executable(), .uart()
    );

    reg reserved, reserved_word, write_phase;
    reg [63:0] reserved_addr, old_value;
    assign match_lr = reserved && reserved_addr == addr && reserved_word == word_op;
    // Preflight even a failing SC and the read half of a read-modify-write.
    assign pre_fault = illegal || misaligned;
    wire permitted = !pre_fault && ram;
    assign request = active && permitted && (!sc || match_lr);
    assign write = request && (sc || write_phase);
    wire transfer = request && ready;
    wire read_modify = transfer && amo && !write && !error;
    assign done = active && (!request || (ready && !read_modify));
    assign cause = illegal ? 4'd2 : misaligned ? (lr ? 4'd4 : 4'd6) :
                   (!ram || (transfer && error)) ? (lr ? 4'd5 : 4'd7) : 4'd0;

    wire [63:0] loaded = word_op ? {{32{rdata[31]}}, rdata[31:0]} : rdata;
    assign result = lr ? loaded : sc ? {63'b0, !match_lr} : old_value;
    // Sign-extending both W operands preserves their relative order for
    // unsigned comparisons too. Only the low word is written back to RAM.
    wire [63:0] operand = word_op ? {{32{rhs[31]}}, rhs[31:0]} : rhs;
    wire less = op[3] ? old_value < operand : $signed(old_value) < $signed(operand);
    reg [63:0] updated;
    always @* begin
        case (op)
            ADD:    updated = old_value + operand;
            XOR_OP: updated = old_value ^ operand;
            AND_OP: updated = old_value & operand;
            OR_OP:  updated = old_value | operand;
            MIN, MINU: updated = less ? old_value : operand;
            MAX, MAXU: updated = less ? operand : old_value;
            default: updated = operand; // SWAP or SC
        endcase
    end
    assign wdata = word_op ? {32'b0, updated[31:0]} : updated;

    always @(posedge clk) begin
        if (rst) begin
            reserved <= 0;
            write_phase <= 0;
        end else begin
            if (read_modify) begin
                old_value <= loaded;
                write_phase <= 1;
            end else if (done) write_phase <= 0;

            if (transfer && lr && !error) begin
                reserved <= 1;
                reserved_addr <= addr;
                reserved_word <= word_op;
            end else if (store_done || (done && cause == 0 && !lr)) begin
                reserved <= 0;
            end
        end
    end
endmodule
