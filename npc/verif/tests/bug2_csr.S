# RV64 without C: low bits of MEPC must read as zero on both paths.
# Same CSR value through immediate EX forwarding and a later committed read.
	.section .text
	.globl _start
_start:
	li   t0, 0x0f000000
	li   a0, 0x1234567b
	csrw mepc, a0          # (2)
	csrr t1, mepc          # (3) RAW forwarding -> 0x12345678
	sd   t1, 0(t0)         # 0x0f000000  (immediate read)
	csrw mepc, a0          # repeat for commit-path check
	li   t2, 1
	add  t2, t2, t2
	add  t2, t2, t2
	add  t2, t2, t2
	add  t2, t2, t2
	add  t2, t2, t2
	csrr t3, mepc          # after commit -> 0x12345678
	sd   t3, 8(t0)         # 0x0f000008  (control)
	ebreak
