# Read Flash as data, merge narrow PSRAM writes, evict a dirty line, then
# read back from memory. Exercise the last byte of every admitted region.
    .section .text
    .globl _start
_start:
    li s0, 0x80000000
    li s1, 0x0f000000
    lla s2, literal
    ld s3, 0(s2)
    sd s3, 0(s0)
    li t0, 0x5a
    sb t0, 7(s0)
    li t0, 0x1234
    sh t0, 2(s0)
    lw t1, 4(s0)
    sw t1, 8(s0)
    li s4, 0x80000800
    ld t0, 0(s4)
    li s4, 0x80001000
    ld t0, 0(s4)
    ld s5, 0(s0)
    sd s5, 0(s1)
    ld t0, 0(s1)
    bne t0, s5, bad
    li t0, 0x31000000
    lbu t1, -1(t0)
    li t0, 0x80400000
    sb s3, -1(t0)
    lbu t1, -1(t0)
    li t0, 0x0f002000
    sb t1, -1(t0)
    lbu t2, -1(t0)
    beq t1, t2, done
bad:
    sd zero, 0(s1)
done:
    ld t3, 128(s0)    # cold D miss directly before the breakpoint
    ebreak
    j done
    .balign 8
literal:
    .dword 0x1122334455667788
