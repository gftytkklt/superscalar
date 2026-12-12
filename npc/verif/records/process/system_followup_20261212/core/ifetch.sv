// MMIO-style single transfers into both lanes on the uncached SRAM route.
module ifetch;
  bit clk, rst, req, rv, last;
  logic [31:0] addr;
  wire ready, got, ar, rready;
  wire [31:0] pc, inst;
  wire [7:0] len;
  wire [2:0] size;
  int cycles;
  ysyx_22040750_icachectrl d (
    .I_clk(clk), .I_rst(rst), .I_cpu_addr(addr), .I_cpu_rd_req(req),
    .O_cpu_rd_ready(ready), .I_cpu_fencei(1'b0), .I_dcache_clean(1'b0),
    .I_way0_rdata('0), .I_way1_rdata('0), .I_mem_rdata(64'h00100513_00200593),
    .I_mem_arready(1'b1), .I_mem_rvalid(rv), .I_mem_rlast(last),
    .O_mem_araddr(pc), .O_mem_arvalid(ar), .O_mem_rready(rready),
    .O_mem_arlen(len), .O_mem_arsize(size), .O_cpu_inst(inst), .O_cpu_rvalid(got)
  );
  task automatic tick;
    #1; if (++cycles>100) $fatal(1,"timeout");
    clk=1; #1; clk=0; #1;
  endtask
  initial begin
    rst=1; tick(); rst=0;
    for (int high=0; high<2; high++) begin
      addr=32'h0f000000 + high*4; req=1; #1;
      if (!ready) $fatal(1,"not ready");
      tick(); req=0;
      while (!ar) tick();
      if (pc!=addr || len!=0 || size!=2) $fatal(1,"single transfer attributes");
      tick(); last=1;
      repeat(3) begin
        tick();
        if (got || !d.mmio_process) $fatal(1,"ifetch lost its route");
      end
      rv=1; #1;
      if (!got || !rready || inst!=(high==1 ? 32'h00100513 : 32'h00200593))
        $fatal(1,"invalid instruction response");
      $display("PASS ifetch address=%08x instruction=%08x",addr,inst);
      tick(); rv=0; last=0; #1;
      if (got || d.mmio_process) $fatal(1,"unexpected tail");
    end
    $finish;
  end
endmodule
