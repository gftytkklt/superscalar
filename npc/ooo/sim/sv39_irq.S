/* The monitor provides three 1 GiB leaves, all with A and D initially
   clear. The two AMOs address one physical word via different leaves. */
    .option norvc
    .section .text
    .globl _start
_start:
    lla t0, handler
    csrw mtvec, t0
    li t0, 0x8000000000080000  /* Sv39, root at 0x80000000 */
    csrw satp, t0
    sfence.vma
    li t0, 128
    csrw mie, t0
    li t0, 0x800               /* MPP=S */
    csrw mstatus, t0
    li s0, 0x80010000
    li s1, 0xc0010000
    li s2, 7
    li s3, 0
    li s4, 0x70000080
    csrw mepc, s4
    mret

    .org 0x80
    amoadd.d.aqrl a1, s2, (s0)
    amoadd.d.aqrl a2, s2, (s1)
    bnez a1, fail
    bne a2, s2, fail
    li t0, 3
    bne s3, t0, fail
    li t0, 0x600d
    sd t0, 8(s0)
    ebreak
fail:
    ebreak

    .org 0x100
handler:
    csrr t0, mcause
    li t1, 0x8000000000000007
    bne t0, t1, fail
    csrr t0, mtval
    bnez t0, fail
    csrr t0, mepc
    bne t0, s4, fail
    addi s4, s4, 4
    addi s3, s3, 1
    mret
    .org 0x200
