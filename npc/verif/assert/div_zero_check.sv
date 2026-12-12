// ---------------------------------------------------------------------------
// [2] Bug3: 有符号除零，负被除数时商错（应恒为 -1 / 余数=被除数）
// 影子寄存器记录"本次除法是否为除零"，在 Q_valid 时核对结果。
// 检查请求拍保存的操作数，避免采到下一条指令。
// ---------------------------------------------------------------------------
module div_zero_check (
    input clk, rst,
    input [63:0] dividend, divisor,
    input is_signed, div_valid,
    input [63:0] quotient, remainder,
    input Q_valid
);
  reg zero_div;
  reg [63:0] dividend_q;
  always @(posedge clk) begin
    if (rst)                            zero_div <= 0;
    else if (div_valid) begin
      zero_div <= divisor == 0;
      dividend_q <= dividend;
    end
    else if (Q_valid)                   zero_div <= 0;
  end

  always @(posedge clk) begin
    if (!rst && Q_valid && zero_div) begin
      if (quotient != {64{1'b1}}) $error("DIV-zero: quotient=%016h, expected -1(0xff..f)", quotient);
      if (remainder != dividend_q) $error("REM-zero: remainder=%016h, expected dividend %016h", remainder, dividend_q);
    end
  end
endmodule

bind ysyx_22040750_radix2_div div_zero_check u_div (
  .clk(clk), .rst(rst),
  .dividend(dividend), .divisor(divisor),
  .is_signed(is_signed), .div_valid(div_valid),
  .quotient(quotient), .remainder(remainder),
  .Q_valid(Q_valid)
);