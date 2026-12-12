// Cache 判据独立于 DUT 的 mmio_flag。按当前核心的可缓存地址译码检查
// CPU 接受拍和随后的状态，地址窗口比 SoC 实际挂接范围宽。
module cache_bypass_check (
    input clk, rst, accepted, mmio_flag, mmio_state,
    input [31:0] addr
);
  wire bypass = !((addr >= 32'h80000000 && addr < 32'h80400000) ||
                  (addr >= 32'h30000000 && addr < 32'h40000000) ||
                  (addr >= 32'ha0000000 && addr < 32'ha8000000));
  reg check_next, bypass_q;
  reg [31:0] addr_q;
`ifndef CACHE_CHECK_OFF
  always @(posedge clk) begin
    check_next <= !rst && accepted;
    bypass_q <= bypass;
    addr_q <= addr;
    if (!rst && accepted && mmio_flag != bypass)
      $error("CACHE: wrong MMIO decode @%08x", addr);
    if (!rst && check_next && !bypass_q && mmio_state)
      $error("CACHE: bypassed cacheable request @%08x", addr_q);
    if (!rst && check_next && bypass_q && !mmio_state)
      $error("CACHE: cached MMIO request @%08x", addr_q);
  end
`endif
endmodule

bind ysyx_22040750_dcachectrl cache_bypass_check u_dc (
  .clk(I_clk), .rst(I_rst), .addr(I_cpu_addr), .mmio_flag(mmio_flag),
  .accepted((I_cpu_rd_req || I_cpu_wr_req) && O_cpu_mem_ready && !I_cpu_fencei),
  .mmio_state(|(current_state & 16'h7800))
);

bind ysyx_22040750_icachectrl cache_bypass_check u_ic (
  .clk(I_clk), .rst(I_rst), .addr(I_cpu_addr), .mmio_flag(mmio_flag),
  .accepted(I_cpu_rd_req && O_cpu_rd_ready && !I_cpu_fencei),
  .mmio_state(|(current_state & 7'h30))
);
