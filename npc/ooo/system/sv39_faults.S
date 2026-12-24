/* P2 physical map and synchronous Sv39 failures. The only valid accesses
   needing A/D updates use PTEs in read-only Flash. */
    .option norvc
    .option norelax
    .section .text
    .globl _start
_start:
    lla t0, handler
    csrw mtvec, t0
    .macro pte index, value
    li t0, \value
    sd t0, 8*\index(t1)
    .endm

    li t1, 0x80000000             /* first root */
    pte 0, 0xcf                   /* identity for Flash and SRAM */
    pte 1, 0x20000801
    pte 2, 0x200000c7             /* identity for PSRAM */
    pte 3, 0x0c000c01             /* Flash PTEs at 0x30003000 */
    pte 4, 0x60000001             /* inaccessible, aliases root if narrowed */
    pte 5, 0x200004c7             /* misaligned gigapage */
    li t1, 0x80002000
    pte 0, 0x20000c01
    pte 1, 0x200004c7             /* misaligned megapage */
    pte 2, 0x20000c11             /* illegal U, A, D in non-leaves */
    pte 3, 0x20000c41
    pte 4, 0x20000c81
    li t1, 0x80003000
    pte 0, 0x600040cf             /* PA above 4 GiB with RAM low bits */
    pte 1, 0x4c0000cb             /* PA above 4 GiB with Flash low bits */
    pte 2, 0x0c0000cf             /* Flash: no writes or atomics */
    pte 3, 0x200040c3             /* read-only RAM */
    pte 4, 0x200040c5             /* W without R */
    pte 5, 0x00400000200040c7     /* reserved bit 54 */
    pte 6, 0x20000c01             /* no more levels */
    pte 7, 0x200040c7             /* not executable */
    pte 8, 0x200040cb             /* executable PTE but PSRAM */
    /* 9 left invalid */
    pte 10, 0x201000c7            /* one past PSRAM */
    pte 11, 0x0c00005b            /* U+X: S cannot execute even with SUM */
    pte 12, 0x80000000200040c7    /* N not supported */
    pte 13, 0x20000000200040c7    /* PBMT not supported */
    pte 14, 0x0c00044b            /* first executable alias */

    li t1, 0x80001000             /* second root, distinct ASID */
    pte 0, 0xcf
    pte 1, 0x20001001
    li t1, 0x80004000
    pte 0, 0x20001401
    li t1, 0x80005000
    pte 14, 0x0c00044b

    li t0, 0x8000000000080000
    csrw satp, t0
    sfence.vma
    lla t0, supervisor
    csrw mepc, t0
    li t0, 0x40800                /* MPP=S, SUM=1 */
    csrw mstatus, t0
    li s4, 0
    li s5, 0
    li s6, 77
    mret

    /* Fixed fault slots let the host check mepc and resume PC separately
       from this program's CSR checks. s6 must survive every failed write. */
    .org 0x2c0
supervisor:
    .set count, 0
    .macro fault cause, va, op:vararg
    li s0, \cause
    li s2, \va
    lla s3, 2f
    .if (\cause == 1) || (\cause == 12)
    mv s1, s2
    .else
    lla s1, 1f
    .endif
    j 1f
    .org 0x300 + 0x40*count
1:
    .if (\cause == 1) || (\cause == 12)
    jr s1
    .else
    \op
    .endif
2:
    addi s5, s5, 1
    .set count, count+1
    .endm

    fault 5, 0x40000000, ld s6, 0(s2)
    fault 7, 0x40000000, sd zero, 0(s2)
    fault 1, 0x40001000
    fault 5, 0x40001000, ld s6, 0(s2)
    fault 7, 0x40002000, sd zero, 0(s2)
    fault 5, 0x40002000, lr.d s6, (s2)
    fault 7, 0x40002000, sc.d s6, zero, (s2)
    fault 7, 0x40002000, amoadd.d s6, zero, (s2)
    fault 15, 0x40003000, sc.d s6, zero, (s2)
    fault 15, 0x40003000, amoadd.d s6, zero, (s2)
    fault 13, 0x40004000, ld s6, 0(s2)
    fault 15, 0x40005000, amoadd.d s6, zero, (s2)
    fault 13, 0x40006000, ld s6, 0(s2)
    fault 12, 0x40007000
    fault 1, 0x40008000
    fault 4, 0x40009004, ld s6, 0(s2)
    fault 6, 0x40009004, sc.d s6, zero, (s2)
    fault 6, 0x40009004, amoadd.d s6, zero, (s2)
    fault 13, 0x40009000, ld s6, 0(s2)
    fault 15, 0x40009000, sd zero, 0(s2)
    fault 5, 0x4000a000, ld s6, 0(s2)
    fault 12, 0x4000b000
    fault 13, 0x4000c000, ld s6, 0(s2)
    fault 15, 0x4000d000, sd zero, 0(s2)
    fault 13, 0x40200000, ld s6, 0(s2)
    fault 13, 0x40400000, ld s6, 0(s2)
    fault 13, 0x40600000, ld s6, 0(s2)
    fault 13, 0x40800000, ld s6, 0(s2)
    /* Flash PTEs: reads work, implicit writes cannot reach the port. */
    fault 5, 0xc0000000, ld s6, 0(s2)
    fault 7, 0xc0000000, sd zero, 0(s2)
    fault 7, 0xc0200000, sd zero, 0(s2)
    fault 1, 0xc0400000
    fault 5, 0x100000000, ld s6, 0(s2)
    fault 7, 0x100000000, sd zero, 0(s2)
    fault 1, 0x100000000
    fault 13, 0x140000000, ld s6, 0(s2)
    fault 13, 0x4000000000, ld s6, 0(s2)
    fault 15, 0xffffff8000000000, sd zero, 0(s2)
    fault 12, 0xffffff8000000000

    li t0, count
    bne s4, t0, fail
    bne s5, t0, fail
    li t0, 77
    bne s6, t0, fail
    li t0, 0xc0600000
    ld t0, 0(t0)                  /* valid read via a Flash PTE with A set */
    li t1, 0xcf
    bne t0, t1, fail

    li t0, 0x0c00084b
    li t1, 0x80003000
    li t2, 0x8000100000080001
    li s1, 0x4000e000
    jalr ra, 0(s1)
    li t0, 0x123
    bne a1, t0, fail
    li t0, 0x456
    bne a2, t0, fail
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
    bne t0, s1, fail
    csrr t0, mtval
    bne t0, s2, fail
    csrw mepc, s3
    addi s4, s4, 1
    mret
fail:
    li a0, 1
    j finish
    .org 0xf00
finish:
    ebreak

    /* Both changes affect the very next virtual PC. Unused slots contain
       zeros so stale fetches cannot execute the intended instructions. */
    .org 0x1000
    sd t0, 112(t1)
    sfence.vma s1, zero
    .org 0x1010
    li a2, 0x456
    ret
    .org 0x2004
    sfence.vma s1, zero           /* fence itself may see either mapping */
    li a1, 0x123
    csrw satp, t2

    .org 0x3000
    .quad 0x20000007, 0x20000047, 0x0c00000b, 0x20000043
