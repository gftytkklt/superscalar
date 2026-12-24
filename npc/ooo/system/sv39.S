/* Boot from Flash. The model resets PSRAM to zero. Both images use the
   same tables and expected results. SV39_ALIAS changes only SC's rs1. */
    .option norvc
    .option norelax
    .section .text
    .globl _start

    .macro pte table, index, pa, flags
    li t0, (((\pa) >> 2) | (\flags))
    sd t0, (8 * \index)(\table)
    .endm

    .macro check reg, value
    li t6, \value
    bne \reg, t6, fail
    .endm

    /* s6..s9 hold expected scause, stval, sepc and continuation PC. */
    .macro fault cause, address
    li s6, \cause
    li s7, \address
    lla s8, 1f
    addi s9, s8, 4
1:
    .endm

    .macro denied_fetch address
    li s6, 12
    li s7, \address
    mv s8, s7
    lla s9, 1f
    jr s8
1:
    .endm

_start:
    lla t0, fail
    csrw mtvec, t0
    lla t0, handler
    csrw stvec, t0
    li t0, 0xb100                   /* page faults and U ecall */
    csrw medeleg, t0
    li s10, 0
    li s0, 0x80000000
    li s1, 0x80002000
    li t1, 0x80001000
    pte s0,  0, 0,          0x0f   /* S identity, Flash and SRAM */
    pte s0,  1, 0x80001000, 0x01
    pte s0,  2, 0x80000000, 0x07   /* S identity, PSRAM */
    pte s0,  3, 0,          0x1b   /* U alias of Flash */
    pte t1, -1, 0x80001000, 0x01   /* root[511], upper canonical half */
    pte t1,  0, 0x80200000, 0x07   /* 2 MiB */
    pte t1,  1, 0x80002000, 0x01
    pte s1,  0, 0x80010000, 0x07   /* 4 KiB, same PA as next page */
    pte s1,  1, 0x80010000, 0x07
    pte s1,  2, 0x80012000, 0x03   /* read only */
    pte s1,  3, 0x80013000, 0x17   /* U read/write */
    pte s1,  4, 0x80014000, 0x09   /* execute only */

    li t0, 0x80010000
    li t1, 5
    sd t1, 0(t0)
    li t0, 0x80012000
    li t1, 42
    sd t1, 0(t0)
    li t0, 0x80014000
    li t1, 73
    sd t1, 0(t0)
    li s2, 0x40200000
    li s3, 0x40201000
    li t0, 0x8000000000080000
    csrw satp, t0
    li t1, -1
    csrw satp, t1                   /* unsupported MODE leaves satp intact */
    csrr t1, satp
    bne t1, t0, fail
    sfence.vma

    /* MPRV translates the load as S. A rises on a read, D stays clear. */
    li t0, 0x20800
    csrw mstatus, t0
    ld t1, 0(s2)
    check t1, 5
    li t0, 0x20000
    csrc mstatus, t0
    ld t1, 0(s1)
    check t1, 0x20004047
    lla t0, supervisor
    csrw mepc, t0
    mret

supervisor:
    ld t1, 0(s0)
    check t1, 0x4f                  /* first S fetch set A on root[0] */
    li t0, 0x40000008
    li t1, 27
    sd t1, 0(t0)
    li t0, 0x80200008
    ld t2, 0(t0)
    bne t2, t1, fail
    li t0, 0x80001000
    ld t1, 0(t0)
    check t1, 0x200800c7            /* 2 MiB write set A and D */

    sc.d t0, zero, (s3)             /* no reservation, check W and set only A */
    check t0, 1
    ld t1, 8(s1)
    check t1, 0x20004047
    ld t1, 0(s2)
    check t1, 5
    sd t1, 0(s2)
    sd t1, 0(s3)
    ld t2, 0(s1)
    check t2, 0x200040c7
    ld t2, 8(s1)
    check t2, 0x200040c7

    /* NEMU's reservation key includes the VA. Compare the alternate SC
       against this same-VA run, keeping both leaf PTEs already dirty. */
    li t2, 9
    lr.d t0, (s2)
#ifdef SV39_ALIAS
    sc.d t1, t2, (s3)
#else
    sc.d t1, t2, (s2)
#endif
    check t0, 5
    bnez t1, fail
    li t1, 2
    amoadd.d t0, t1, (s3)
    check t0, 9
    li t0, 0xffffffffc0200000
    ld t1, 0(t0)
    check t1, 11

    fault 13, 0x40203000
    ld t0, 0(s7)
    li t0, 0x40000
    csrs sstatus, t0                /* SUM grants data access to U pages */
    li t1, 77
    sd t1, 0(s7)
    ld t2, 0(s7)
    bne t1, t2, fail
    fault 13, 0x40204000
    ld t0, 0(s7)
    li t0, 0x80000
    csrs sstatus, t0                /* MXR grants reads from X-only pages */
    ld t1, 0(s7)
    check t1, 73
    csrc sstatus, t0
    fault 15, 0x40202000
    sd zero, 0(s7)
    fault 15, 0x40202000
    amoadd.d t0, t1, (s7)
    fault 15, 0x40202000
    sc.d t0, t1, (s7)
    ld t1, 16(s1)
    check t1, 0x20004803            /* denied writes didn't touch the PTE */
    fault 13, 0x8000000000
    ld t0, 0(s7)
    denied_fetch 0x40202000
    denied_fetch 0xf0000800         /* even with SUM, S cannot execute U */

    pte s1, 0, 0x80012000, 0x07
    sfence.vma s2, zero
    ld t0, 0(s2)
    check t0, 42                    /* remapped page */
    ld t0, 0(s3)
    check t0, 11                    /* original alias */

    li s6, 13
    mv s7, s2
    li s8, 0xf0000800
    addi s9, s8, 4
    lla s4, after_user
    csrw sepc, s8
    li t0, 0x40100
    csrc sstatus, t0                /* clear SUM and SPP */
    sret
after_user:
    check s10, 10
    check s11, 77
    ld t1, 24(s0)
    check t1, 0x5b                  /* U fetch set A */
    li t0, 0x0f000100
    li t1, 0x600d
    sd t1, 0(t0)
    li a0, 0
    j finish

    .org 0x600
handler:
    csrr t0, scause
    bne t0, s6, fail
    csrr t0, stval
    bne t0, s7, fail
    csrr t0, sepc
    bne t0, s8, fail
    addi s10, s10, 1
    li t0, 8
    bne s6, t0, resume
    li t0, 0x100
    csrs sstatus, t0                /* U ecall returns to S */
resume:
    csrw sepc, s9
    sret
fail:
    li a0, 1
    j finish
    .org 0x700
finish:
    ebreak

    .org 0x800
user:
    ld t0, 0(s2)                    /* U cannot read supervisor data */
    li t0, 0x40203000
    ld s11, 0(t0)
    li s6, 8
    li s7, 0
    lla s8, user_call
    mv s9, s4
user_call:
    ecall
