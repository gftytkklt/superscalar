// Single-hart integer prototype. All interface events are sampled on posedge.
// A slot is both a reservation station and a speculative destination register.
module ooo_core #(
    parameter integer ROB_DEPTH = 8,  // power of two, evaluated at 4 and 8
    parameter integer PRIVILEGED = 1, // 0 keeps the original halt-on-trap harness
    parameter [63:0] RESET_PC = 64'h3000_0000,
    parameter integer PLATFORM = 0
) (
    input  wire        clk, rst, mtip,
`ifdef OOO_EXTERNAL_TIME
    input  wire [63:0] platform_time,
`endif
    output wire [63:0] imem_addr,
    output wire        imem_ready, imem_flush,
    input  wire        imem_valid, imem_error,
    input  wire [31:0] imem_data,
    output wire        fence_req, dmem_machine,
    input  wire        fence_ready,

    output wire        dmem_valid, dmem_write,
    output wire [1:0]  dmem_size,
    output wire [63:0] dmem_addr, dmem_wdata,
    input  wire        dmem_ready, dmem_error,
    input  wire [63:0] dmem_rdata,

    output wire        retire_valid,
    output wire [63:0] retire_pc, retire_data,
    output wire [31:0] retire_insn,
    output wire [4:0]  retire_rd,
    output wire        trap_valid,
    output wire [3:0]  trap_cause,
    output wire [63:0] trap_pc, trap_tval, trap_target,
    output wire        trap_irq, trap_to_s,
    output wire [1:0]  priv_mode,
`ifdef VERILATOR
    output wire        kill_mdu,
`endif
    output wire        complete_valid,
    output wire [63:0] complete_pc
);
    localparam T = $clog2(ROB_DEPTH);
    localparam [6:0] LOAD = 7'h03, STORE = 7'h23, ATOMIC = 7'h2f, BRANCH = 7'h63,
        JAL = 7'h6f, JALR = 7'h67, LUI = 7'h37, AUIPC = 7'h17,
        OP = 7'h33, OP_W = 7'h3b, OP_IMM = 7'h13, OP_IMM_W = 7'h1b, SYSTEM = 7'h73;

    reg [63:0] fetch_pc;
    reg halted, fetch_faulted;
    reg [T-1:0] head, tail;
    reg [ROB_DEPTH-1:0] live, done, fault;
    reg [63:0] pc [0:ROB_DEPTH-1];
    reg [31:0] insn [0:ROB_DEPTH-1];
    reg [63:0] value [0:ROB_DEPTH-1];
    reg [3:0] cause [0:ROB_DEPTH-1];
    reg [4:0] rd [0:ROB_DEPTH-1];
    reg [ROB_DEPTH-1:0] is_mdu, is_mem, is_control;
    reg [T-1:0] tag1 [0:ROB_DEPTH-1], tag2 [0:ROB_DEPTH-1];
    reg [ROB_DEPTH-1:0] tagged1, tagged2;

    reg [63:0] gpr [0:31];
    reg [31:0] written, mapped;
    reg [T-1:0] latest [0:31];

    // Only a control transfer at the head can redirect. Its target is held
    // through retirement, so there is no per-slot target RAM or branch map.
    reg redirect_pending;
    reg [63:0] redirect_pc;
    // Interrupts may preempt speculative completions, never an irrevocable
    // head operation. The cycle after retirement sees committed CSR changes.
    reg after_retire;
    wire irq_pending;
    wire [3:0] irq_code;
    wire vm_sync, translate_i, translate_d, data_user, sum, mxr;
    wire [43:0] root_ppn;
    wire walk_busy, walk_finished, walk_request, walk_write;
    wire [63:0] walk_pa, walk_addr, walk_wdata;
    wire [3:0] walk_cause;
    // A fetch walk has no ROB entry. Let its physical transfers finish
    // before interrupting, then discard the unconsumed translation.
    assign trap_irq = !rst && irq_pending && !walk_busy && (after_retire || !live[head]);
    wire head_done = !rst && !trap_irq && live[head] && done[head];
    assign retire_valid = head_done && !fault[head];
    assign retire_pc = pc[head];
    assign retire_insn = insn[head];
    assign retire_data = value[head];
    assign retire_rd = rd[head];
    assign trap_valid = trap_irq || (head_done && fault[head]);
    assign trap_pc = live[head] ? pc[head] : fetch_pc;
    assign trap_cause = trap_irq ? irq_code : cause[head];
    // Only the head can produce an address fault. Other payloads can be
    // reconstructed from the ROB even for an early, speculative exception.
    reg [63:0] bad_addr;
    assign trap_tval = trap_irq ? 0 :
                       trap_cause == 2 ? {32'b0, retire_insn} :
                       trap_cause == 1 || trap_cause == 3 || trap_cause == 12 ? trap_pc :
                       trap_cause == 0 || trap_cause[3:2] == 2'b01 ||
                       trap_cause == 13 || trap_cause == 15 ? bad_addr : 0;
    wire flush = trap_valid || (retire_valid && redirect_pending);
    wire commit_write = retire_valid && retire_rd != 0;

    // Dispatch. A just-retired producer will be in the architectural file
    // before this instruction can issue, including on a simultaneous WAW.
    // With translation enabled only fetch into an empty ROB. This prevents
    // speculative walks across a change of context and leaves the D port
    // exclusively owned by either the walker or an irrevocable instruction.
    wire stop_fetch = rst || flush || halted || fetch_faulted || fence_req;
    wire walk_fetch = translate_i && !live[head];
    wire fetch_failed = walk_fetch && walk_finished && |walk_cause;
    assign imem_addr = translate_i ? walk_pa : fetch_pc;
    assign imem_flush = stop_fetch || (translate_i && !(walk_fetch && walk_finished)) || fetch_failed;
    assign imem_ready = !imem_flush && !live[tail];
    wire dispatch = (imem_valid && imem_ready) || (!stop_fetch && fetch_failed);
    wire fetch_error = fetch_failed || imem_error;
    // A failed fetch carries no instruction bits or register dependencies.
    // Its completed ROB slot can be squashed by an older branch or exception.
    wire [6:0] op = fetch_error ? 7'b0 : imem_data[6:0];
    wire [4:0] rs1 = imem_data[19:15], rs2 = imem_data[24:20];
    wire reg_op = op == OP || op == OP_W;
    wire immediate = op == OP_IMM || op == OP_IMM_W;
    wire memory = op == LOAD || op == STORE || op == ATOMIC;
    wire fence_i = PLATFORM != 0 && op == 7'h0f && imem_data[14:12] == 1;
    wire system_op = PRIVILEGED != 0 && op == SYSTEM;
    wire csr = system_op && |imem_data[13:12];
    wire use1 = reg_op || immediate || memory || op == BRANCH || op == JALR ||
                (csr && !imem_data[14]);
    wire use2 = reg_op || op == STORE || op == ATOMIC || op == BRANCH;
    wire writes_rd = reg_op || immediate || op == LOAD || op == ATOMIC || op == LUI || csr ||
                     op == AUIPC || op == JAL || op == JALR;
    wire [4:0] dest = writes_rd ? imem_data[11:7] : 5'd0;
    wire muldiv = reg_op && imem_data[31:25] == 7'd1 &&
                  (op == OP || imem_data[14:12] == 0 || imem_data[14]);

    // Oldest ready first. The two fixed-priority scans split at the head.
    // A returning M operation owns the single completion port for this cycle.
    wire mdu_busy, mdu_done;
    wire [63:0] mdu_result;
    reg [T-1:0] mdu_tag;
    wire [ROB_DEPTH-1:0] eligible;
    for (genvar i = 0; i < ROB_DEPTH; i = i + 1) begin : select_ready
        assign eligible[i] = live[i] && !done[i] &&
            (!tagged1[i] || done[tag1[i]]) && (!tagged2[i] || done[tag2[i]]) &&
            (!(is_control[i] || is_mem[i]) || head == i) &&
            (!(is_mdu[i] || is_mem[i]) || !mdu_busy);
    end
    wire [ROB_DEPTH-1:0] upper = eligible & ({ROB_DEPTH{1'b1}} << head);
    wire [ROB_DEPTH-1:0] candidates = |upper ? upper : eligible;
    reg [T-1:0] slot;
    always @* begin
        slot = 0;
        for (integer k = ROB_DEPTH-1; k >= 0; k = k-1)
            if (candidates[k]) slot = k[T-1:0];
    end
    wire issue = !rst && !flush && !mdu_done && |candidates;
    wire [31:0] inst = insn[slot];
    wire [4:0] a = inst[19:15], b = inst[24:20];
    wire [63:0] src1 = tagged1[slot] ? value[tag1[slot]] : (written[a] ? gpr[a] : 64'b0);
    wire [63:0] src2 = tagged2[slot] ? value[tag2[slot]] : (written[b] ? gpr[b] : 64'b0);
    wire [63:0] alu_result, target, alu_addr;
    wire redirect, ex_trap;
    wire [3:0] ex_cause;
    ooo_execute execute (
        .insn(inst), .pc(pc[slot]), .src1(src1), .src2(src2),
        .result(alu_result), .target(target), .addr(alu_addr),
        .redirect(redirect), .trap(ex_trap), .cause(ex_cause)
    );

    // SYSTEM instructions execute at the head. The read result uses the
    // normal result port. Only retirement can change a CSR or return mode.
    wire sys_issue = PRIVILEGED != 0 && inst[6:0] == SYSTEM;
    wire sys_commit = PRIVILEGED != 0 && retire_valid && retire_insn[6:0] == SYSTEM;
    reg [63:0] sys_operand;
    wire [63:0] sys_result, return_pc;
    wire sys_fault, xret;
    wire [3:0] sys_cause;
    if (PRIVILEGED != 0) begin : with_priv
        ooo_priv priv (
            .clk(clk), .rst(rst), .mtip(mtip), .retired(retire_valid), .sys_commit(sys_commit),
`ifdef OOO_EXTERNAL_TIME
            .platform_time(platform_time),
`endif
            .insn(retire_insn), .rs1(sys_commit ? sys_operand : src1),
            .trap_valid(trap_valid), .trap_irq(trap_irq), .trap_cause(trap_cause),
            .trap_pc(trap_pc), .trap_tval(trap_tval), .trap_target(trap_target),
            .trap_to_s(trap_to_s), .mode(priv_mode), .result(sys_result),
            .sys_fault(sys_fault), .sys_cause(sys_cause), .xret(xret), .return_pc(return_pc),
            .vm_sync(vm_sync), .translate_i(translate_i), .translate_d(translate_d),
            .data_machine(dmem_machine),
            .root_ppn(root_ppn), .data_user(data_user), .sum(sum), .mxr(mxr),
            .irq_pending(irq_pending), .irq_code(irq_code)
        );
    end else begin : bare
        assign priv_mode = 2'b11;
        assign dmem_machine = 1'b1;
        assign {vm_sync, translate_i, translate_d, root_ppn, data_user, sum, mxr} = 0;
        assign {sys_result, return_pc, trap_target} = 0;
        assign {sys_fault, xret, irq_pending, trap_to_s, sys_cause, irq_code} = 0;
    end

    wire start = issue && is_mdu[slot];
    ooo_mdu mdu (
        .clk(clk), .rst(rst || flush), .start(start), .insn(inst),
        .src1(src1), .src2(src2), .busy(mdu_busy), .done(mdu_done), .result(mdu_result)
    );

    // The oldest load/store owns selection until ready. No M operation can
    // still be returning once a request is visible. Data is right justified.
    wire atomic_op = inst[6:0] == ATOMIC;
    wire atomic_request, atomic_write, atomic_done, atomic_pre_fault, match_lr;
    wire [63:0] atomic_data, atomic_result;
    wire [3:0] atomic_cause;
    wire [63:0] va = atomic_op ? src1 : alu_addr;
    wire mem_issue = issue && is_mem[slot];
    wire need_walk = translate_d && mem_issue && !(atomic_op ? atomic_pre_fault : ex_trap);
    wire data_fault = need_walk && walk_finished && |walk_cause;
    wire data_go = mem_issue && (!need_walk || (walk_finished && !data_fault));
    wire [63:0] data_addr = translate_d ? {walk_pa[63:12], va[11:0]} : va;
    wire fast_done;
    ooo_sv39 #(.PLATFORM(PLATFORM)) walker (
        .clk(clk), .rst(rst), .root_ppn(root_ppn),
        .access_size(inst[13:12]),
        .start((walk_fetch && !stop_fetch) || need_walk),
        .consume(flush || (walk_fetch ? dispatch : fast_done)),
        .va(walk_fetch ? fetch_pc : va), .fetch(walk_fetch),
        .store(!walk_fetch && (atomic_op ? inst[31:27] != 2 : inst[5])),
        .atomic(atomic_op), .sc(atomic_op && inst[31:27] == 3), .match_lr(match_lr),
        .user_mode(walk_fetch ? priv_mode == 0 : data_user), .sum(sum), .mxr(mxr),
        .busy(walk_busy), .finished(walk_finished), .pa(walk_pa), .cause(walk_cause),
        .request(walk_request), .write(walk_write), .addr(walk_addr), .wdata(walk_wdata),
        .ready(dmem_ready), .error(dmem_error), .rdata(dmem_rdata)
    );
    // Trap entry and xRET clear the reservation. Ordinary redirects keep it.
    wire clear_lr = trap_valid || (sys_commit && xret);
    ooo_atomic #(.PLATFORM(PLATFORM)) atomic_unit (
        .clk(clk), .rst(rst || clear_lr), .active(data_go && atomic_op),
        .store_done(data_go && !atomic_op && dmem_write && dmem_ready && !dmem_error),
        .insn(inst), .addr(data_addr), .rhs(src2), .rdata(dmem_rdata),
        .pre_fault(atomic_pre_fault), .match_lr(match_lr),
        .ready(dmem_ready), .error(dmem_error),
        .request(atomic_request), .write(atomic_write), .done(atomic_done),
        .wdata(atomic_data), .result(atomic_result), .cause(atomic_cause)
    );
    wire explicit_request = atomic_op ? atomic_request : data_go && !ex_trap;
    assign dmem_addr = walk_request ? walk_addr : data_addr;
    assign dmem_valid = walk_request || explicit_request;
    assign dmem_write = walk_request ? walk_write : atomic_op ? atomic_write : explicit_request && inst[5];
    assign dmem_size = walk_request ? 2'd3 : inst[13:12];
    assign dmem_wdata = walk_request ? walk_wdata : atomic_op ? atomic_data : src2;
    wire mem_fault = explicit_request && dmem_ready && dmem_error;
    reg [63:0] load_result;
    always @* begin
        case (dmem_size)
            0: load_result = {{56{!inst[14] && dmem_rdata[7]}}, dmem_rdata[7:0]};
            1: load_result = {{48{!inst[14] && dmem_rdata[15]}}, dmem_rdata[15:0]};
            2: load_result = {{32{!inst[14] && dmem_rdata[31]}}, dmem_rdata[31:0]};
            default: load_result = dmem_rdata;
        endcase
    end

    // FENCE.I owns the head until both caches finish. Keep the request
    // asserted and discard prefetched instructions before refetching PC+4.
    wire sync_i = PLATFORM != 0 && inst[6:0] == 7'h0f && inst[14:12] == 1;
    assign fence_req = issue && sync_i && !mdu_busy;
    assign fast_done = sync_i ? fence_req && fence_ready : data_fault || (atomic_op ? atomic_done :
                       issue && !is_mdu[slot] && (!is_mem[slot] || (data_go && (ex_trap || dmem_ready))));
    wire exec_fault = !sync_i && (data_fault || (sys_issue ? sys_fault :
                      atomic_op ? |atomic_cause : ex_trap || mem_fault));
    wire [3:0] exec_cause = data_fault ? walk_cause : sys_issue ? sys_cause : atomic_op ? atomic_cause :
                            mem_fault ? (dmem_write ? 4'd7 : 4'd5) : ex_cause;
    wire [63:0] exec_result = sys_issue ? sys_result : atomic_op ? atomic_result :
                              dmem_valid ? load_result : alu_result;
    wire [T-1:0] wb = mdu_done ? mdu_tag : slot;
    assign complete_valid = fast_done || (mdu_done && !rst && !flush);
    assign complete_pc = pc[wb];

`ifdef VERILATOR
    assign kill_mdu = flush && mdu_busy && !mdu_done;
    initial assert (ROB_DEPTH >= 2 && (1 << T) == ROB_DEPTH);
    always @(posedge clk) if (!rst) begin
        assert (!written[0] && !mapped[0]);
        if (trap_valid) assert (!commit_write && !sys_commit && !dmem_valid);
        if (issue && sys_issue) assert (slot == head);
        if (complete_valid) assert (live[wb] && !done[wb]);
        if (start) assert (!mdu_busy && !ex_trap);
        if (explicit_request) assert (slot == head && !mdu_busy && !walk_busy);
        if (walk_busy) assert (!trap_valid && (walk_fetch || (need_walk && slot == head)));
        if (mdu_busy) assert (live[mdu_tag] && is_mdu[mdu_tag] && !done[mdu_tag]);
        if (redirect_pending) assert (retire_valid && is_control[head]);
        for (integer j = 0; j < ROB_DEPTH; j = j+1) begin
            if (live[j] && tagged1[j]) assert (live[tag1[j]] && rd[tag1[j]] == insn[j][19:15]);
            if (live[j] && tagged2[j]) assert (live[tag2[j]] && rd[tag2[j]] == insn[j][24:20]);
        end
    end
`endif

    always @(posedge clk) begin
        after_retire <= retire_valid;
        if (rst || flush) begin
            live <= 0;
            done <= 0;
            mapped <= 0;
            head <= 0;
            tail <= 0;
            redirect_pending <= 0;
            halted <= !rst && trap_valid && PRIVILEGED == 0;
            fetch_faulted <= 0;
            fetch_pc <= rst ? RESET_PC : !trap_valid ? redirect_pc :
                        PRIVILEGED != 0 ? trap_target : fetch_pc;
        end else begin
            if (retire_valid) begin
                live[head] <= 0;
                head <= head + 1'b1;
                if (commit_write && latest[retire_rd] == head)
                    mapped[retire_rd] <= 0;
                // Older producers retire before their slots are recycled.
                // No younger writer can commit ahead of a consumer.
                for (integer j = 0; j < ROB_DEPTH; j = j+1) begin
                    if (tag1[j] == head) tagged1[j] <= 0;
                    if (tag2[j] == head) tagged2[j] <= 0;
                end
            end

            if (dispatch) begin
                fetch_pc <= fetch_pc + 4;
                live[tail] <= 1;
                done[tail] <= fetch_error;
                if (fetch_error) begin
                    fetch_faulted <= 1;
                    fault[tail] <= 1;
                    cause[tail] <= fetch_failed ? walk_cause : 4'd1;
                end
                pc[tail] <= fetch_pc;
                insn[tail] <= fetch_error ? 32'b0 : imem_data;
                rd[tail] <= dest;
                is_mdu[tail] <= muldiv;
                is_mem[tail] <= memory;
                is_control[tail] <= op == BRANCH || op == JAL || op == JALR || system_op || fence_i;
                tag1[tail] <= latest[rs1];
                tag2[tail] <= latest[rs2];
                tagged1[tail] <= use1 && mapped[rs1] && !(retire_valid && latest[rs1] == head);
                tagged2[tail] <= use2 && mapped[rs2] && !(retire_valid && latest[rs2] == head);
                if (dest != 0) begin
                    mapped[dest] <= 1;
                    latest[dest] <= tail;
                end
                tail <= tail + 1'b1;
            end

            if (start) mdu_tag <= slot;
            if (fast_done && sys_issue) sys_operand <= src1;
            if (fast_done && exec_fault && (is_mem[slot] || exec_cause == 0))
                bad_addr <= is_mem[slot] ? va : target;
            if (complete_valid) begin
                done[wb] <= 1;
                fault[wb] <= !mdu_done && exec_fault;
                cause[wb] <= exec_cause;
                value[wb] <= mdu_done ? mdu_result : exec_result;
                if (fast_done && !exec_fault && (sys_issue ? (xret || vm_sync) : redirect || sync_i)) begin
                    redirect_pending <= 1;
                    redirect_pc <= sync_i || (sys_issue && vm_sync) ? retire_pc + 4 :
                                   sys_issue ? return_pc : target;
                end
            end
        end
        // A taken JAL/JALR still commits its own link during recovery.
        if (rst) written <= 0;
        else if (commit_write) begin
            written[retire_rd] <= 1;
            gpr[retire_rd] <= retire_data;
        end
    end
endmodule
