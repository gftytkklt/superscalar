/* M-mode only. All accesses start in Flash with no platform firmware
   loaded. A truncated or wrapped RAM address must change a readback. */
    .option norvc
    .option norelax
    .section .text
    .globl _start
_start:
    lla t0, handler
    csrw mtvec, t0
    .macro ram op, addr, value
    li t0, \addr
    li t1, \value
    .ifc \op,sd
    sd t1, 0(t0)
    .else
    ld t2, 0(t0)
    bne t1, t2, fail
    .endif
    .endm

    ram sd, 0x80000000, 1
    ram sd, 0x81fffff8, 2
    ram sd, 0x82000000, 3
    ram sd, 0x83fffff8, 4
    ram sd, 0x84000000, 5
    ram sd, 0x87fffff8, 6
    fence.i
    ram ld, 0x80000000, 1
    ram ld, 0x81fffff8, 2
    ram ld, 0x82000000, 3
    ram ld, 0x83fffff8, 4
    ram ld, 0x84000000, 5
    ram ld, 0x87fffff8, 6
    li t1, 7
    amoadd.d t2, t1, (t0)
    li t1, 6
    bne t2, t1, fail
    li t1, 0x7a
    sb t1, 7(t0)
    lbu t2, 7(t0)
    bne t2, t1, fail
    ram ld, 0x87fffff8, 0x7a0000000000000d

    /* Both mtimecmp halves must merge correctly and drive mip.MTIP.
       Interrupts stay masked throughout the test. */
    li s6, 0x02004000
    sd zero, 0(s6)
    csrr t0, mip
    andi t0, t0, 128
    beqz t0, fail
    li t0, 0x123456789abcdef0
    sd t0, 0(s6)
    ld t1, 0(s6)
    bne t0, t1, fail
    csrr t0, mip
    andi t0, t0, 128
    bnez t0, fail
    li t0, 0x89abcdef
    sw t0, 0(s6)
    lwu t1, 0(s6)
    bne t0, t1, fail
    li t0, 0xfedcba98
    sw t0, 4(s6)
    lwu t1, 4(s6)
    bne t0, t1, fail
    li s7, 0xfedcba9889abcdef
    ld t1, 0(s6)
    bne s7, t1, fail

    li t0, 0x0200bff8
    rdtime t1
    ld t2, 0(t0)
    lwu t3, 0(t0)
    lwu t4, 4(t0)
    rdtime t5
    bltu t2, t1, fail
    bltu t3, t2, fail
    bnez t4, fail
    bltu t5, t3, fail
    bgeu t1, t5, fail

    li s4, 0
    li s5, 0x55
    li s1, 0x10000000
    j skip_uart
    sb s5, 0(s1)                  /* wrong path must not transmit */
    lbu s5, 0(s1)
skip_uart:
    /* Each fixed fault slot resumes at slot+4, even on a failed fetch. */
    .set count, 0
    .macro fault cause, addr, op:vararg
    li s0, \cause
    li s1, \addr
    lla s2, 2f
    .if \cause == 1
    mv s3, s1
    .else
    addi s3, s2, -4
    .endif
    j 1f
    .org 0x300 + 0x40*count
1:
    .if \cause == 1
    jr s1
    .else
    \op
    .endif
2:
    .set count, count+1
    .endm

    fault 5, 0x7ffffff8, ld s5, 0(s1)
    fault 7, 0x7ffffff8, sd s5, 0(s1)
    fault 5, 0x88000000, ld s5, 0(s1)
    fault 7, 0x88000000, sd s5, 0(s1)
    fault 1, 0x88000000
    fault 5, 0x180000000, ld s5, 0(s1)
    fault 7, 0x180000000, sd s5, 0(s1)
    fault 1, 0x180000000
    fault 5, 0xffffffff80000000, lr.d s5, (s1)
    fault 7, 0xffffffff80000000, amoadd.d s5, zero, (s1)
    fault 7, 0x30000000, sd s5, 0(s1)
    fault 1, 0x31000000
    fault 1, 0x0f000000

    fault 1, 0x10000000
    fault 5, 0x10000000, lhu s5, 0(s1)
    fault 7, 0x10000000, sh s5, 0(s1)
    fault 5, 0x10000000, lw s5, 0(s1)
    fault 7, 0x10000000, sw s5, 0(s1)
    fault 5, 0x10000000, ld s5, 0(s1)
    fault 7, 0x10000000, sd s5, 0(s1)
    fault 4, 0x10000001, lw s5, 0(s1)
    fault 6, 0x10000001, sw s5, 0(s1)
    fault 5, 0x10000008, lbu s5, 0(s1)
    fault 7, 0x10000008, sb s5, 0(s1)
    fault 5, 0x10000000, lr.w s5, (s1)
    fault 7, 0x10000000, sc.w s5, zero, (s1)
    fault 7, 0x10000000, amoadd.d s5, zero, (s1)
    fault 5, 0x110000000, lbu s5, 0(s1)
    fault 7, 0x110000000, sb s5, 0(s1)

    fault 1, 0x02004000
    fault 5, 0x02004000, lbu s5, 0(s1)
    fault 7, 0x02004000, sb s5, 0(s1)
    fault 5, 0x02004004, lhu s5, 0(s1)
    fault 7, 0x02004004, sh s5, 0(s1)
    fault 5, 0x02004008, ld s5, 0(s1)
    fault 7, 0x02000000, sw s5, 0(s1)
    fault 5, 0x02004000, lr.d s5, (s1)
    fault 7, 0x02004000, sc.d s5, zero, (s1)
    fault 7, 0x02004000, amoadd.d s5, zero, (s1)
    fault 5, 0x0200bff8, lhu s5, 0(s1)
    fault 7, 0x0200bff8, sd s5, 0(s1)
    fault 7, 0x0200bff8, sw s5, 0(s1)
    fault 7, 0x0200bffc, sw s5, 0(s1)

    li t0, count
    bne s4, t0, fail
    li t0, 0x55
    bne s5, t0, fail
    ld t1, 0(s6)
    bne s7, t1, fail
    li t0, 0x0f000100
    li t1, 0x600d
    sd t1, 0(t0)
    li a0, 0
    j finish

    .org 0xe00
handler:
    csrr t0, mcause
    bne t0, s0, fail
    csrr t0, mepc
    bne t0, s3, fail
    csrr t0, mtval
    bne t0, s1, fail
    csrw mepc, s2
    addi s4, s4, 1
    mret
fail:
    li a0, 1
    j finish
    .org 0xf00
finish:
    ebreak
