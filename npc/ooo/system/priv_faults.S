/* Check the new core's bare physical map and CSR paths independently of
   NEMU. Only the success signature may issue a data transaction. */
    .option norvc
    .section .text
    .globl _start
_start:
    lla t0, handler
    csrw mtvec, t0
    csrr t0, mip
    andi t0, t0, 128
    beqz t0, fail                   /* CLINT mtimecmp reset value is zero */
    csrw mie, t0
    li s4, 0                        /* entries */
    mv s5, s4                       /* returns */
    li s0, 0x8000000000000007
    lla s1, timer_resume
    li s2, 0
    mv s3, s1
    csrsi mstatus, 8
timer_resume:
    addi s5, s5, 1
    csrr t0, mie
    bnez t0, fail
    li s0, 0x8000000000000005
    lla s1, stip_resume
    mv s3, s1
    li t0, 32
    csrw mie, t0
    j post_stip
    .org 0x7c
post_stip:
    csrw mip, t0                    /* STIP not delegated, MIE restored */
stip_resume:
    addi s5, s5, 1

    /* s0=cause, s1=EPC, s2=tval, s3=return PC. Each fault is at a fixed
       offset, each continuation starts by counting the successful return. */
    .macro expect offset, cause, value
    li s0, \cause
    lla s1, 1f
    li s2, \value
    addi s3, s1, 4
    j 1f
    .org \offset
1:
    .endm

    li s6, 77
    expect 0xc0, 5, 0xffffffff80000000
    ld s6, 0(s2)
    addi s5, s5, 1
    expect 0x100, 7, 0xffffffff80000000
    sd zero, 0(s2)
    addi s5, s5, 1
    expect 0x140, 7, 0x30000000
    amoadd.d s6, zero, (s2)
    addi s5, s5, 1
    expect 0x180, 0, 0x30000002
    jalr s6, 0(s2)                  /* fault must not publish link */
    addi s5, s5, 1
    expect 0x1c0, 4, 0x0f000003
    lw s6, 0(s2)
    addi s5, s5, 1
    expect 0x200, 6, 0x0f000004
    sd zero, 0(s2)
    addi s5, s5, 1
    expect 0x240, 2, 0xffffffff
    .word 0xffffffff
    addi s5, s5, 1
    expect 0x280, 3, 0x30000280
    ebreak                          /* real guest breakpoint */
    addi s5, s5, 1
    li t0, 0
    expect 0x2c0, 2, 0xf142ab73
    csrrs s6, mhartid, t0           /* named source holds zero, still writes */
    addi s5, s5, 1

    li s0, 1
    li s1, 0x31000000
    mv s2, s1
    lla s3, fetch_resume
    j outside
    .org 0x300
outside:
    jalr zero, 0(s1)
fetch_resume:
    addi s5, s5, 1
    li t0, 77
    bne s6, t0, fail
    csrw mscratch, s6
    div t1, s6, s6
    bnez t1, taken
    csrw mscratch, zero
    csrw mtvec, zero
taken:
    csrr t1, mscratch
    bne t1, s6, fail
    li t0, -1
    csrw satp, t0
    sfence.vma
    csrr t1, satp
    bnez t1, fail
    rdcycle t0
    rdinstret t1
    nop
    rdinstret t2
    addi t1, t1, 2
    bne t1, t2, fail
    rdcycle t2
    bgeu t0, t2, fail
    lla t0, supervisor
    csrw mepc, t0
    li t0, 0x200800                 /* TW=1, MPP=S */
    csrw mstatus, t0
    /* MIE=0 defers all three pending M interrupts until privilege drops.
       MTIP must win before the first S instruction retires. */
    li s0, 0x8000000000000007
    lla s1, supervisor
    li s2, 0
    mv s3, s1
    li t0, 0xa2
    csrw mip, t0
    csrw mie, t0
    j drop_to_s
    .org 0x3c0
drop_to_s:
    mret

    .org 0x400
supervisor:
    addi s5, s5, 1
    expect 0x440, 2, 0x10500073
    wfi
    addi s5, s5, 1
    expect 0x480, 2, 0xc0002b73
    rdcycle s6                      /* mcounteren.CY=0 */
    addi s5, s5, 1
    li t0, 15
    bne s4, t0, fail
    bne s5, t0, fail
    li t0, 77
    bne s6, t0, fail
    li t0, 0x0f000100
    li t1, 0x600d
    sd t1, 0(t0)
    li a0, 0
    j finish

    .org 0x500
handler:
    csrr t0, mcause
    bne t0, s0, fail
    csrr t0, mepc
    bne t0, s1, fail
    csrr t0, mtval
    bne t0, s2, fail
    csrw mie, zero                  /* MTIP remains high */
    csrw mip, zero
    csrw mepc, s3
    addi s4, s4, 1
    mret
fail:
    li a0, 1
    j finish
    .org 0x600
finish:
    ebreak
