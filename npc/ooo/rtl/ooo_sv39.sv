// One walk at a time. The owner keeps its privilege, instruction and VA
// stable until consume. All PTE transfers use the same physical D port as
// explicit accesses, so dirty cache lines are visible without a writeback.
module ooo_sv39 #(
    parameter integer PLATFORM = 0
) (
    input  wire        clk, rst, start, consume,
    input  wire [43:0] root_ppn,
    input  wire [63:0] va,
    input  wire [1:0]  access_size,
    input  wire        fetch, store, atomic, sc, match_lr, user_mode, sum, mxr,
    output wire        busy, finished,
    output wire [63:0] pa,
    output reg  [3:0]  cause,

    output wire        request, write,
    output wire [63:0] addr, wdata,
    input  wire        ready, error,
    input  wire [63:0] rdata
);
    localparam [2:0] IDLE = 0, READ = 1, CHECK = 2, UPDATE = 3, RESULT = 4;
    reg [2:0] state;
    reg [1:0] level;
    reg [43:0] table_ppn;
    reg [63:0] pte;
    assign busy = state == READ || state == CHECK || state == UPDATE;
    assign finished = state == RESULT;

    wire [8:0] vpn = level == 2 ? va[38:30] : level == 1 ? va[29:21] : va[20:12];
    assign addr = {8'b0, table_ppn, vpn, 3'b0};
    wire table_ram, table_flash;
    ooo_ram_map #(.PLATFORM(PLATFORM)) table_region (
        .addr(addr), .allowed(table_ram), .flash(table_flash), .executable(), .uart()
    );
    wire readable = table_ram || table_flash;
    // A synchronous reset can coincide with ready on a stalled transfer.
    assign write = !rst && state == UPDATE;
    assign request = (!rst && state == READ && readable) || write;

    wire [3:0] page_fault = fetch ? 4'd12 : store ? 4'd15 : 4'd13;
    wire [3:0] access_fault = fetch ? 4'd1 : store ? 4'd7 : 4'd5;
    wire invalid = !pte[0] || (!pte[1] && pte[2]) || |pte[63:54];
    wire leaf = pte[1] || pte[3];
    wire bad_pointer = level == 0 || pte[4] || |pte[7:6];
    wire misaligned = (level == 2 && |pte[27:10]) || (level == 1 && |pte[18:10]);
    wire mode_ok = user_mode ? pte[4] : !pte[4] || (!fetch && sum);
    wire op_ok = fetch ? pte[3] : store ? pte[2] : pte[1] || (mxr && pte[3]);

    assign pa = {8'b0, pte[53:28], level == 2 ? va[29:21] : pte[27:19],
                 level != 0 ? va[20:12] : pte[18:10], va[11:0]};
    wire ram, flash, executable, uart;
    ooo_ram_map #(.PLATFORM(PLATFORM)) target_region (
        .addr(pa), .allowed(ram), .flash(flash), .executable(executable), .uart(uart)
    );
    // Only explicit byte accesses can reach the UART. The timer is M-only.
    wire target_ok = fetch ? executable : ram ||
                     (!atomic && ((flash && !store) || (uart && access_size == 0)));

    // SC always checks W. Only an actual write sets D. No other writer can
    // interleave between the PTE read and update in this single-hart system.
    wire dirty = store && (!sc || match_lr);
    assign wdata = pte | 64'h40 | (dirty ? 64'h80 : 0);
    wire update_ad = !pte[6] || (dirty && !pte[7]);

    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            cause <= 0;
        end else case (state)
            IDLE: if (start) begin
                level <= 2;
                table_ppn <= root_ppn;
                if (va[63:39] != {25{va[38]}}) begin
                    cause <= page_fault;
                    state <= RESULT;
                end else begin
                    cause <= 0;
                    state <= READ;
                end
            end
            READ: if (!readable || (ready && error)) begin
                cause <= access_fault;
                state <= RESULT;
            end else if (ready) begin
                pte <= rdata;
                state <= CHECK;
            end
            CHECK: begin
                if (invalid || (!leaf && bad_pointer) ||
                    (leaf && (misaligned || !mode_ok || !op_ok))) begin
                    cause <= page_fault;
                    state <= RESULT;
                end else if (!leaf) begin
                    level <= level - 1'b1;
                    table_ppn <= pte[53:10];
                    state <= READ;
                end else if (!target_ok || (update_ad && !table_ram)) begin
                    cause <= access_fault;
                    state <= RESULT;
                end else state <= update_ad ? UPDATE : RESULT;
            end
            UPDATE: if (ready) begin
                if (error) cause <= access_fault;
                state <= RESULT;
            end
            RESULT: if (consume) state <= IDLE;
            default: state <= IDLE;
        endcase
    end
endmodule
