// Drive two dirty lines in one set. The slave deliberately leaves RLAST high
// between beats and while idle. SRAM contents are fixed, independent of tags.
module refill;
  bit clk, rst, rd, wr, rv, last, bv;
  logic [31:0] addr;
  wire [31:0] araddr, awaddr;
  wire ar, aw, w, wlast, bready, ready, rready, got_read, got_write;
  wire [7:0] arlen, awlen;
  int ticks, aw_count, w_count, b_count;
  ysyx_22040750_dcachectrl d (
    .I_clk(clk), .I_rst(rst), .I_cpu_addr(addr), .I_cpu_data(64'd1),
    .I_cpu_wmask(8'hff), .I_cpu_rmask(8'hff), .I_cpu_rd_req(rd), .I_cpu_wr_req(wr),
    .I_cpu_fencei(1'b0), .O_cpu_mem_ready(ready), .I_way0_rdata('1), .I_way1_rdata('0),
    .I_mem_rdata(64'd1), .I_mem_arready(1'b1), .I_mem_rvalid(rv), .I_mem_rlast(last),
    .O_mem_araddr(araddr), .O_mem_arvalid(ar), .O_mem_arlen(arlen), .O_mem_rready(rready),
    .I_mem_awready(1'b1), .I_mem_wready(1'b1), .I_mem_bvalid(bv),
    .O_mem_awaddr(awaddr), .O_mem_awvalid(aw), .O_mem_awlen(awlen), .O_mem_wvalid(w),
    .O_mem_wlast(wlast), .O_mem_bready(bready), .O_cpu_rvalid(got_read), .O_cpu_bvalid(got_write)
  );
  task automatic tick;
    #1;
    if (++ticks > 500) $fatal(1,"timeout");
    if (!rst) begin
      if (aw) begin
        if (awaddr!=32'ha0000000 || awlen!=3) $fatal(1,"victim address / length");
        aw_count++;
      end
      if (w) begin
        if (wlast!=(w_count==3)) $fatal(1,"WLAST");
        w_count++;
      end
      if (bv && bready) b_count++;
    end
    clk=1; #1; clk=0; #1;
  endtask
  task automatic request(input logic [31:0] a, input bit store, input bit mmio);
    if (!ready) $fatal(1,"not ready");
    addr=a; rd=!store; wr=store; tick(); rd=0; wr=0;
    while (!ar) tick();
    if (araddr!=a || arlen!=(mmio ? 0 : 3)) $fatal(1,"AR");
    tick();
  endtask
  task automatic miss(input logic [31:0] a, input bit store, input bit evict);
    request(a, store, 0);
    for (int i=0; i<4; i++) begin
      last=1; rv=0;
      repeat (3) begin
        tick();
        if (aw || w || d.sram_rflag || got_read || got_write) $fatal(1,"spurious transfer");
      end
      rv=1; last=(i==3);
      if (!rready) $fatal(1,"missing RREADY");
      tick(); rv=0; last=0;
    end
    if (evict) begin
      while (w_count<4) tick();
      repeat (5) begin
        if (got_read || got_write) $fatal(1,"completed before B");
        tick();
      end
      bv=1; tick(); bv=0;
    end
    while (!(store ? got_write : got_read)) tick();
    tick();
    if (aw_count!=int'(evict) || w_count!=(evict?4:0) || b_count!=int'(evict))
      $fatal(1,"AW/W/B imbalance");
  endtask
  initial begin
    for (int i=0; i<2; i++) begin
      rst=1; tick(); rst=0;
      aw_count=0; w_count=0; b_count=0;
      miss(32'ha0000000,1,0);
      miss(32'ha0000800,1,0);
      miss(32'ha0001000,i==1,1);
      $display("PASS refill store=%0d AW/W/B=%0d/%0d/%0d",i,aw_count,w_count,b_count);
      request(32'h10000000,0,1);
      last=1;
      repeat(3) begin
        tick();
        if (!d.mmio_process || got_read || d.sram_rflag) $fatal(1,"MMIO cleared early");
      end
      rv=1; #1;
      if (!got_read) $fatal(1,"MMIO response");
      tick(); rv=0; last=0;
      if (d.mmio_process || aw_count!=1 || w_count!=4 || b_count!=1) $fatal(1,"MMIO tail");
      $display("PASS MMIO invalid RLAST gap after store=%0d",i);
    end
    $finish;
  end
endmodule
