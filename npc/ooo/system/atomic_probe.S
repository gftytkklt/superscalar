# Bare RV64A self-check. Run the same operations through both data paths.
# s0 is the base of the test area. Only its first 16 bytes are modified.
    .section .text
    .globl _start
_start:
    li s0, 0x80000000
    jal ra, exercise

    # Force one dirty PSRAM eviction before the first uncached store.
    li t0, 0x80000800
    ld t1, 0(t0)
    li t0, 0x80001000
    ld t1, 0(t0)
    ld t1, 0(s0)
    li t2, 42
    bne t1, t2, bad

    li s0, 0x0f000000
    jal ra, exercise
    li t0, 0x600d
    sd t0, 0x100(s0)
    li a0, 0
    ebreak
bad:
    li a0, 1
    ebreak

    # Always check both the returned old value and the new memory value.
    # For W operations also check the other word in the 64-bit beat.
    .macro verify width, expected
    l\width t1, 0(s1)
    bne t1, \expected, bad
    .ifc \width,w
    lw t1, 0(s2)
    bne t1, s3, bad
    .endif
    .endm

    .macro amo op, width, order, left, expected
    s\width \left, 0(s1)
    \op\().\width\order t0, t2, (s1)
    bne t0, \left, bad
    verify \width, \expected
    .endm

    # s4 and s5 are respectively INT_MIN+5 and INT_MAX-12 at each width.
    # Alternate argument order to test both outcomes of every comparison.
    .macro round width, left, right, order=
    xor t2, \right, s6       # poison rs2[63] for W, ignored by the operation
    s\width \left, 0(s1)
    lr.\width\order t0, (s1)
    sc.\width\order t1, t2, (s1)
    bne t0, \left, bad
    bnez t1, bad
    verify \width, \right
    amo amoswap, \width, \order, \left, \right
    li t3, -8
    amo amoadd,  \width, \order, \left, t3
    li t3, -10
    amo amoxor,  \width, \order, \left, t3
    li t3, 1
    amo amoand,  \width, \order, \left, t3
    li t3, -9
    amo amoor,   \width, \order, \left, t3
    amo amomin,  \width, \order, \left, s4
    amo amomax,  \width, \order, \left, s5
    amo amominu, \width, \order, \left, s5
    amo amomaxu, \width, \order, \left, s4
    .endm

    .macro matrix width
    round \width, s4, s5
    round \width, s5, s4, .aq
    round \width, s4, s5, .rl
    round \width, s5, s4, .aqrl
    # INT_MAX + 1 wraps to INT_MIN without changing the adjacent word.
    addi t4, s5, 12
    addi t5, s4, -5
    li t2, 1
    amo amoadd, \width, , t4, t5
    .endm

exercise:
    li s7, 1
    sc.d t0, s7, (s0)      # no preceding LR
    bne t0, s7, bad

    li s4, -2147483643
    li s5, 0x7ffffff3
    li s6, 0x8000000000000000
    li s3, 0x12345678
    mv s1, s0
    addi s2, s0, 4
words:
    sw s3, 0(s2)
    matrix w
    bne s1, s0, double
    mv s1, s2
    mv s2, s0
    j words

double:
    mv s1, s0
    li s4, 0x8000000000000005
    li s5, 0x7ffffffffffffff3
    li s6, 0
    matrix d

    # Test exact width, exact address, replacement and consumption.
    addi s1, s0, 8
    sd zero, 0(s1)
    lr.w t0, (s0)
    sc.d t1, s7, (s0)
    sc.w t2, s7, (s0)
    bne t1, s7, bad
    bne t2, s7, bad
    lr.d t0, (s0)
    sc.d t1, s7, (s1)
    sc.d t2, s7, (s0)
    bne t1, s7, bad
    bne t2, s7, bad
    lr.d t0, (s0)
    lr.d t0, (s1)
    sc.d t1, s7, (s0)
    sc.d t2, s7, (s1)
    bne t1, s7, bad
    bne t2, s7, bad

    # Any local store or AMO invalidates the reservation, even elsewhere.
    lr.d t0, (s0)
    sb s7, 0(s1)
    sc.d t1, zero, (s0)
    bne t1, s7, bad
    lr.d t0, (s0)
    amoadd.d zero, s7, (s1)
    sc.d t1, zero, (s0)
    bne t1, s7, bad
    ld t1, 0(s1)
    li t2, 2
    bne t1, t2, bad

    # Correctly taken branch must keep the reservation. The fall-through
    # AMO and SC are wrong-path even if dispatched while DIV is pending.
    lr.d zero, (s0)
    li t0, 80
    div t1, t0, t2
    bnez t1, taken
    amoadd.d zero, s7, (s1)
    sc.d zero, zero, (s0)
    j bad
taken:
    sc.d zero, t1, (s0)
    sc.d t0, zero, (s0)
    bne t0, s7, bad
    ld t0, 0(s1)
    bne t0, t2, bad

    # Alias rs2 and rd. Feed the old value directly into a consumer.
    amoadd.d t2, t2, (s0)
    addi t2, t2, 2
    li t0, 42
    bne t2, t0, bad
    ld t2, 0(s0)
    bne t2, t0, bad
    ret
