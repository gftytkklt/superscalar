// Combinational RV64 integer execution. Memory data and M results are
// returned separately. No instruction here changes architectural state.
module ooo_execute (
    input  wire [31:0] insn,
    input  wire [63:0] pc, src1, src2,
    output reg  [63:0] result,
    output wire [63:0] target, addr,
    output reg         redirect, trap,
    output reg  [3:0]  cause
);
    wire [6:0] opcode = insn[6:0];
    wire [2:0] f3 = insn[14:12];
    wire [6:0] f7 = insn[31:25];
    wire [63:0] imm_i = {{52{insn[31]}}, insn[31:20]};
    wire [63:0] imm_s = {{52{insn[31]}}, insn[31:25], insn[11:7]};
    wire [63:0] imm_b = {{51{insn[31]}}, insn[31], insn[7],
                          insn[30:25], insn[11:8], 1'b0};
    wire [63:0] imm_u = {{32{insn[31]}}, insn[31:12], 12'b0};
    wire [63:0] imm_j = {{43{insn[31]}}, insn[31], insn[19:12],
                          insn[20], insn[30:21], 1'b0};

    assign addr = src1 + (opcode == 7'h23 ? imm_s : imm_i);
    wire [63:0] pc_relative = pc + (opcode == 7'h6f ? imm_j :
                                    opcode == 7'h63 ? imm_b : imm_u);
    assign target = opcode == 7'h67 ? {addr[63:1], 1'b0} : pc_relative;
    wire [2:0] align_mask = (3'b001 << f3[1:0]) - 3'b001;

    // OP/OP-IMM and their W forms differ in bits 5 and 3. In RV64 shifts
    // bit 25 is part of the immediate, but in W shifts it must be zero.
    wire reg_op = opcode[5];
    wire word_op = opcode[3];
    wire [63:0] rhs = reg_op ? src2 : imm_i;
    wire [5:0] shamt = {rhs[5] && !word_op, rhs[4:0]};
    wire [63:0] shift_in = word_op ? {{32{insn[30] && src1[31]}}, src1[31:0]} : src1;
    wire signed [64:0] right_in = {insn[30] && shift_in[63], shift_in};
    wire signed [64:0] shifted = right_in >>> shamt;
    reg [63:0] alu;
    always @* begin
        case (f3)
            3'b000: alu = reg_op && insn[30] ? src1 - rhs : src1 + rhs;
            3'b001: alu = src1 << shamt;
            3'b010: alu = {63'b0, $signed(src1) < $signed(rhs)};
            3'b011: alu = {63'b0, src1 < rhs};
            3'b100: alu = src1 ^ rhs;
            3'b101: alu = shifted[63:0];
            3'b110: alu = src1 | rhs;
            3'b111: alu = src1 & rhs;
        endcase
    end

    wire shift = f3 == 3'b001 || f3 == 3'b101;
    wire valid_base = !word_op || f3 == 3'b000 || shift;
    wire valid_m = !word_op || f3 == 3'b000 || f3[2];
    wire valid_shift_imm = (!word_op || !insn[25]) &&
                           (insn[31:26] == 6'h00 ||
                            (f3 == 3'b101 && insn[31:26] == 6'h10));

    always @* begin
        result = 64'b0;
        redirect = 1'b0;
        trap = 1'b0;
        cause = 4'd2; // Illegal unless a more specific cause is selected.
        case (opcode)
            7'h37: result = imm_u;        // LUI
            7'h17: result = pc_relative;  // AUIPC
            7'h13, 7'h1b, 7'h33, 7'h3b: begin
                result = word_op ? {{32{alu[31]}}, alu[31:0]} : alu;
                if (!reg_op)
                    trap = !valid_base || (shift && !valid_shift_imm);
                else case (f7)
                    7'h00: trap = !valid_base;
                    7'h20: trap = f3 != 3'b000 && f3 != 3'b101;
                    7'h01: trap = !valid_m; // Result supplied by ooo_mdu.
                    default: trap = 1'b1;
                endcase
            end
            7'h6f, 7'h67: begin // JAL, JALR
                trap = opcode == 7'h67 && f3 != 3'b000;
                redirect = !trap;
                result = pc + 64'd4;
            end
            7'h63: begin
                case (f3)
                    3'b000: redirect = src1 == src2;
                    3'b001: redirect = src1 != src2;
                    3'b100: redirect = $signed(src1) < $signed(src2);
                    3'b101: redirect = $signed(src1) >= $signed(src2);
                    3'b110: redirect = src1 < src2;
                    3'b111: redirect = src1 >= src2;
                    default: trap = 1'b1;
                endcase
            end
            7'h03, 7'h23: begin
                if (f3 == 3'b111 || (opcode == 7'h23 && f3[2]))
                    trap = 1'b1;
                else if (|(addr[2:0] & align_mask)) begin
                    trap = 1'b1;
                    cause = opcode == 7'h23 ? 4'd6 : 4'd4;
                end
            end
            7'h0f: trap = f3 != 3'b000; // FENCE, memory already serialized
            7'h73: begin
                trap = 1'b1;
                if (insn == 32'h00000073) cause = 4'd11; // ECALL
                if (insn == 32'h00100073) cause = 4'd3;  // EBREAK
            end
            default: trap = 1'b1;
        endcase
        // IALIGN=32. Not-taken branches never fault on their target.
        if (redirect && |target[1:0]) begin
            trap = 1'b1;
            cause = 4'd0;
            redirect = 1'b0;
        end
    end
endmodule
