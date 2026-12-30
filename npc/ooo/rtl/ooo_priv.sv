// Privilege state belongs to the ROB head. Decode and reads are combinational,
// but only a trap or a retiring SYSTEM instruction can modify the CSR bank.
module ooo_priv (
    input  wire        clk, rst, mtip, retired, retired1, sys_commit,
`ifdef OOO_EXTERNAL_TIME
    input  wire [63:0] platform_time,
`endif
    input  wire [31:0] insn,
    input  wire [63:0] rs1,
    input  wire        trap_valid, trap_irq,
    input  wire [3:0]  trap_cause,
    input  wire [63:0] trap_pc, trap_tval,
    output reg  [1:0]  mode,
    output reg  [63:0] result,
    output wire        sys_fault,
    output wire [3:0]  sys_cause,
    output wire        xret,
    output wire [63:0] return_pc,
    output wire        vm_sync, translate_i, translate_d, data_user, data_machine, sum, mxr,
    output wire [43:0] root_ppn,
    output wire        irq_pending,
    output wire [3:0]  irq_code,
    output wire [63:0] trap_target,
    output wire        trap_to_s
);
    localparam [1:0] U = 0, S = 1, M = 3;
    localparam [63:0] MISA = 64'h8000_0000_0014_1101; // RV64 A/I/M/S/U
    localparam [63:0] MSTATUS_RW = 64'h007e_19aa, SSTATUS_RW = 64'h000c_0122;
    localparam [63:0] XLEN_FIELDS = 64'h0000_000a_0000_0000; // SXL=UXL=64
    reg [63:0] mstatus, mie, medeleg, mideleg, mtvec, stvec;
    reg [63:0] mscratch, sscratch, mepc, sepc, mcause, scause, mtval, stval;
    reg [63:0] mcounteren, scounteren, cycles, instret;
    // A slower platform timer must share the CLINT counter with rdtime.
`ifdef OOO_EXTERNAL_TIME
    wire [63:0] time_value = platform_time;
`else
    wire [63:0] time_value = cycles;
`endif
    reg [63:0] satp;
    wire [1:0] data_mode = mode == M && mstatus[17] ? mstatus[12:11] : mode;
    assign translate_i = satp[63] && mode != M;
    assign translate_d = satp[63] && data_mode != M;
    assign data_user = data_mode == U;
    assign data_machine = data_mode == M;
    assign sum = mstatus[18];
    assign mxr = mstatus[19];
    assign root_ppn = satp[43:0];
    reg ssip, stip;
    wire [63:0] mip = {56'b0, mtip, 1'b0, stip, 3'b0, ssip, 1'b0};

    // The only external source is the level-sensitive timer. M can set both
    // supervisor pending bits. S can only set/clear delegated SSIP via sip.
    wire m_enabled = mode != M || mstatus[3];
    wire s_enabled = mode == U || (mode == S && mstatus[1]);
    wire timer = mtip && mie[7] && m_enabled;
    wire software = ssip && mie[1] && (mideleg[1] ? s_enabled : m_enabled);
    wire supervisor_timer = stip && mie[5] && (mideleg[5] ? s_enabled : m_enabled);
    assign irq_pending = timer || software || supervisor_timer;
    assign irq_code = timer ? 4'd7 : software ? 4'd1 : supervisor_timer ? 4'd5 : 4'd0;

    wire [15:0] delegation = trap_irq ? mideleg[15:0] : medeleg[15:0];
    assign trap_to_s = mode != M && delegation[trap_cause];
    wire [63:0] vector = trap_to_s ? stvec : mtvec;
    wire [63:0] displacement = trap_irq && vector[0] ? {58'b0, trap_cause, 2'b0} : 0;
    assign trap_target = {vector[63:2], 2'b0} + displacement;
    wire [63:0] cause = {trap_irq, 59'b0, trap_cause};

    // Decode CSR register and immediate forms. Write suppression depends on
    // the encoded source index, even when a nonzero register holds zero.
    wire [11:0] addr = insn[31:20];
    wire [2:0] funct = insn[14:12];
    wire [4:0] src = insn[19:15];
    wire csr_op = |funct[1:0];
    wire csr_write = funct[1:0] == 1 || src != 0;
    wire [63:0] operand = funct[2] ? {59'b0, src} : rs1;
    wire [63:0] next = funct[1:0] == 2 ? result | operand :
                       funct[1:0] == 3 ? result & ~operand : operand;
    wire [63:0] next_vec = {next[63:2], 1'b0, next[1:0] == 1};
    wire [63:0] next_status = XLEN_FIELDS | (next & MSTATUS_RW);
    wire tvm = mode == S && mstatus[20];
    wire [2:0] counters = mode == M ? 3'b111 :
                          mcounteren[2:0] & (mode == U ? scounteren[2:0] : 3'b111);
    reg accessible;
    always @* begin
        result = 0;
        accessible = 1;
        case (addr)
            12'h100: result = mstatus & (SSTATUS_RW | 64'h0000_0003_0000_0000);
            12'h104: result = mie & mideleg;
            12'h105: result = stvec;
            12'h106: result = scounteren;
            12'h140: result = sscratch;
            12'h141: result = sepc;
            12'h142: result = scause;
            12'h143: result = stval;
            12'h144: result = mip & mideleg;
            12'h180: begin accessible = !tvm; result = satp; end
            12'h300: result = mstatus;
            12'h301: result = MISA;
            12'h302: result = medeleg;
            12'h303: result = mideleg;
            12'h304: result = mie;
            12'h305: result = mtvec;
            12'h306: result = mcounteren;
            12'h340: result = mscratch;
            12'h341: result = mepc;
            12'h342: result = mcause;
            12'h343: result = mtval;
            12'h344: result = mip;
            12'hc00: begin accessible = counters[0]; result = cycles; end
            12'hc01: begin accessible = counters[1]; result = time_value; end
            12'hc02: begin accessible = counters[2]; result = instret; end
            12'hf11, 12'hf12, 12'hf13, 12'hf14: result = 0;
            default: accessible = 0;
        endcase
    end
    wire csr_ok = accessible && mode >= addr[9:8] && !(csr_write && addr[11:10] == 3);
    wire system_op = insn[6:0] == 7'h73;
    wire mret = insn == 32'h3020_0073 && mode == M;
    wire sret = insn == 32'h1020_0073 && (mode == M || (mode == S && !mstatus[22]));
    // No TLB. Serialize all fence scopes and discard younger fetches.
    wire fence_vma = (insn & 32'hfe00_7fff) == 32'h1200_0073 && mode != U && !tvm;
    assign vm_sync = fence_vma || (csr_op && csr_write && addr == 12'h180);
    wire wfi = insn == 32'h1050_0073 && (mode == M || (mode == S && !mstatus[21]));
    assign xret = mret || sret;
    assign return_pc = mret ? mepc : sepc;
    assign sys_fault = system_op && !(csr_op ? csr_ok : xret || fence_vma || wfi);
    assign sys_cause = insn == 32'h0000_0073 ? {2'b10, mode} :
                       insn == 32'h0010_0073 ? 4'd3 : 4'd2;

    always @(posedge clk) begin
        if (rst) begin
            cycles <= 0;
            instret <= 0;
        end else begin
            cycles <= cycles + 1;
            if (retired) instret <= instret + (retired1 ? 2 : 1);
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            mode <= M;
            satp <= 0;
            mstatus <= XLEN_FIELDS | 64'h1800;
            mie <= 0;
            ssip <= 0;
            stip <= 0;
            medeleg <= 0;
            mideleg <= 0;
            mtvec <= 0;
            stvec <= 0;
            mscratch <= 0;
            sscratch <= 0;
            mepc <= 0;
            sepc <= 0;
            mcause <= 0;
            scause <= 0;
            mtval <= 0;
            stval <= 0;
            mcounteren <= 0;
            scounteren <= 0;
        end else if (trap_valid) begin
            if (trap_to_s) begin
                mode <= S;
                sepc <= {trap_pc[63:2], 2'b0};
                scause <= cause;
                stval <= trap_tval;
                mstatus[8] <= mode == S;
                mstatus[5] <= mstatus[1];
                mstatus[1] <= 0;
            end else begin
                mode <= M;
                mepc <= {trap_pc[63:2], 2'b0};
                mcause <= cause;
                mtval <= trap_tval;
                mstatus[12:11] <= mode;
                mstatus[7] <= mstatus[3];
                mstatus[3] <= 0;
            end
        end else if (sys_commit && system_op && !sys_fault) begin
            if (mret) begin
                mode <= mstatus[12:11];
                if (mstatus[12:11] != M) mstatus[17] <= 0;
                mstatus[12:11] <= U;
                mstatus[3] <= mstatus[7];
                mstatus[7] <= 1;
            end else if (sret) begin
                mode <= mstatus[8] ? S : U;
                mstatus[17] <= 0;
                mstatus[8] <= 0;
                mstatus[1] <= mstatus[5];
                mstatus[5] <= 1;
            end else if (csr_op && csr_write) begin
                case (addr)
                    12'h100: mstatus <= (mstatus & ~SSTATUS_RW) | (next & SSTATUS_RW);
                    12'h104: mie <= (mie & ~mideleg) | (next & mideleg);
                    12'h105: stvec <= next_vec;
                    12'h106: scounteren <= next;
                    12'h140: sscratch <= next;
                    12'h141: sepc <= {next[63:2], 2'b0};
                    12'h142: scause <= next;
                    12'h143: stval <= next;
                    12'h144: if (mideleg[1]) ssip <= next[1];
                    // WARL: an unsupported MODE leaves the entire CSR unchanged.
                    12'h180: if (next[63:60] == 0 || next[63:60] == 8) satp <= next;
                    12'h300: mstatus <= {next_status[63:13],
                                         next[12:11] == 2 ? U : next[12:11], next_status[10:0]};
                    12'h302: medeleg <= next & 64'hb3ff;
                    12'h303: mideleg <= next & 64'h0222;
                    12'h304: mie <= next & 64'h0aaa;
                    12'h305: mtvec <= next_vec;
                    12'h306: mcounteren <= next;
                    12'h340: mscratch <= next;
                    12'h341: mepc <= {next[63:2], 2'b0};
                    12'h342: mcause <= next;
                    12'h343: mtval <= next;
                    12'h344: begin ssip <= next[1]; stip <= next[5]; end
                    default: ; // fixed WARL value (misa)
                endcase
            end
        end
    end
endmodule
