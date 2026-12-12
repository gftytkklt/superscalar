// ============================================================================
// dcache_axi_probe —— P-D 调试：dcache 侧 AXI 写拍/读拍日志（跨级对账，干净版）
//   单笔在途，64 位行突发。锁存地址，按 W/R 握手推进，LAST 清零。
//   记录 SDRAM 128 MiB，读写各记录前 20000 拍。
// ============================================================================
module dcache_axi_probe (
  input        I_clk, I_rst,
  input [31:0] O_mem_awaddr, O_mem_araddr,
  input [63:0] O_mem_wdata, I_mem_rdata,
  input [7:0]  O_mem_wstrb,
  input        O_mem_awvalid, I_mem_awready,
  input        O_mem_wvalid, I_mem_wready, O_mem_wlast,
  input        O_mem_arvalid, I_mem_arready,
  input        I_mem_rvalid, O_mem_rready, I_mem_rlast
);
  reg [15:0] n_w, n_r;
  reg [7:0] wbeat, rbeat;
  reg [31:0] wbase, rbase;
  wire aw_hs = O_mem_awvalid && I_mem_awready;
  wire ar_hs = O_mem_arvalid && I_mem_arready;
  wire wr_hs = O_mem_wvalid && I_mem_wready;
  wire rd_hs = I_mem_rvalid && O_mem_rready;
  // 此控制器从同一 wr_issue 启动 AW/W。W 先握手时 AWVALID 已出且基址保持。
  wire [31:0] waddr = (O_mem_awvalid ? O_mem_awaddr : wbase) + {21'd0,wbeat,3'b0};
  wire [31:0] raddr = (ar_hs ? O_mem_araddr : rbase) + {21'd0,rbeat,3'b0};

  always @(posedge I_clk) begin
    if (I_rst) begin
      n_w<=0; n_r<=0; rbeat<=0; wbeat<=0; wbase<=0; rbase<=0;
    end else begin
      if (aw_hs) wbase <= O_mem_awaddr;
      if (ar_hs) rbase <= O_mem_araddr;
      if (wr_hs) wbeat <= O_mem_wlast ? 0 : wbeat + 8'd1;
      if (rd_hs) rbeat <= I_mem_rlast ? 0 : rbeat + 8'd1;
      if (wr_hs && n_w <= 16'd20000 && waddr[31:27] == 5'h14) begin
        n_w <= n_w + 16'd1;
        if (n_w == 16'd20000) $display("DCW: truncated after 20000 beats");
        else $display("DCW: addr=0x%08x data=0x%016x strb=%02x last=%b", waddr, O_mem_wdata, O_mem_wstrb, O_mem_wlast);
      end
      if (rd_hs && n_r <= 16'd20000 && raddr[31:27] == 5'h14) begin
        n_r <= n_r + 16'd1;
        if (n_r == 16'd20000) $display("DCR: truncated after 20000 beats");
        else $display("DCR: addr=0x%08x data=0x%016x last=%b", raddr, I_mem_rdata, I_mem_rlast);
      end
    end
  end
endmodule

bind ysyx_22040750_dcachectrl dcache_axi_probe u_dcaxiprobe (
  .I_clk(I_clk), .I_rst(I_rst),
  .O_mem_awaddr(O_mem_awaddr), .O_mem_araddr(O_mem_araddr),
  .O_mem_wdata(O_mem_wdata), .I_mem_rdata(I_mem_rdata), .O_mem_wstrb(O_mem_wstrb),
  .O_mem_awvalid(O_mem_awvalid), .I_mem_awready(I_mem_awready),
  .O_mem_wvalid(O_mem_wvalid), .I_mem_wready(I_mem_wready), .O_mem_wlast(O_mem_wlast),
  .O_mem_arvalid(O_mem_arvalid), .I_mem_arready(I_mem_arready),
  .I_mem_rvalid(I_mem_rvalid), .O_mem_rready(O_mem_rready), .I_mem_rlast(I_mem_rlast)
);
