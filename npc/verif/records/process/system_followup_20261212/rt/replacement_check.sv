// Watch only dirty cache-line replacements, independently of the RTL's rd_x_done.
// AW and W are independent. A fixed diagnostic window can end with one line pending.
module rt_replacement_check (
  input I_clk, I_rst,
  input [15:0] current_state,
  input replace_dirty, wr_issue, sram_rflag,
  input I_mem_rvalid, O_mem_rready, I_mem_rlast,
  input O_mem_awvalid, I_mem_awready,
  input O_mem_wvalid, I_mem_wready, O_mem_wlast,
  input I_mem_bvalid, O_mem_bready
);
  wire reload = current_state == 16'h8 || current_state == 16'h100;
  wire writeback = current_state == 16'h10 || current_state == 16'h200;
  wire last_read = I_mem_rvalid && O_mem_rready && I_mem_rlast;
  wire victim = reload && last_read && replace_dirty;
  wire aw = O_mem_awvalid && I_mem_awready;
  wire w = O_mem_wvalid && I_mem_wready;
  wire b = I_mem_bvalid && O_mem_bready;
  integer victims, responses, addresses, beats;
  integer invalid_last, invalid_launch, premature_sram, protocol_errors;
  integer active_beats;
  reg pending, accepted;
  always @(posedge I_clk) begin
    if (I_rst) begin
      victims <= 0; responses <= 0; addresses <= 0; beats <= 0;
      invalid_last <= 0; invalid_launch <= 0; premature_sram <= 0; protocol_errors <= 0;
      pending <= 0; accepted <= 0; active_beats <= 0;
    end else begin
      if (reload && I_mem_rlast && !I_mem_rvalid) begin
        invalid_last <= invalid_last + 1;
        if (sram_rflag) premature_sram <= premature_sram + 1;
      end
      if (reload && wr_issue != victim) invalid_launch <= invalid_launch + 1;
      if (victim) begin
        if (pending) protocol_errors <= protocol_errors + 1;
        victims <= victims + 1;
        pending <= 1;
      end
      if (writeback && !pending) protocol_errors <= protocol_errors + 1;
      if (reload && (aw || w || b)) protocol_errors <= protocol_errors + 1;
      if (pending) begin
        if (!writeback) protocol_errors <= protocol_errors + 1;
        if (aw) begin
          if (accepted) protocol_errors <= protocol_errors + 1;
          accepted <= 1;
          addresses <= addresses + 1;
        end
        if (w) begin
          if (active_beats >= 4 || (O_mem_wlast != (active_beats == 3)))
            protocol_errors <= protocol_errors + 1;
          active_beats <= active_beats + 1;
          beats <= beats + 1;
        end
        if (b) begin
          if (!(accepted || aw) || (active_beats + (w ? 1 : 0) != 4))
            protocol_errors <= protocol_errors + 1;
          pending <= 0;
          accepted <= 0;
          active_beats <= 0;
          responses <= responses + 1;
        end
      end
    end
  end
  final $display("RTWB victims=%0d aw=%0d w=%0d b=%0d pending=%b accepted=%b beats=%0d invalid_last=%0d invalid_launch=%0d premature_sram=%0d error_cycles=%0d",
                 victims,addresses,beats,responses,pending,accepted,active_beats,
                 invalid_last,invalid_launch,premature_sram,protocol_errors);
endmodule
bind ysyx_22040750_dcachectrl rt_replacement_check u_rt_replacement_check(.*);
