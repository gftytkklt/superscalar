// Decode register use even for instructions which can later fault. No
// architectural effect occurs until the corresponding ROB entry retires.
module ooo_decode #(
    parameter integer PRIVILEGED = 1,
    parameter integer PLATFORM = 0
) (
    input wire [31:0] inst,
    output wire [4:0] rs1, rs2, rd,
    output wire mem, load, mdu, control
);
    wire [6:0] op = inst[6:0];
    wire reg_op = op == 7'h33 || op == 7'h3b;
    wire immediate = op == 7'h13 || op == 7'h1b;
    wire sys = PRIVILEGED != 0 && op == 7'h73;
    wire csr = sys && |inst[13:12];
    wire atomic_op = op == 7'h2f;
    wire branch = op == 7'h63;
    wire jalr = op == 7'h67;
    wire jump = jalr || op == 7'h6f;
    assign load = op == 7'h03;
    assign mem = load || op == 7'h23 || atomic_op;
    assign mdu = reg_op && inst[31:25] == 1 &&
                 (op == 7'h33 || inst[14:12] == 0 || inst[14]);
    assign control = branch || jump || sys ||
                     (PLATFORM != 0 && op == 7'h0f && inst[14:12] == 1);
    assign rs1 = reg_op || immediate || mem || branch || jalr || (csr && !inst[14]) ?
                 inst[19:15] : 0;
    assign rs2 = reg_op || op == 7'h23 || atomic_op || branch ? inst[24:20] : 0;
    assign rd = reg_op || immediate || load || atomic_op || csr || jump ||
                op == 7'h37 || op == 7'h17 ? inst[11:7] : 0;
endmodule
