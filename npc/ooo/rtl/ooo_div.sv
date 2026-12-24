// Restoring divider. The MDU issues only when idle and consumes done once.
// Shift the dividend through the quotient register, one bit per iteration.
module ooo_div (
    input  wire        clk, rst, start, signed_op,
    input  wire [63:0] dividend, divisor,
    output reg         done,
    output wire [63:0] quotient, remainder
);
    reg active, negate_q, negate_r;
    reg [5:0] step;
    reg [63:0] den, rem, quot;

    // At most 63 dividend bits have been processed before the last step.
    // Thus the shifted partial remainder fits in 64 bits, even for /0.
    wire [63:0] shifted = {rem[62:0], quot[63]};
    wire [64:0] trial = {1'b0, shifted} - {1'b0, den};
    wire borrow = trial[64];
    wire neg_a = signed_op && dividend[63];
    wire neg_b = signed_op && divisor[63];

    always @(posedge clk) begin
        if (rst) begin
            active <= 0;
            done <= 0;
        end else if (start) begin
            active <= 1;
            done <= 0;
            step <= 0;
            den <= neg_b ? -divisor : divisor;
            quot <= neg_a ? -dividend : dividend;
            rem <= 0;
            // Zero never borrows, producing all ones and the original
            // dividend magnitude. Suppress quotient sign correction for /0.
            negate_q <= (neg_a ^ neg_b) && (divisor != 0);
            negate_r <= neg_a;
        end else begin
            done <= active && &step;
            if (active) begin
                rem <= borrow ? shifted : trial[63:0];
                quot <= {quot[62:0], !borrow};
                step <= step + 1'b1;
                if (&step) active <= 0;
            end
        end
    end
    assign quotient = negate_q ? -quot : quot;
    assign remainder = negate_r ? -rem : rem;
endmodule
