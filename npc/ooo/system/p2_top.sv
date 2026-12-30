// Bare-core verification shell. Keep the original core-to-AXI path intact.
// All events describe the rising edge at which the probed transfer occurs.
module p2_top (
    input wire clock, reset, test_clint,
    input wire io_master_awready, io_master_wready, io_master_bvalid,
    input wire [3:0] io_master_bid,
    input wire [1:0] io_master_bresp,
    input wire io_master_arready, io_master_rvalid, io_master_rlast,
    input wire [3:0] io_master_rid,
    input wire [1:0] io_master_rresp,
    input wire [63:0] io_master_rdata,
    output wire io_master_awvalid, io_master_wvalid, io_master_wlast,
    output wire io_master_bready, io_master_arvalid, io_master_rready,
    output wire [3:0] io_master_awid, io_master_arid,
    output wire [31:0] io_master_awaddr, io_master_araddr,
    output wire [7:0] io_master_awlen, io_master_arlen, io_master_wstrb,
    output wire [2:0] io_master_awsize, io_master_arsize,
    output wire [1:0] io_master_awburst, io_master_arburst,
    output wire [63:0] io_master_wdata,
    output wire retire, trap, load_req, store_req, load_done, store_done,
    output wire retire1, issue, issue1,
    output wire [63:0] issue_pc, issue_pc1, issue_seq, issue_seq1, retire_seq, retire_seq1,
    output wire [63:0] pc1, result1,
    output wire [31:0] insn1,
    output wire [4:0] rd1,
    output wire [63:0] pc, cause, result, store_data, load_data,
    output wire [31:0] insn, addr,
    output wire [4:0] rd,
    output wire [7:0] mask,
    output wire is_ooo, to_s, ptw,
`ifdef OOO_PLATFORM
    output wire [63:0] arg0, arg1, satp, mtime, mtimecmp,
    output wire fence_start, fence_done, mtip,
`endif
    output wire [1:0] priv_mode,
    output wire [63:0] trap_target, tval
);
    ysyx_22040750 dut (
        .io_interrupt(1'b0),
        .io_slave_awready(), .io_slave_awvalid('0), .io_slave_awid('0),
        .io_slave_awaddr('0), .io_slave_awlen('0), .io_slave_awsize('0),
        .io_slave_awburst('0), .io_slave_wready(), .io_slave_wvalid('0),
        .io_slave_wdata('0), .io_slave_wstrb('0), .io_slave_wlast('0),
        .io_slave_bready('0), .io_slave_bvalid(), .io_slave_bid(), .io_slave_bresp(),
        .io_slave_arready(), .io_slave_arvalid('0), .io_slave_arid('0),
        .io_slave_araddr('0), .io_slave_arlen('0), .io_slave_arsize('0),
        .io_slave_arburst('0), .io_slave_rready('0), .io_slave_rvalid(),
        .io_slave_rid(), .io_slave_rresp(), .io_slave_rdata(), .io_slave_rlast(),
        .*
    );

    assign load_req = dut.cpu_mem_ready && dut.cpu_rreq;
    assign store_req = dut.cpu_mem_ready && dut.cpu_wreq;
    assign addr = dut.mem_addr;
    assign mask = store_req ? dut.cpu_wmask : dut.cpu_rmask;
    assign store_data = dut.mem_wdata;
    assign load_done = dut.mem_rvalid;
    assign store_done = dut.mem_bvalid;
    assign load_data = dut.mem_rdata >> {dut.mem_addr[2:0], 3'b0};
`ifdef OOO_PLATFORM
    assign arg0 = dut.cpu_core_e.core.arg0;
    assign arg1 = dut.cpu_core_e.core.arg1;
    assign satp = dut.cpu_core_e.core.with_priv.priv.satp;
    assign mtime = dut.clint_e.mtime;
    assign mtimecmp = dut.clint_e.mtimecmp;
    assign mtip = dut.cpu_mtip;
    assign fence_start = dut.inst_fencei;
    assign fence_done = dut.cpu_core_e.fence_ready;
    always @(posedge clock) if (!reset) begin
        assert (dut.cpu_core_e.core.with_priv.priv.time_value == mtime);
`ifdef OOO_EXTERNAL_TIME
        assert (dut.cpu_core_e.core.with_priv.priv.cycles == mtime * 500 + 64'(dut.clint_e.prescale));
        assert (dut.clint_e.prescale < 500);
`endif
        assert (dut.mem_fencei == fence_start);
        assert (!fence_start || !(dut.cpu_pc_valid || load_req || store_req));
    end
`endif
`ifdef P2_OOO
    assign is_ooo = 1;
    assign ptw = dut.cpu_core_e.core.walk_request;
    assign retire = dut.cpu_core_e.core.retire_valid;
    assign retire1 = dut.cpu_core_e.core.retire_valid1;
    assign pc1 = dut.cpu_core_e.core.retire_pc1;
    assign insn1 = dut.cpu_core_e.core.retire_insn1;
    assign rd1 = dut.cpu_core_e.core.retire_rd1;
    assign result1 = dut.cpu_core_e.core.retire_data1;
    assign retire_seq = dut.cpu_core_e.core.retire_seq;
    assign retire_seq1 = dut.cpu_core_e.core.retire_seq1;
    assign issue = dut.cpu_core_e.core.issue;
    assign issue1 = dut.cpu_core_e.core.issue1;
    assign issue_pc = dut.cpu_core_e.core.issue_pc;
    assign issue_pc1 = dut.cpu_core_e.core.issue_pc1;
    assign issue_seq = dut.cpu_core_e.core.issue_seq;
    assign issue_seq1 = dut.cpu_core_e.core.issue_seq1;
    always @(posedge clock) if (!reset) begin
        assert (!(trap && (retire || retire1)));
        if (retire1) begin
            assert (retire && retire_seq1 > retire_seq);
            assert (pc1 == pc + 4);
        end
        if (issue && issue1) assert (issue_seq != issue_seq1);
    end
    assign trap = dut.cpu_core_e.core.trap_valid;
    assign pc = trap ? dut.cpu_core_e.core.trap_pc : dut.cpu_core_e.core.retire_pc;
    assign insn = dut.cpu_core_e.core.trap_irq ? 0 : dut.cpu_core_e.core.retire_insn;
    assign cause = {dut.cpu_core_e.core.trap_irq, 59'b0, dut.cpu_core_e.core.trap_cause};
    assign priv_mode = dut.cpu_core_e.core.priv_mode;
    assign tval = dut.cpu_core_e.core.trap_tval;
    assign trap_target = dut.cpu_core_e.core.trap_target;
    assign to_s = dut.cpu_core_e.core.trap_to_s;
    assign rd = dut.cpu_core_e.core.retire_rd;
    assign result = dut.cpu_core_e.core.retire_data;
`else
    assign is_ooo = 0;
    assign {retire1, issue, issue1, pc1, result1, insn1, rd1} = 0;
    assign {issue_pc, issue_pc1, issue_seq, issue_seq1, retire_seq, retire_seq1} = 0;
    assign ptw = 0;
    assign {priv_mode, tval, trap_target, to_s} = 0;
    wire breakpoint_issue = dut.cpu_core_e.IF_ID_valid && !dut.cpu_core_e.IF_ID_bubble &&
        dut.cpu_core_e.ID_EX_allowin && dut.cpu_core_e.csr_intr &&
        dut.cpu_core_e.csr_intr_no == 3 && dut.cpu_core_e.IF_ID_inst == 32'h00100073;
    reg breakpoint_pending;
    always @(posedge clock) begin
        if (reset) breakpoint_pending <= 0;
        else if (breakpoint_issue) breakpoint_pending <= 1;
    end
    assign retire = dut.cpu_core_e.difftest_valid && !dut.cpu_core_e.MEM_WB_csr_intr;
    assign trap = dut.cpu_core_e.difftest_valid && dut.cpu_core_e.MEM_WB_csr_intr;
    assign pc = {32'b0, dut.cpu_core_e.MEM_WB_pc};
    assign insn = dut.cpu_core_e.MEM_WB_inst;
    assign cause = dut.cpu_core_e.MEM_WB_csr_intr_no;
    assign rd = dut.cpu_core_e.MEM_WB_reg_wen ? dut.cpu_core_e.MEM_WB_rd_addr : 0;
    assign result = dut.cpu_core_e.wr_data;
`endif
    always @(posedge clock) begin
        if (!reset && dut.cpu_pc_valid && dut.cpu_pc[31:24] != 8'h30) begin
`ifdef OOO_PLATFORM
            if (dut.cpu_pc[31:27] != 5'h10)
                $fatal(1, "platform fetch outside Flash and RAM");
`elsif P2_OOO
            $fatal(1, "new core requested non-Flash instruction");
`else
            if (dut.cpu_pc != 0 || !(breakpoint_issue || breakpoint_pending))
                $fatal(1, "unexpected legacy fetch outside Flash");
`endif
        end
    end
endmodule
