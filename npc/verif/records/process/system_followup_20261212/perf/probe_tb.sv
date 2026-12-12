// One outstanding request in each direction, as on the SoC SDRAM slave.
module probe_tb;
  bit clock, reset;
  bit in_awvalid, in_awready, in_wvalid, in_wready, in_wlast, in_bvalid, in_bready;
  bit in_arvalid, in_arready, in_rvalid, in_rready, in_rlast;
  bit [31:0] in_awaddr, in_araddr, in_wdata, in_rdata;
  bit [7:0] in_awlen, in_arlen;
  bit [3:0] in_wstrb;
  localparam [31:0] BASE=32'ha0000000;
  sdramprobe dut (.*);

  task tick;
    #2 clock=1;
    #2 clock=0;
    in_awvalid=0; in_arvalid=0; in_wvalid=0; in_bvalid=0; in_rvalid=0;
    in_awaddr='1; in_araddr='1; in_awlen='1; in_arlen='1;
    in_wready=1; in_rready=1;
  endtask
  task aw(input [31:0] addr, input [7:0] len);
    in_awvalid=1; in_awaddr=addr; in_awlen=len;
  endtask
  task ar(input [31:0] addr, input [7:0] len);
    in_arvalid=1; in_araddr=addr; in_arlen=len;
  endtask
  task w(input [31:0] data, input [3:0] mask, input bit last);
    in_wvalid=1; in_wdata=data; in_wstrb=mask; in_wlast=last;
    tick;
  endtask
  task b;
    in_bvalid=1;
    tick;
  endtask
  task r(input [31:0] data, input bit last);
    in_rvalid=1; in_rdata=data; in_rlast=last;
    tick;
  endtask

  initial begin
    in_awready=1; in_arready=1; in_bready=1;
    reset=1; tick; reset=0;
    // Data handshake two cycles after the address, with byte masks and a stall.
    aw(BASE,1); tick;
    in_wready=0; w('h11223344,'b0101,0);
    w('h11223344,'b0101,0);
    w('h55667788,'hf,1); b;
    ar(BASE,1); tick;
    in_rready=0; r('h9922ee44,0);
    r('h9922ee44,0); r('h55667788,1);
    // An unknown lane stays unknown. Merge just the middle byte.
    aw(BASE,0); w('h0000ff00,'b0010,1); b;
    ar(BASE,0); r('h0022ff44,1);
    // First data beat in the address cycle, then delayed data across 16 KiB.
    aw(BASE+'h3ffc,1); w('hdeadbeef,'hf,0); tick; w('h12345678,'hf,1); b;
    ar(BASE+'h3ffc,1); r('hdeadbeef,0); tick; r('h12345678,1);
    // Synthetic crossing of the 4 MiB instrumentation boundary. Word two
    // must not alias BASE. Excluded addresses still consume a beat.
    aw(BASE+'h3ffffc,1); tick; w('h13572468,'hf,0); w('hffffffff,'hf,1); b;
    ar(BASE+'h3ffffc,1); tick; r('h13572468,0); r(0,1);
    aw(BASE+'h400000,0); w('hffffffff,'hf,1); b;
    ar(BASE+'h400000,0); r(0,1);
    aw(BASE-'h400000,0); w('hffffffff,'hf,1); b;
    ar(BASE-'h400000,0); r(0,1);
    ar(BASE,0); tick; r('hff22ff44,1);
    // A valid read from unknown shadow memory cannot count as corruption.
    ar(BASE+'h20000,0); tick; r('hffffffff,1);

    $display("PRE errors=%0d",dut.n_rmis);
    // Four errors, one byte per beat, covering same-cycle and delayed reads.
    ar(BASE,1); tick; r('hff22ff45,0); r('h55667789,1);
    ar(BASE+'h3ffffc,0); r('h13572469,1);
    ar(BASE+'h4000,0); tick; r('h12345679,1);
    $display("POST errors=%0d",dut.n_rmis);
    // A simultaneous read and write to distinct lines may log twice.
    aw(BASE+'h20,0); ar(BASE+'h24,0);
    in_rvalid=1; in_rlast=1; in_rdata=0;
    w(0,'hf,1); b;
    $display("BASE_TOTAL=%0d",dut.base_log);
    $finish;
  end
endmodule
