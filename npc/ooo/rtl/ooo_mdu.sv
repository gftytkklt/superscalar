// One outstanding RV64M instruction. The caller owns its ROB tag and must
// consume the result on done. A synchronous reset also kills in-flight work.
module ooo_mdu (
    input  wire        clk, rst, start,
    input  wire [31:0] insn,
    input  wire [63:0] src1, src2,
    output reg         busy,
    output wire        done,
    output wire [63:0] result
);
    wire accept = start && !busy && !rst;
    wire word_op = insn[3];
    wire [2:0] op = insn[14:12];
    wire signed_div = op[2] && !op[0];
    wire [63:0] a = word_op ? {{32{signed_div && src1[31]}}, src1[31:0]} : src1;
    wire [63:0] b = word_op ? {{32{signed_div && src2[31]}}, src2[31:0]} : src2;

    reg [2:0] active_op;
    reg active_word;
    always @(posedge clk) begin
        if (rst)
            busy <= 1'b0;
        else if (accept) begin
            busy <= 1'b1;
            active_op <= op;
            active_word <= word_op;
        end else if (done)
            busy <= 1'b0;
    end

    wire [127:0] product;
    wire mul_done, div_done;
    // MUL/MULW need only the low bits. The high-half variants have different
    // signedness for each operand, in order MULH, MULHSU, MULHU.
    wire [1:0] mul_sign = op == 3'b001 ? 2'b11 :
                          op == 3'b010 ? 2'b10 : 2'b00;
    ysyx_22040750_booth_mul_serial mul (
        .clk(clk), .rst(rst), .mul1(a), .mul2(b), .sext_flag(mul_sign),
        .mul_valid(accept && !op[2]), .P_valid(mul_done), .P(product)
    );

    wire [63:0] quotient, remainder;
`ifdef OOO_LEGACY_DIV
    // The legacy divider samples magnitudes on launch, but restores the
    // quotient/remainder signs from its *live* input pins on completion.
    // Hold just those two sign bits while other instructions use the ALU.
    reg negative_a, negative_b;
    always @(posedge clk) if (accept) begin
        negative_a <= signed_div && a[63];
        negative_b <= signed_div && b[63];
    end
    ysyx_22040750_radix2_div div (
        .clk(clk), .rst(rst), .div_valid(accept && op[2]),
        .is_signed(busy || signed_div),
        .dividend({busy ? negative_a : a[63], a[62:0]}),
        .divisor ({busy ? negative_b : b[63], b[62:0]}),
        .Q_valid(div_done), .quotient(quotient), .remainder(remainder)
    );
`else
    ooo_div div (
        .clk(clk), .rst(rst), .start(accept && op[2]), .signed_op(signed_div),
        .dividend(a), .divisor(b), .done(div_done), .quotient(quotient), .remainder(remainder)
    );
`endif
    wire [63:0] mul_result = active_op == 3'b000 ? product[63:0] : product[127:64];
    wire [63:0] raw = active_op[2] ? (active_op[1] ? remainder : quotient) : mul_result;
    assign done = busy && (active_op[2] ? div_done : mul_done);
    assign result = active_word ? {{32{raw[31]}}, raw[31:0]} : raw;
endmodule
