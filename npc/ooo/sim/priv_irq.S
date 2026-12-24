/* Fixed offsets let the monitor check EPC and the first PC at each redirect
   independently of the core. Interrupt vectors use mode 1. */
    .option norvc
    .section .text
    .globl _start
_start:
    wfi                           /* legal serial operation in M */
    li s0, 0x80000000
    li s1, 7
    lla t0, m_vector
    ori t0, t0, 1
    csrw mtvec, t0
    li t0, 128
    csrw mie, t0
    csrsi mstatus, 8
    li s2, 0
    lla s3, resume_read
    j first

    .org 0x40
first:
    amoadd.d.aqrl a1, s1, (s0)   /* MTIP during read stall */
resume_read:
    bnez a1, fail
    li t0, 1
    bne s2, t0, fail
    lla s3, resume_write
    j second

    .org 0x60
second:
    amoadd.d a1, s1, (s0)        /* MTIP during write stall */
resume_write:
    bne a1, s1, fail
    li t0, 2
    bne s2, t0, fail
    j test_lr

    .org 0x80
test_lr:
    lr.d t0, (s0)
    ecall                         /* entry must invalidate this LR */
    sc.d t0, zero, (s0)           /* MRET must invalidate handler's LR */
    li t1, 1
    bne t0, t1, fail
    lla t0, s_vector
    ori t0, t0, 1
    csrw stvec, t0
    li t0, 0x22
    csrw mideleg, t0
    csrw mie, t0
    csrw mip, t0                  /* delegated SSIP and STIP masked in M */
    lla t0, s_entry
    csrw mepc, t0
    li t0, 0x800                  /* MPP=S, SIE=0 */
    csrw mstatus, t0
    mret

    .org 0xd0
s_entry:
    csrr t0, sip
    li t1, 0x22
    bne t0, t1, fail
    li s4, 0
    csrsi sstatus, 2              /* SSIP must win over STIP when SIE rises */
resume_soft:
    li t0, 1
    bne s4, t0, fail
    csrr t0, sstatus
    andi t0, t0, 0x122
    li t1, 0x22                   /* SPP=U, SPIE=SIE=1 */
    bne t0, t1, fail
    li t0, 0x600d
    sd t0, 8(s0)
    ebreak
fail:
    ebreak

    .org 0x200
m_vector:
    j from_ecall
    .org 0x21c
    csrr t0, mcause
    li t1, 0x8000000000000007
    bne t0, t1, fail
    csrr t0, mepc
    bne t0, s3, fail
    csrr t0, mtval
    bnez t0, fail
    csrr t0, mstatus
    andi t0, t0, 0x88
    li t1, 0x80                   /* MPIE=1, MIE=0 */
    bne t0, t1, fail
    addi s2, s2, 1
    mret
from_ecall:
    sc.d t0, zero, (s0)
    li t1, 1
    bne t0, t1, fail
    csrr t0, mcause
    li t1, 11
    bne t0, t1, fail
    csrr t0, mepc
    addi t0, t0, 4
    csrw mepc, t0
    lr.d t0, (s0)
    mret

    .org 0x300
s_vector:
    j fail
    csrr t0, scause
    li t1, 0x8000000000000001
    bne t0, t1, fail
    csrr t0, sepc
    lla t1, resume_soft
    bne t0, t1, fail
    csrr t0, stval
    bnez t0, fail
    csrr t0, sstatus
    andi t0, t0, 0x122
    li t1, 0x120                 /* SPP=S, SPIE=1, SIE=0 */
    bne t0, t1, fail
    csrci sip, 2
    csrw sie, zero                /* mask the remaining pending timer */
    csrr t0, sip
    li t1, 0x20
    bne t0, t1, fail
    addi s4, s4, 1
    sret
    .org 0x400
