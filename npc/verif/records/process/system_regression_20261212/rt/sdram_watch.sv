// Bind only in a diagnostic model. Sample handshake values before the rising edge.
module rt_dcache_watch (
  input I_clk, I_rst,
  input [15:0] current_state,
  input [31:0] mem_addr, O_mem_awaddr, O_mem_araddr,
  input [2:0] aw_state,
  input [3:0] wb_state,
  input O_mem_awvalid, I_mem_awready, O_mem_wvalid, I_mem_wready, O_mem_wlast,
  input I_mem_bvalid, O_mem_bready, O_mem_arvalid, I_mem_arready,
  input I_mem_rvalid, O_mem_rready, I_mem_rlast,
  input wr_issue, replace_dirty, rd_x_done, b_pend
);
  integer cycle, n, false_start, issued, ack;
  always @(posedge I_clk) begin
    if (I_rst) begin
      cycle<=0; n<=0; false_start<=0; issued<=0; ack<=0;
    end else begin
      cycle<=cycle+1;
      if (wr_issue && aw_state==1 && replace_dirty && I_mem_rlast && !I_mem_rvalid) false_start<=false_start+1;
      if (O_mem_awvalid && I_mem_awready) issued<=issued+1;
      if (I_mem_bvalid && O_mem_bready) ack<=ack+1;
      if (mem_addr==32'ha0004800 || mem_addr==32'h30004960) begin
        n<=n+1;
        if (n<10000 || n%50000==0)
          $display("RTDC c=%d a=%h st=%h awst=%h wst=%h dirty=%b issue=%b done=%b pend=%b AR=%b%b:%h R=%b%b%b AW=%b%b:%h W=%b%b%b B=%b%b",
                   cycle,mem_addr,current_state,aw_state,wb_state,replace_dirty,wr_issue,rd_x_done,b_pend,
                   O_mem_arvalid,I_mem_arready,O_mem_araddr,I_mem_rvalid,O_mem_rready,I_mem_rlast,
                   O_mem_awvalid,I_mem_awready,O_mem_awaddr,O_mem_wvalid,I_mem_wready,O_mem_wlast,I_mem_bvalid,O_mem_bready);
      end
    end
  end
  final $display("RTDC total_aw=%0d total_b=%0d dirty_write_without_rvalid=%0d",issued,ack,false_start);
endmodule

bind ysyx_22040750_dcachectrl rt_dcache_watch u_rt_dc(.*);

module rt_conv_watch (
  input clock, reset, in_awvalid, in_awready, in_wvalid, in_wready, in_wlast, in_bvalid, in_bready,
  input out_awvalid, out_awready, out_wvalid, out_wready, out_wlast, out_bvalid, out_bready,
  input [31:0] in_awaddr
);
  integer cycle,n;
  always @(posedge clock) begin
    if (reset) begin cycle<=0; n<=0; end
    else begin
      cycle<=cycle+1;
      if (n>0 || (in_awvalid && in_awaddr==32'ha0004160)) begin
        n<=n+1;
        if (n<2500 || n%50000==0)
          $display("RTCV c=%d AW=%b%b:%h W=%b%b%b B=%b%b outAW=%b%b outW=%b%b%b outB=%b%b",
                   cycle,in_awvalid,in_awready,in_awaddr,in_wvalid,in_wready,in_wlast,in_bvalid,in_bready,
                   out_awvalid,out_awready,out_wvalid,out_wready,out_wlast,out_bvalid,out_bready);
      end
    end
  end
endmodule

bind axi64to32 rt_conv_watch u_rt_cv(.*);
