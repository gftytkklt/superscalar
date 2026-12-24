/* OpenSBI FW_JUMP payload at 0x80200000. No stack or initialized data. */
    .option norvc
    .option norelax
    .section .text
    .globl _start

    .equ SBI_TIME, 0x54494d45
    .equ STIP, 32
    .equ TIMEOUT, 1000000           /* one second at the DT's 1 MHz */

_start:
    csrci sstatus, 2
    csrw sie, zero
    lla t0, timer_handler
    csrw stvec, t0
    bnez a0, bad_handoff
    li t0, 0x82200000
    bne a1, t0, bad_handoff
    lwu t0, 0(a1)
    li t1, 0xedfe0dd0              /* big-endian FDT magic */
    bne t0, t1, bad_handoff
    csrr t0, satp
    bnez t0, bad_handoff

    /* Populate I-cache first. Patch only the ADDI in the resident line. */
    jal ra, patched
    li t0, 11
    bne a0, t0, bad_code
    lla t0, patched
    li t1, 0x01600513              /* addi a0, zero, 22 */
    sw t1, 0(t0)
    fence.i
    jal ra, patched
    li t0, 22
    bne a0, t0, bad_code

    /* Program a future interrupt. A pending level before entering the
       wait loop would not establish that TIME actually advanced. */
    li s2, 0                       /* handler completions */
    li s3, 0                       /* wait iterations */
    rdtime s0
    li t0, 50000
    add s0, s0, t0                 /* deadline */
    li t0, TIMEOUT
    add s1, s0, t0                 /* watchdog */
    mv a0, s0
    li a6, 0                       /* SBI_EXT_TIME_SET_TIMER */
    li a7, SBI_TIME
    ecall
    bnez a0, bad_timer
    rdtime t0
    bgeu t0, s0, bad_timer
    csrr t0, sip
    andi t0, t0, STIP
    bnez t0, bad_timer
    li t0, STIP
    csrw sie, t0
    csrsi sstatus, 2
wait_timer:
    addi s3, s3, 1
    rdtime s4
    bgeu s4, s1, bad_timer
    beqz s2, wait_timer
    csrci sstatus, 2
    csrw sie, zero
    rdtime t0
    bgeu s5, t0, bad_timer         /* time advanced after SRET */
    csrr t0, sip
    andi t0, t0, STIP
    bnez t0, bad_timer

    /* Poll byte-wide 16550 registers. The host sends one K after the
       complete prompt. Echo the byte read from RBR and send the suffix. */
    li s6, 0x10000000
    li s7, TIMEOUT
    lla s8, prompt
    jal ra, puts
    rdtime t0
    add t0, t0, s7
wait_rx:
    rdtime t1
    bgeu t1, t0, bad_uart
    lbu t1, 5(s6)
    andi t1, t1, 1
    beqz t1, wait_rx
    lbu a0, 0(s6)
    li t1, 'K'
    bne a0, t1, bad_uart
    jal ra, putc
    lla s8, suffix
    jal ra, puts

    li t0, 0x0f000100
    li t1, 0x600d
    sd t1, 0(t0)
    li a0, 0
    j finish

puts:
    mv s9, ra
next_char:
    lbu a0, 0(s8)
    beqz a0, puts_done
    jal ra, putc
    addi s8, s8, 1
    j next_char
puts_done:
    jr s9
putc:
    rdtime t0
    add t0, t0, s7
wait_tx:
    rdtime t1
    bgeu t1, t0, bad_uart
    lbu t1, 5(s6)
    andi t1, t1, 32
    beqz t1, wait_tx
    sb a0, 0(s6)
    ret

bad_handoff:
    li a0, 1
    j finish
bad_code:
    li a0, 2
    j finish
bad_timer:
    li a0, 3
    j finish
bad_uart:
    li a0, 4
    j finish

    /* Only s0..s4 are live in the interrupted loop. Stop the timer via
       OpenSBI and verify it cleared the pending bit before returning. */
    .org 0x200
timer_handler:
    csrr t0, scause
    li t1, 0x8000000000000005
    bne t0, t1, bad_timer
    beqz s3, bad_timer
    bnez s2, bad_timer
    rdtime s5
    bltu s5, s0, bad_timer
    csrr t0, sip
    andi t0, t0, STIP
    beqz t0, bad_timer
    li a0, -1
    li a6, 0
    li a7, SBI_TIME
    ecall
    bnez a0, bad_timer
    csrr t0, sip
    andi t0, t0, STIP
    bnez t0, bad_timer
    li s2, 1
    sret

    .org 0x280
patched:
    li a0, 11
    ret
prompt:
    .asciz "OOO RX> "
suffix:
    .asciz " OK\n"
    .org 0x300
finish:
    ebreak
