// Bare RV64U test environment for the standard rv64ua bodies only.
// No privilege-mode initialization, host mailbox or trap emulation.
#define RVTEST_RV64U
#define RVTEST_CODE_BEGIN .text; .globl _start; _start:
#define RVTEST_CODE_END
#define RVTEST_DATA_BEGIN .balign 8
#define RVTEST_DATA_END
#define TESTNUM gp
#define RVTEST_FAIL slli a0, TESTNUM, 1; ori a0, a0, 1; ebreak
#define RVTEST_PASS li t0, 0x0f001ff8; li t1, 0x600d; sd t1, 0(t0); li a0, 0; ebreak
