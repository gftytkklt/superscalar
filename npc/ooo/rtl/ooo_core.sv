// Single-hart integer prototype. All interface events are sampled on posedge.
// WIDTH limits dispatch, issue and retirement on the same implementation.
module ooo_core #(
    parameter integer ROB_DEPTH = 8,  // power of two, evaluated at 4 and 8
    parameter integer PRIVILEGED = 1, // 0 keeps the original halt-on-trap harness
    parameter [63:0] RESET_PC = 64'h3000_0000,
    parameter integer WIDTH = 2,
    parameter integer PREDICT = 1,
    parameter integer PLATFORM = 0
) (
    input  wire        clk, rst, mtip,
`ifdef OOO_EXTERNAL_TIME
    input  wire [63:0] platform_time,
`endif
    output wire [63:0] imem_addr,
    output wire        imem_ready, imem_flush, imem_bare,
    input  wire        imem_valid, imem_error,
    input  wire [31:0] imem_data, imem_data1,
    input  wire        imem_valid1,
    output wire        imem_ready1,
    output wire [63:0] imem_next,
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
    output wire        retire_valid1,
    output wire [63:0] retire_pc1, retire_data1,
    output wire [31:0] retire_insn1,
    output wire [4:0]  retire_rd1,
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

    localparam T = $clog2(ROB_DEPTH), PHYS = 32 + ROB_DEPTH, P = $clog2(PHYS);
    localparam LS_DEPTH = ROB_DEPTH >= 8 ? 4 : 2, Q = $clog2(LS_DEPTH);
    localparam [6:0] SYSTEM = 7'h73, ATOMIC = 7'h2f;
    reg [63:0] fetch_pc;
    reg halted, fetch_faulted;
    reg [T-1:0] head, tail;
    wire [T-1:0] head1 = head + 1'b1, tail1 = tail + 1'b1;
    reg [ROB_DEPTH-1:0] live, done, fault, predicted;
    reg [63:0] pc [0:ROB_DEPTH-1];
    reg [31:0] insn [0:ROB_DEPTH-1];
    reg [3:0] cause [0:ROB_DEPTH-1];
    reg [4:0] rd [0:ROB_DEPTH-1];
    reg [P-1:0] dest [0:ROB_DEPTH-1], stale [0:ROB_DEPTH-1];
    reg [Q-1:0] ls_idx [0:ROB_DEPTH-1];
    reg [ROB_DEPTH-1:0] is_mdu, is_mem, is_control;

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
    // A fault in slot 1 becomes the next head, with the older mapping saved.
    assign retire_valid1 = WIDTH == 2 && retire_valid && !is_control[head] &&
                           live[head1] && done[head1] && !fault[head1] &&
                           !is_control[head1] && !is_mem[head1];
    assign retire_pc1 = pc[head1];
    assign retire_insn1 = insn[head1];
    assign retire_rd1 = rd[head1];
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


    // With translation enabled only fetch into an empty ROB. This prevents
    // speculative walks across a change of context and leaves the D port
    // exclusively owned by either the walker or an irrevocable instruction.
    wire stop_fetch = rst || flush || halted || fetch_faulted || fence_req;
    wire walk_fetch = translate_i && !live[head];
    wire fetch_failed = walk_fetch && walk_finished && |walk_cause;
    assign imem_addr = translate_i ? walk_pa : fetch_pc;
    assign imem_bare = !translate_i;
    assign imem_flush = stop_fetch || (translate_i && !(walk_fetch && walk_finished)) || fetch_failed;
    wire fetch_error = fetch_failed || imem_error;
    wire [31:0] word0 = fetch_error ? 0 : imem_data;
    wire [4:0] rs1, rs2, rd0, rs11, rs21, rd1;
    wire memory, load, muldiv, control, memory1, load1, muldiv1, control1;
    ooo_decode #(PRIVILEGED, PLATFORM) dec0 (
        word0, rs1, rs2, rd0, memory, load, muldiv, control
    );
    ooo_decode #(PRIVILEGED, PLATFORM) dec1 (
        imem_data1, rs11, rs21, rd1, memory1, load1, muldiv1, control1
    );
    wire room, room1, lq_full, sq_full;
    assign imem_ready = !imem_flush && !live[tail] && room &&
                        (!memory || !(load ? lq_full : sq_full));
    wire dispatch = (imem_valid && imem_ready) || (!stop_fetch && fetch_failed);
    // One AGU allocation per bundle. A control transfer ends its bundle.
    assign imem_ready1 = WIDTH == 2 && imem_ready && imem_valid && !fetch_error &&
                         !translate_i && !control && !live[tail1] && room1 &&
                         !(memory1 && (memory || (load1 ? lq_full : sq_full)));
    wire dispatch1 = imem_valid1 && imem_ready1;
    wire [63:0] pc1 = fetch_pc + 4;
    wire [31:0] last = dispatch1 ? imem_data1 : word0;
    // Direct jumps and backward branches have a known target. JALR and
    // context changes always flush. Never predict a misaligned target.
    wire direct = last[6:0] == 7'h6f;
    wire predict_taken = PREDICT != 0 && !translate_i &&
                         (direct ? !last[21] :
                          last[6:0] == 7'h63 && last[31] && !last[8]);
    wire [63:0] displacement = direct ?
        {{44{last[31]}},last[19:12],last[20],last[30:21],1'b0} :
        {{52{last[31]}},last[7],last[30:25],last[11:8],1'b0};
    assign imem_next = (dispatch1 ? pc1 : fetch_pc) + (predict_taken ? displacement : 64'd4);

    wire [P-1:0] a, b, a1, b1, dst, old, dst1, old1, next_x, next_y, next_x1, next_y1;
    wire [PHYS-1:0] ready;
    wire [63:0] arg0, arg1, src1, src2, src11, src21;
    wire mdu_busy, mdu_done;
    wire [63:0] mdu_result;
    reg [T-1:0] mdu_tag;
    wire [T-1:0] selected, selected1;
    reg [T-1:0] slot, slot1;
    reg [P-1:0] x, y, x1, y1;
    reg executing, executing1;
    wire issue, issue1, advance, start;
    ooo_iq #(.DEPTH(ROB_DEPTH), .WIDTH(WIDTH)) iq (
        .clk(clk), .clear(rst || flush), .enable(advance),
        .mdu_available(!mdu_busy && !start), .head(head), .tail(tail), .ready(ready),
        .push(dispatch && !fetch_error), .push1(dispatch1),
        .control(control), .control1(control1), .muldiv(muldiv), .muldiv1(muldiv1),
        .memory(memory), .memory1(memory1), .a(a), .b(b), .a1(a1), .b1(b1),
        .issue(issue), .issue1(issue1), .slot(selected), .slot1(selected1),
        .x(next_x), .y(next_y), .x1(next_x1), .y1(next_y1)
    );
    // Cut the wakeup/select path before the PRF reads. Both execution slots
    // hold during a shared-port stall and are invalidated together on redirect.
    always @(posedge clk) begin
        if (rst || flush) begin
            executing <= 0;
            executing1 <= 0;
        end else if (advance) begin
            executing <= issue;
            executing1 <= issue1;
            if (issue) {slot,x,y} <= {selected,next_x,next_y};
            if (issue1) {slot1,x1,y1} <= {selected1,next_x1,next_y1};
        end
    end

    wire [31:0] ex_inst = insn[slot];
    wire [63:0] alu_result, target, alu_addr, result1;
    wire redirect, ex_trap, trap1;
    wire [3:0] ex_cause, cause1;
    ooo_execute execute (
        .insn(ex_inst), .pc(pc[slot]), .src1(src1), .src2(src2),
        .result(alu_result), .target(target), .addr(alu_addr),
        .redirect(redirect), .trap(ex_trap), .cause(ex_cause)
    );
    ooo_execute execute1 (
        .insn(insn[slot1]), .pc(pc[slot1]), .src1(src11), .src2(src21),
        .result(result1), .target(), .addr(), .redirect(), .trap(trap1), .cause(cause1)
    );

    // Lane 0 prepares memory operands before the head. Neither queue can
    // launch a transaction until the matching ROB entry is irrevocable.
    wire lq_active, sq_active, fast_done, mem_done;
    wire [Q-1:0] lq_alloc, sq_alloc;
    wire [63:0] lq_va, sq_va, sq_data;
    wire [3:0] lq_fault, sq_fault;
    wire mem_push = (dispatch && memory) || (dispatch1 && memory1);
    wire load_push = (dispatch && load) || (dispatch1 && load1);
    wire [T-1:0] owner = memory ? tail : tail1;
    wire prepare = advance && executing && is_mem[slot];
    wire agu_load = ex_inst[6:0] == 7'h03;
    wire [3:0] agu_fault = ex_trap ? ex_cause : 0;
    wire [Q-1:0] ls_idx_slot = ls_idx[slot];
    ooo_lsq #(.DEPTH(LS_DEPTH), .T(T)) lq (
        .clk(clk), .clear(rst || flush), .push(load_push), .owner(owner), .head(head),
        .full(lq_full), .alloc(lq_alloc), .fill(prepare && agu_load), .index(ls_idx_slot),
        .address(alu_addr), .data(64'b0), .fault(agu_fault), .pop(lq_active && mem_done),
        .active(lq_active), .va(lq_va), .rhs(), .cause(lq_fault)
    );
    ooo_lsq #(.DEPTH(LS_DEPTH), .T(T)) sq (
        .clk(clk), .clear(rst || flush), .push(mem_push && !load_push), .owner(owner), .head(head),
        .full(sq_full), .alloc(sq_alloc), .fill(prepare && !agu_load), .index(ls_idx_slot),
        .address(ex_inst[6:0] == ATOMIC ? src1 : alu_addr), .data(src2), .fault(agu_fault),
        .pop(sq_active && mem_done), .active(sq_active), .va(sq_va), .rhs(sq_data), .cause(sq_fault)
    );
    wire servicing = (lq_active || sq_active) && !mdu_busy;
    wire [31:0] inst = servicing ? retire_insn : ex_inst;
    wire [63:0] va = lq_active ? lq_va : sq_va;
    wire [3:0] pre_fault = lq_active ? lq_fault : sq_fault;
    wire mem_issue = !rst && !flush && servicing;
    wire exec = !rst && !flush && !servicing && !mdu_done && executing;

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
            .clk(clk), .rst(rst), .mtip(mtip), .retired(retire_valid), .retired1(retire_valid1), .sys_commit(sys_commit),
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

    assign start = exec && is_mdu[slot];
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
    wire need_walk = translate_d && mem_issue && !(atomic_op ? atomic_pre_fault : |pre_fault);
    wire data_fault = need_walk && walk_finished && |walk_cause;
    wire data_go = mem_issue && (!need_walk || (walk_finished && !data_fault));
    wire [63:0] data_addr = translate_d ? {walk_pa[63:12], va[11:0]} : va;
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
        .insn(inst), .addr(data_addr), .rhs(sq_data), .rdata(dmem_rdata),
        .pre_fault(atomic_pre_fault), .match_lr(match_lr),
        .ready(dmem_ready), .error(dmem_error),
        .request(atomic_request), .write(atomic_write), .done(atomic_done),
        .wdata(atomic_data), .result(atomic_result), .cause(atomic_cause)
    );
    wire explicit_request = atomic_op ? atomic_request : data_go && !(|pre_fault);
    assign dmem_addr = walk_request ? walk_addr : data_addr;
    assign dmem_valid = walk_request || explicit_request;
    assign dmem_write = walk_request ? walk_write : atomic_op ? atomic_write : explicit_request && inst[5];
    assign dmem_size = walk_request ? 2'd3 : inst[13:12];
    assign dmem_wdata = walk_request ? walk_wdata : atomic_op ? atomic_data : sq_data;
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

    // A returning M operation takes write port 0. Hold both ALU results.
    wire sync_i = PLATFORM != 0 && ex_inst[6:0] == 7'h0f && ex_inst[14:12] == 1;
    assign fence_req = exec && sync_i && !mdu_busy;
    assign advance = !rst && !flush && !servicing && !mdu_done &&
                     !(executing && sync_i && !(fence_req && fence_ready));
    wire integer_done = advance && executing && !is_mdu[slot] && !is_mem[slot];
    assign mem_done = data_fault || (atomic_op ? atomic_done :
                      data_go && (|pre_fault || dmem_ready));
    assign fast_done = integer_done || mem_done;
    wire exec_fault = servicing ? data_fault || (atomic_op ? |atomic_cause : |pre_fault || mem_fault) :
                      !sync_i && (sys_issue ? sys_fault : ex_trap);
    wire [3:0] exec_cause = data_fault ? walk_cause : sys_issue ? sys_cause : atomic_op ? atomic_cause :
                            mem_fault ? (dmem_write ? 4'd7 : 4'd5) : servicing ? pre_fault : ex_cause;
    wire [63:0] exec_result = sys_issue ? sys_result : atomic_op ? atomic_result :
                              servicing ? load_result : alu_result;
    wire [T-1:0] wb = mdu_done ? mdu_tag : servicing ? head : slot;
    assign complete_valid = fast_done || (mdu_done && !rst && !flush);
    assign complete_pc = pc[wb];
    wire complete1 = advance && executing1;

    // Name the memory read ports before parameterized module boundaries
    // for Yosys 0.33 hierarchy derivation.
    wire [P-1:0] dest_wb = dest[wb], dest_slot1 = dest[slot1];
    wire [P-1:0] dest_head = dest[head], dest_head1 = dest[head1];
    wire [P-1:0] stale_head = stale[head], stale_head1 = stale[head1];
    ooo_rename #(.PHYS(PHYS)) rename (
        .clk(clk), .rst(rst), .flush(flush), .push(dispatch), .push1(dispatch1),
        .rs1(rs1), .rs2(rs2), .rd(rd0), .rs11(rs11), .rs21(rs21), .rd1(rd1),
        .a(a), .b(b), .dst(dst), .old(old), .a1(a1), .b1(b1), .dst1(dst1), .old1(old1),
        .room(room), .room1(room1), .ready(ready),
        .x(x), .y(y), .x1(x1), .y1(y1), .src1(src1), .src2(src2), .src11(src11), .src21(src21),
        .wb(complete_valid), .wb1(complete1), .tag(dest_wb), .tag1(dest_slot1),
        .result(mdu_done ? mdu_result : exec_result), .result1(result1),
        .retire(retire_valid), .retire1(retire_valid1), .arch(retire_rd), .arch1(retire_rd1),
        .cur(dest_head), .prev(stale_head), .cur1(dest_head1), .prev1(stale_head1),
        .data(retire_data), .data1(retire_data1), .arg0(arg0), .arg1(arg1)
    );

`ifdef VERILATOR
    assign kill_mdu = flush && mdu_busy && !mdu_done;
    reg [63:0] seq [0:ROB_DEPTH-1];
    reg [63:0] serial;
    wire [63:0] issue_pc = pc[selected], issue_pc1 = pc[selected1];
    wire [63:0] issue_seq = seq[selected], issue_seq1 = seq[selected1];
    wire [63:0] retire_seq = seq[head], retire_seq1 = seq[head1];
    initial assert (ROB_DEPTH >= 2 && (1 << T) == ROB_DEPTH && (WIDTH == 1 || WIDTH == 2));
    always @(posedge clk) begin
        if (rst) serial <= 0;
        else if (dispatch) begin
            seq[tail] <= serial;
            if (dispatch1) seq[tail1] <= serial + 1;
            serial <= serial + (dispatch1 ? 2 : 1);
        end
    end
    always @(posedge clk) if (!rst) begin
        if (trap_valid) assert (!retire_valid && !retire_valid1 && !sys_commit && !dmem_valid);
        if (exec && sys_issue) assert (slot == head);
        if (complete_valid) assert (live[wb] && !done[wb]);
        if (complete1) assert (live[slot1] && !done[slot1] && (!complete_valid || wb != slot1));
        if (start) assert (!mdu_busy && !ex_trap);
        if (explicit_request) assert (servicing && !mdu_busy && !walk_busy);
        if (walk_busy) assert (!trap_valid && (walk_fetch || need_walk));
        if (mdu_busy) assert (live[mdu_tag] && is_mdu[mdu_tag] && !done[mdu_tag]);
        if (redirect_pending) assert (retire_valid && is_control[head]);
        if (lq_active || sq_active) assert (live[head] && is_mem[head] && !(lq_active && sq_active));
        if (issue) assert (live[selected] && !done[selected]);
        if (issue1) assert (live[selected1] && !done[selected1] && issue_seq < issue_seq1);
    end
`endif

    always @(posedge clk) begin
        after_retire <= retire_valid;
        if (rst || flush) begin
            live <= 0;
            done <= 0;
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
                if (retire_valid1) live[head1] <= 0;
                head <= retire_valid1 ? head1 + 1'b1 : head1;
            end
            if (dispatch) begin
                fetch_pc <= imem_next;
                live[tail] <= 1;
                done[tail] <= fetch_error;
                if (fetch_error) begin
                    fetch_faulted <= 1;
                    fault[tail] <= 1;
                    cause[tail] <= fetch_failed ? walk_cause : 4'd1;
                end
                pc[tail] <= fetch_pc;
                insn[tail] <= word0;
                rd[tail] <= rd0;
                dest[tail] <= dst;
                stale[tail] <= old;
                ls_idx[tail] <= load ? lq_alloc : sq_alloc;
                is_mdu[tail] <= muldiv;
                is_mem[tail] <= memory;
                is_control[tail] <= control;
                predicted[tail] <= !dispatch1 && predict_taken;
                tail <= dispatch1 ? tail1 + 1'b1 : tail1;
            end
            if (dispatch1) begin
                live[tail1] <= 1;
                done[tail1] <= 0;
                pc[tail1] <= pc1;
                insn[tail1] <= imem_data1;
                rd[tail1] <= rd1;
                dest[tail1] <= dst1;
                stale[tail1] <= old1;
                ls_idx[tail1] <= load1 ? lq_alloc : sq_alloc;
                is_mdu[tail1] <= muldiv1;
                is_mem[tail1] <= memory1;
                is_control[tail1] <= control1;
                predicted[tail1] <= predict_taken;
            end
            if (start) mdu_tag <= slot;
            if (integer_done && sys_issue) sys_operand <= src1;
            if (fast_done && exec_fault && (servicing || exec_cause == 0))
                bad_addr <= servicing ? va : target;
            if (complete_valid) begin
                done[wb] <= 1;
                fault[wb] <= !mdu_done && exec_fault;
                cause[wb] <= exec_cause;
                if (integer_done && !exec_fault &&
                    (sys_issue ? (xret || vm_sync) : (redirect != predicted[slot]) || sync_i)) begin
                    redirect_pending <= 1;
                    redirect_pc <= sys_issue && xret ? return_pc :
                                   !sys_issue && redirect ? target : retire_pc + 4;
                end
            end
            if (complete1) begin
                done[slot1] <= 1;
                fault[slot1] <= trap1;
                cause[slot1] <= cause1;
            end
        end
    end
endmodule
