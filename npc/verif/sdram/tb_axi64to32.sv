// Single-transaction bridge tests. The two sides deliberately change address
// payloads after acceptance. The target independently stalls each data channel.
`timescale 1ns/1ps
module tb_axi64to32;
  logic clock = 0, reset = 1;
  always #5 clock = ~clock;
  logic in_arvalid = 0, in_rready = 0, in_awvalid = 0, in_wvalid = 0, in_bready = 0;
  logic [31:0] in_araddr = 0, in_awaddr = 0;
  logic [3:0] in_arid = 0, in_awid = 0;
  logic [7:0] in_arlen = 0, in_awlen = 0, in_wstrb = 0;
  logic [2:0] in_arsize = 0, in_awsize = 0;
  logic [1:0] in_arburst = 0, in_awburst = 0;
  logic [63:0] in_wdata = 0;
  logic in_wlast = 0;
  wire in_arready, in_rvalid, in_rlast, in_awready, in_wready, in_bvalid;
  wire [63:0] in_rdata;
  wire [1:0] in_rresp, in_bresp;
  wire [3:0] in_rid, in_bid;
  logic out_arready = 1, out_rvalid = 0, out_rlast = 0, out_awready = 1;
  logic out_wready = 1, out_bvalid = 0;
  logic [1:0] out_rresp = 0, out_bresp = 0;
  logic [31:0] out_rdata = 0;
  logic [3:0] out_rid = 0, out_bid = 0;
  wire out_arvalid, out_rready, out_awvalid, out_wvalid, out_wlast, out_bready;
  wire [31:0] out_araddr, out_awaddr, out_wdata;
  wire [3:0] out_arid, out_awid, out_wstrb;
  wire [7:0] out_arlen, out_awlen;
  wire [2:0] out_arsize, out_awsize;
  wire [1:0] out_arburst, out_awburst;
  axi64to32 dut (.*);

  integer errors = 0;
  task automatic verify(input logic ok, input string name);
    if (ok !== 1'b1) begin
      $display("[BRIDGE] MISMATCH %s", name);
      errors++;
    end
  endtask

  initial begin
    #5000;
    $fatal(1, "[BRIDGE] TIMEOUT");
  end

  initial begin
    repeat (3) @(negedge clock);
    reset = 0;
    // The accepted AW describes two 32-bit beats. Subsequent AW bits are idle.
    in_awaddr = 32'ha4000100; in_awid = 5; in_awsize = 3; in_awvalid = 1;
    @(posedge clock);
    verify(in_awready && out_awvalid && out_awaddr == 32'ha4000100 &&
           out_awid == 5 && out_awsize == 2 && out_awlen == 1 && out_awburst == 1, "AW split");
    @(negedge clock);
    in_awvalid = 0; in_awsize = 2; in_awaddr = 0;
    in_wvalid = 1; in_wlast = 1; in_wstrb = 8'hcf; in_wdata = 64'h10203040_55667788;
    @(posedge clock);
    verify(in_wready && out_wvalid && !out_wlast && out_wstrb == 15 &&
           out_wdata == 32'h55667788, "W low after AW");
    @(negedge clock);
    in_wvalid = 0; in_wdata = 0; out_wready = 0;
    repeat (2) begin
      @(posedge clock);
      verify(out_wvalid && out_wlast && out_wdata == 32'h10203040 &&
             out_wstrb == 12 && !in_wready, "W high stalled");
    end
    @(negedge clock);
    out_wready = 1;
    @(posedge clock);
    verify(out_wvalid && out_wlast && out_wdata == 32'h10203040 && out_wstrb == 12,
           "W high delivered");
    @(negedge clock);
    out_bvalid = 1; out_bid = 5; out_bresp = 2; in_bready = 1;
    @(posedge clock);
    verify(!out_wvalid && out_bready && in_bvalid && in_bid == 5 && in_bresp == 2, "B");
    @(negedge clock);
    out_bvalid = 0;
    in_araddr = 32'ha4000100; in_arid = 6; in_arsize = 3; in_arvalid = 1;
    @(posedge clock);
    verify(in_arready && out_arvalid && out_araddr == 32'ha4000100 &&
           out_arid == 6 && out_arsize == 2 && out_arlen == 1 && out_arburst == 1, "AR split");
    @(negedge clock);
    in_arvalid = 0; in_arid = 0; in_araddr = 0; in_arsize = 0;
    out_rvalid = 1; out_rdata = 32'h55667788; out_rid = 6; out_rresp = 2;
    @(posedge clock);
    verify(out_rready && !in_rvalid, "R low");
    @(negedge clock);
    out_rdata = 32'h10203040; out_rresp = 0; out_rlast = 1;
    repeat (2) begin
      @(posedge clock);
      verify(in_rvalid && in_rlast && !out_rready && in_rdata == 64'h10203040_55667788, "R stalled");
      verify(in_rid == 6, "RID after AR");
      verify(in_rresp == 2, "R low half error");
    end
    @(negedge clock);
    in_rready = 1;
    @(posedge clock);
    verify(in_rvalid && in_rlast && out_rready && in_rid == 6 && in_rresp == 2 &&
           in_rdata == 64'h10203040_55667788, "R delivered");
    @(negedge clock);
    out_rvalid = 0;
    // W may arrive before the address is presented. Do not infer its width yet.
    in_wvalid = 1; in_wstrb = 8'hf0; in_wdata = 64'h01234567_00000000;
    @(posedge clock);
    verify(!in_wready && !out_wvalid, "W before AW");
    @(negedge clock);
    in_awvalid = 1; in_awaddr = 32'ha4000104; in_awsize = 2;
    @(posedge clock);
    verify(in_wready && in_awready && out_awvalid && out_wvalid &&
           out_awlen == 0 && out_awsize == 2 && out_wdata == 32'h01234567 &&
           out_wstrb == 15 && out_wlast, "narrow W upper lane");
    @(negedge clock);
    in_wvalid = 0; in_awvalid = 0; out_bvalid = 1; out_bresp = 0;
    @(posedge clock);
    verify(in_bvalid && out_bready && in_bresp == 0, "narrow B");
    @(negedge clock);
    out_bvalid = 0;
    @(posedge clock);
    verify(!out_wvalid && !in_bvalid && !in_rvalid, "no duplicate completion");
    if (errors != 0) $fatal(1, "[BRIDGE] FAILURES: %0d", errors);
    $display("[BRIDGE] ALL PASS");
    $finish;
  end
endmodule
