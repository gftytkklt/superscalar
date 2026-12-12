# 验证 WR_ALLOCATE 写 sram 时是否保留 pmem 已存在的非零数据（部分 store 场景）。
# 关键：cache 是写回(write-back)的，WR_MISS 会先从 pmem 读整行再 merge store。
# 若 WR_ALLOCATE 拍把 sram 写 0（覆盖 pmem 读回值），则非 store 字节会丢失。
# 流程：
#   1) sd 0x1122334455667788 -> 0x80100000（WR_MISS 写 cache）
#   2) fence.i -> 脏行写回 pmem，pmem[0x100000..0x100007] = 0x1122334455667788
#   3) sw 0xdeadbeef -> 0x80100008（另一 8B 槽位；WR_MISS 重新读行，再部分写）
#   4) 再写回、驱逐后 ld 0x80100000 读回，应仍 = 0x1122334455667788（槽位0 必须保留 pmem 值）
#   5) 结果写回 SRAM 供 tb 检查，然后 ebreak
	.section .text
	.globl _start
_start:
	# 1) 先写满四个 8B 槽位并回写 pmem
	li   s0, 0x80100000
	li   s1, 0x1122334455667788>>32
	slli s1, s1, 32
	li   s2, 0x1122334455667788 & 0xffffffff
	or   s1, s1, s2
	sd   s1, 0(s0)            # WR_MISS 写 0x80100000
	sd   s1, 8(s0)            # 高 32 位仍须保留
	sd   s1, 16(s0)
	sd   s1, 24(s0)
	fence.i                    # 写回 pmem

	# FENCE.I 只清脏位。用两个同组异 tag 的地址驱逐原行，确保 sw 走重填。
	li   t1, 0x80100800
	ld   t2, 0(t1)
	li   t1, 0x80101000
	ld   t2, 0(t1)

	# 3) 部分 store 到另一 8B 槽位（触发新一轮 WR_MISS + WR_RELOAD）
	li   s3, 0xdeadbeef
	sw   s3, 8(s0)            # 写 0x80100008 低 4 字节

	# 4) 再次写回并驱逐，逐槽比较真实存储的 32B。
	fence.i
	li   t1, 0x80100800
	ld   t2, 0(t1)
	li   t1, 0x80101000
	ld   t2, 0(t1)
	ld   s4, 0(s0)            # 应为 0x1122334455667788

	# 5) 校验和写回 SRAM
	li   s6, 0x0f000000
	sd   s4, 0(s6)            # 槽位0 读回
	ld   s5, 8(s0)
	sd   s5, 8(s6)            # 槽位1 = 0x11223344deadbeef
	ld   s5, 16(s0)
	sd   s5, 16(s6)
	ld   s5, 24(s0)
	sd   s5, 24(s6)
	li   a0, 0
	ebreak
	1: j 1b
