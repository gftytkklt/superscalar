/* Exercise platform permissions both with and without translation. */
    .option norvc
    .option norelax
    .section .text
    .globl _start
_start:
    lla t0, handler
    csrw mtvec, t0
    li s0, 0x80000000
    li t0, 0xcf
    sd t0, 0(s0)               /* 1 GiB identity leaf, including Flash */
    sd t0, 8(s0)               /* second alias for devices and SRAM */
    li t0, 0x04000001
    sd t0, 16(s0)              /* illegal next-level table at UART */
    li s1, 0x8000000000080000
    li s2, 0x02004000          /* mtimecmp, direct and translated */
    li s3, 0x42004000
    li s4, 0x50000000          /* translated UART */
    li s6, 0x4f000100          /* translated signature */
    li s7, 0x55
    li s8, 0
    li s9, 0x600d
    lla t0, supervisor
    csrw mepc, t0
    li t0, 0x800
    csrw mstatus, t0
    mret

    .org 0x100
supervisor:
    ld s7, 0(s2)
    sd s7, 0(s2)
    csrw satp, s1
    sfence.vma
    /* The idle fetch address can be zero for this PPN=0 mapping. A
       dormant PC must not mask I-cache readiness during the fence. */
    fence.i
    ld s7, 0(s3)
    sd s7, 0(s3)
    sb s7, 7(s4)               /* only UART transactions are via SCR */
    lbu t1, 7(s4)
    bne t1, s7, fail
    lhu s7, 0(s4)
    sw s7, 0(s4)
    lr.d s7, (s4)
    amoadd.d s7, zero, (s4)
    jalr ra, 0(s4)             /* explicit UART fetch */
    ld s7, 0(s0)               /* implicit UART PTE loads must fail */
    sd s7, 0(s0)
    jalr ra, 0(s0)
    li t0, 12
    bne s8, t0, fail
    li t0, 0x55
    bne s7, t0, fail
    sd s9, 0(s6)
    li a0, 0
    j finish

    .org 0x200
handler:
    csrr t0, mcause
    csrr t1, mepc
    csrr t2, mtval
    li t3, 1
    beq t0, t3, fetch_fault
    li t3, 5
    beq t0, t3, data_fault
    li t3, 7
    bne t0, t3, fail
data_fault:
    addi t1, t1, 4
    j resume
fetch_fault:
    bne t1, t2, fail
    mv t1, ra
resume:
    csrw mepc, t1
    addi s8, s8, 1
    mret
fail:
    li a0, 1
    j finish
    .org 0x300
finish:
    ebreak
