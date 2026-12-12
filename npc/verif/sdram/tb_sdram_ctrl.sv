// ============================================================================
// tb_sdram_ctrl —— SDRAM AXI 控制器（sdram_top_axi）定向回归 TB
//
// Direct 32-bit controller/SDRAM checks. The width converter has a separate TB.
// Drive at negedge and sample each AXI transfer exactly once at posedge.
// A-D burst/single combinations, E both reads, F long burst, G column crossing,
// H rank isolation, I boundary & backpressure. Invoke ./run.sh.
// ============================================================================
`timescale 1ns/1ps
module tb;
  reg clock = 0;
  reg reset = 1;
  always #5 clock = ~clock;

  reg         in_awvalid = 0;
  wire        in_awready;
  reg  [31:0] in_awaddr = 0;
  reg  [3:0]  in_awid = 0;
  reg  [7:0]  in_awlen = 0;
  reg  [2:0]  in_awsize = 3'd2;
  reg  [1:0]  in_awburst = 2'b01;
  reg         in_wvalid = 0;
  wire        in_wready;
  reg  [31:0] in_wdata = 0;
  reg  [3:0]  in_wstrb = 4'hf;
  reg         in_wlast = 0;
  reg         in_bready = 1;
  wire        in_bvalid;
  wire [1:0]  in_bresp;
  wire [3:0]  in_bid;
  reg         in_arvalid = 0;
  wire        in_arready;
  reg  [31:0] in_araddr = 0;
  reg  [3:0]  in_arid = 0;
  reg  [7:0]  in_arlen = 0;
  reg  [2:0]  in_arsize = 3'd2;
  reg  [1:0]  in_arburst = 2'b01;
  reg         in_rready = 1;
  wire        in_rvalid;
  wire [31:0] in_rdata;
  wire [1:0]  in_rresp;
  wire        in_rlast;
  wire [3:0]  in_rid;
  wire        sdram_clk, sdram_cke, sdram_cs, sdram_ras, sdram_cas, sdram_we;
  wire [12:0] sdram_a;
  wire [1:0]  sdram_ba;
  wire [3:0]  sdram_dqm;
  wire        sdram_rank;
  wire [31:0] sdram_dq;

  sdram_top_axi dut (
    .clock(clock), .reset(reset),
    .in_awready(in_awready), .in_awvalid(in_awvalid), .in_awaddr(in_awaddr),
    .in_awid(in_awid), .in_awlen(in_awlen), .in_awsize(in_awsize), .in_awburst(in_awburst),
    .in_wready(in_wready), .in_wvalid(in_wvalid), .in_wdata(in_wdata), .in_wstrb(in_wstrb),
    .in_wlast(in_wlast), .in_bready(in_bready), .in_bvalid(in_bvalid), .in_bresp(in_bresp), .in_bid(in_bid),
    .in_arready(in_arready), .in_arvalid(in_arvalid), .in_araddr(in_araddr), .in_arid(in_arid),
    .in_arlen(in_arlen), .in_arsize(in_arsize), .in_arburst(in_arburst),
    .in_rready(in_rready), .in_rvalid(in_rvalid), .in_rdata(in_rdata), .in_rresp(in_rresp),
    .in_rlast(in_rlast), .in_rid(in_rid),
    .sdram_clk(sdram_clk), .sdram_cke(sdram_cke), .sdram_cs(sdram_cs), .sdram_ras(sdram_ras),
    .sdram_cas(sdram_cas), .sdram_we(sdram_we), .sdram_a(sdram_a), .sdram_ba(sdram_ba),
    .sdram_dqm(sdram_dqm), .sdram_rank(sdram_rank), .sdram_dq(sdram_dq)
  );

  sdram u_sdram (
    .clk(sdram_clk), .cke(sdram_cke), .cs(sdram_cs), .ras(sdram_ras), .cas(sdram_cas), .we(sdram_we),
    .rank(sdram_rank), .a(sdram_a), .ba(sdram_ba), .dqm(sdram_dqm), .dq(sdram_dq)
  );

  integer errors = 0;
  reg [31:0] wdat [0:15];
  reg [31:0] rdat [0:15];
  reg [31:0] rtmp;
  integer ri;
  integer consecutive = 0;
  reg prev_read = 0;
  reg active_read = 0, active_write = 0;
  reg stall_reads = 0;
  reg [15:0] lfsr = 16'h035b;

  always @(posedge clock) begin
    if (!reset) begin
      if (in_rvalid && !active_read) $fatal(1, "[TB] unexpected read response");
      if (in_bvalid && !active_write) $fatal(1, "[TB] unexpected write response");
      if (prev_read && in_rvalid && in_rready) consecutive <= consecutive + 1;
      prev_read <= in_rvalid && in_rready;
      lfsr <= {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
    end
  end

  // Both ranks share initialization, refresh and precharge-all commands.
  integer modes = 0, refreshes = 0;
  always @(posedge sdram_clk) begin
    if (sdram_cke && !sdram_cs && !sdram_ras &&
        (!sdram_cas || (!sdram_we && sdram_a[10]))) begin
      if (u_sdram.cs0 || u_sdram.cs1) $fatal(1, "[TB] incomplete rank broadcast");
      if (!sdram_cas && !sdram_we) modes <= modes + 1;
      if (!sdram_cas && sdram_we) refreshes <= refreshes + 1;
    end
  end

  task automatic do_write(input [31:0] addr, input integer n, input integer first = 0);
    integer wi;
    reg take_aw, take_w;
    begin
      @(negedge clock);
      if (n < 1 || first < 0 || n > 16-first) $fatal(1, "[TB] bad write count");
      in_awaddr = addr; in_awlen = n[7:0]-1; in_awid = 4'hb;
      in_awvalid = 1; in_wvalid = 1;
      wi = 0; in_wdata = wdat[first]; in_wlast = (n == 1);
      while (in_awvalid || in_wvalid) begin
        @(posedge clock);
        take_aw = in_awvalid && in_awready;
        take_w = in_wvalid && in_wready;
        @(negedge clock);
        if (take_aw) begin
          in_awvalid = 0;
          in_awaddr = 0;
        end
        if (take_w) begin
          wi++;
          in_wvalid = (wi < n);
          in_wlast = (wi == n-1);
          if (wi < n) in_wdata = wdat[first+wi];
        end
      end
      active_write = 1;
      do @(posedge clock); while (!(in_bvalid && in_bready));
      if (in_bresp !== 0 || in_bid !== 4'hb)
        $fatal(1, "[TB] bad B addr=%h bid=%h resp=%h", addr, in_bid, in_bresp);
      @(negedge clock);
      active_write = 0;
    end
  endtask

  task automatic do_read(input [31:0] addr, input integer n);
    integer beat, cycles;
    begin
      @(negedge clock);
      if (n < 1 || n > 16) $fatal(1, "[TB] bad read count");
      in_araddr = addr; in_arlen = n[7:0]-1; in_arid = 4'ha;
      in_arvalid = 1;
      do @(posedge clock); while (!in_arready);
      @(negedge clock);
      in_arvalid = 0; in_araddr = 0;
      active_read = 1;
      beat = 0; cycles = 0;
      while (beat < n) begin
        // Accumulate responses in the FIFO, then allow consecutive transfers.
        in_rready = !stall_reads || (cycles >= 14 && (cycles < 18 || lfsr[0]));
        @(posedge clock);
        if (in_rvalid && in_rready) begin
          if (in_rlast !== (beat == n-1) || in_rresp !== 0 || in_rid !== 4'ha)
            $fatal(1, "[TB] bad R addr=%h beat=%0d last=%b rid=%h resp=%h",
                   addr, beat, in_rlast, in_rid, in_rresp);
          if (n == 1) rtmp = in_rdata; else rdat[beat] = in_rdata;
          beat++;
        end
        cycles++;
        @(negedge clock);
      end
      in_rready = 1;
      active_read = 0;
    end
  endtask

  task automatic check(input [31:0] base, input integer n, input [127:0] tag);
    begin
      for (ri = 0; ri < n; ri = ri + 1)
        if (rdat[ri] !== wdat[ri]) begin
          $display("[TB] %0s MISMATCH beat %0d addr=%h exp=%h got=%h", tag, ri, base+4*ri, wdat[ri], rdat[ri]);
          errors = errors + 1;
        end
    end
  endtask

  integer i;
  initial begin
    #3000000;
    $fatal(1, "[TB] GLOBAL TIMEOUT (hang)");
  end
  initial begin
    if ($test$plusargs("inject_timeout")) wait (1'b0);
    repeat (20) @(posedge clock);
    @(negedge clock);
    reset = 0;
    repeat (20) @(posedge clock);
    #150000;   // SDRAM 控制器上电初始化 100us（CKE/PRECHARGE/REFRESH/LMR）

    // A: burst write 8, then 8 single reads
    $display("[TB] A burstW + singleR");
    for (i = 0; i < 8; i = i + 1) wdat[i] = 32'h11110000 + i;
    do_write(32'ha0004400, 8);
    for (i = 0; i < 8; i = i + 1) begin
      do_read(32'ha0004400 + 4*i, 1);
      rdat[i] = rtmp;
    end
    check(32'ha0004400, 8, "A");

    // B: 8 single writes, then burst read
    $display("[TB] B singleW + burstR");
    for (i = 0; i < 8; i = i + 1) wdat[i] = 32'h22220000 + i;
    for (i = 0; i < 8; i = i + 1) do_write(32'ha0004480 + 4*i, 1, i);
    do_read(32'ha0004480, 8);
    check(32'ha0004480, 8, "B");

    // C: 4 single writes, then 4 single reads
    $display("[TB] C singleW + singleR");
    for (i = 0; i < 4; i = i + 1) wdat[i] = 32'h33330000 + i;
    for (i = 0; i < 4; i = i + 1) do_write(32'ha0006400 + 4*i, 1, i);
    for (i = 0; i < 4; i = i + 1) begin
      do_read(32'ha0006400 + 4*i, 1);
      rdat[i] = rtmp;
    end
    check(32'ha0006400, 4, "C");

    // D: burst4 write, then burst4 read
    $display("[TB] D burstW + burstR");
    for (i = 0; i < 4; i = i + 1) wdat[i] = 32'h44440000 + i;
    do_write(32'ha0006480, 4);
    do_read(32'ha0006480, 4);
    check(32'ha0006480, 4, "D");

    // E: burst write -> burst read -> burst write -> burst read (read/write 交替)
    $display("[TB] E W-R-W-R");
    for (i = 0; i < 4; i = i + 1) wdat[i] = 32'h55550000 + i;
    do_write(32'ha0005000, 4);
    do_read(32'ha0005000, 4);
    if ($test$plusargs("inject_e_first")) rdat[1] = ~rdat[1];
    check(32'ha0005000, 4, "E-first");
    for (i = 0; i < 4; i = i + 1) wdat[i] = 32'h66660000 + i;
    do_write(32'ha0005000, 4);
    do_read(32'ha0005000, 4);
    check(32'ha0005000, 4, "E");

    // F: 16-beat burst
    $display("[TB] F burst16");
    for (i = 0; i < 16; i = i + 1) wdat[i] = 32'h77770000 + i;
    do_write(32'ha0007000, 16);
    do_read(32'ha0007000, 16);
    check(32'ha0007000, 16, "F");

    // G: burst crossing 512-column boundary without crossing a 4 KiB AXI boundary
    $display("[TB] G column-cross");
    for (i = 0; i < 4; i = i + 1) wdat[i] = 32'h88880000 + i;
    do_write(32'ha00007fc, 4);
    do_read(32'ha00007fc, 4);
    check(32'ha00007fc, 4, "G");

    // Same row, bank and column on two ranks. The last word must not alias.
    $display("[TB] H rank isolation");
    for (i = 0; i < 8; i++) wdat[i] = 32'h11110000 + i;
    do_write(32'ha0008000, 8);
    for (i = 0; i < 8; i++) wdat[i] = 32'h22220000 + i;
    do_write(32'ha4008000, 8);
    do_read(32'ha4008000, 8);
    check(32'ha4008000, 8, "H-rank1");
    for (i = 0; i < 8; i++) wdat[i] = 32'h11110000 + i;
    do_read(32'ha0008000, 8);
    check(32'ha0008000, 8, "H-rank0");

    $display("[TB] I capacity and backpressure");
    stall_reads = 1;
    for (i = 0; i < 8; i++) wdat[i] = 32'h99000000 + i;
    do_write(32'ha2000000, 8);
    for (i = 0; i < 8; i++) wdat[i] = 32'h99110000 + i;
    do_write(32'ha7ffffe0, 8);
    do_read(32'ha7ffffe0, 8);
    check(32'ha7ffffe0, 8, "I-top");
    for (i = 0; i < 8; i++) wdat[i] = 32'h99000000 + i;
    do_read(32'ha2000000, 8);
    check(32'ha2000000, 8, "I-32MiB");

    repeat (3) @(posedge clock);
    if (consecutive == 0 || modes == 0 || refreshes < 2)
      $fatal(1, "[TB] missing consecutive/broadcast coverage");
    $display("[TB] consecutive=%0d modes=%0d refreshes=%0d", consecutive, modes, refreshes);
    if (errors != 0) $fatal(1, "[TB] FAILURES: %0d", errors);
    $display("[TB] ALL PASS");
    $finish;
  end
endmodule
