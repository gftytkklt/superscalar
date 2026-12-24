/* Flash reset vector. The AXI model has preloaded fw_jump and the DTB. */
    .option norvc
    .option norelax
    .section .text
    .globl _start
_start:
    li a0, 0
    li a1, 0x82200000
    li t0, 0x80000000
    jr t0
