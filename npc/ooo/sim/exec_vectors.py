"""Generate deterministic RV64IM execution and MDU vectors for exec_tb.sv."""

import itertools
import random

MASK = (1 << 64) - 1
PC = 0x30000000
SEED = 420


def signed(value, bits=64):
    sign = 1 << (bits - 1)
    return (value + sign) % (2 * sign) - sign


def mdu_result(op, width, x, y):
    """Use arbitrary precision products and division truncated toward zero."""
    a, b = x % (1 << width), y % (1 << width)
    if op in (1, 2, 4, 6):
        a = signed(a, width)
    if op in (1, 4, 6):
        b = signed(b, width)
    if op < 4:
        return a * b if op == 0 else (a * b) >> 64
    quotient = -1
    if b:
        quotient = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            quotient = -quotient
    return quotient if op in (4, 5) else a - b * quotient


def mdu_vectors(rng):
    corners = (0, 1, 2, MASK, MASK - 1, 1 << 63, 1 << 31,
               (1 << 63) - 1, 0xffffffff, 0xfffffffe)
    for width, op in itertools.product((64, 32), range(8)):
        if width == 32 and op in (1, 2, 3):
            continue  # No high half multiplies in OP-32.
        insn = (0x02000033 if width == 64 else 0x0200003b) | (op << 12)
        extra = ((rng.getrandbits(64), rng.getrandbits(64)) for _ in range(150))
        for x, y in itertools.chain(itertools.product(corners, repeat=2), extra):
            yield insn, x, y, signed(mdu_result(op, width, x, y), width)


def execute(insn, x, y, result=None, cause=None, target=None, addr=None):
    # Presence flags make zero a checkable value for every field.
    return (insn, x, y, int(result is not None), result or 0,
            int(cause is not None), cause or 0, int(target is not None), target or 0,
            int(addr is not None), addr or 0)


def legal_encoding(word, reg, op, f7):
    """Classify all OP/OP-IMM funct3/funct7 pairs, including W variants."""
    base = not word or op in (0, 1, 5)
    if reg:
        if f7 == 1:
            return not word or op in (0, 4, 5, 6, 7)
        return (base and f7 == 0) or (op in (0, 5) and f7 == 32)
    if op in (1, 5):
        # Bit 25 belongs to shamt only for 64-bit shifts.
        prefix = f7 if word else f7 & ~1
        return prefix == 0 or (op == 5 and prefix == 32)
    return base


def alu_vectors(rng):
    for word, reg, op in itertools.product(range(2), range(2), range(8)):
        base = 0x13 | (reg << 5) | (word << 3) | (op << 12)
        width = 32 if word else 64
        for _ in range(64):
            x, y = rng.getrandbits(64), rng.getrandbits(64)
            alternate = rng.randrange(2) if op == 5 or (op == 0 and reg) else 0
            b = y if reg else signed(y, 12)
            if not reg and op in (1, 5):
                b = y % width
            insn = base | (alternate << 30) | (0 if reg else (b & 0xfff) << 20)
            if word and op not in (0, 1, 5):
                yield execute(insn, x, y, cause=2)
                continue
            shift_in = signed(x, width) if alternate else x % (1 << width)
            result = (x - b if alternate else x + b, x << (b % width),
                      int(signed(x) < signed(b)), int(x < (b & MASK)), x ^ b,
                      shift_in >> (b % width), x | b, x & b)[op]
            yield execute(insn, x, y, signed(result, width))

        for f7 in range(128):
            cause = None if legal_encoding(word, reg, op, f7) else 2
            yield execute(base | (f7 << 25), rng.getrandbits(64), rng.getrandbits(64),
                          cause=cause)


def control_and_memory_vectors(rng):
    for _ in range(300):
        raw = rng.getrandbits(32)
        offset = signed(raw & 0x1ffffe, 21)
        jal = (0x6f | ((offset >> 20) & 1) << 31 | ((offset >> 1) & 0x3ff) << 21
               | ((offset >> 11) & 1) << 20 | ((offset >> 12) & 0xff) << 12)
        if offset % 4:
            yield execute(jal, 0, 0, cause=0)
        else:
            yield execute(jal, 0, 0, PC + 4, target=PC + offset)
        upper = raw & ~0xfff
        yield execute(0x37 | upper, 0, 0, signed(upper, 32))
        yield execute(0x17 | upper, 0, 0, PC + signed(upper, 32))

    for op, index in itertools.product(range(8), range(80)):
        x = rng.getrandbits(64)
        y = x if index % 4 == 0 else rng.getrandbits(64)
        offset = signed(rng.getrandbits(12) << 1, 13)
        branch = (0x63 | (op << 12) | ((offset >> 12) & 1) << 31
                  | ((offset >> 5) & 63) << 25 | ((offset >> 1) & 15) << 8
                  | ((offset >> 11) & 1) << 7)
        taken = (x == y, x != y, False, False, signed(x) < signed(y),
                 signed(x) >= signed(y), x < y, x >= y)[op]
        if op in (2, 3):
            yield execute(branch, x, y, cause=2)
        elif taken and offset % 4:
            yield execute(branch, x, y, cause=0)
        else:
            yield execute(branch, x, y, target=PC + offset if taken else None)

        imm = rng.getrandbits(12)
        addr = x + signed(imm, 12)
        jalr = 0x67 | (op << 12) | (imm << 20)
        if op or addr & 2:
            yield execute(jalr, x, y, cause=2 if op else 0)
        else:
            yield execute(jalr, x, y, PC + 4, target=addr & ~1)

        load = 0x03 | (op << 12) | (imm << 20)
        store = 0x23 | (op << 12) | ((imm >> 5) << 25) | ((imm & 31) << 7)
        misaligned = addr % (1 << (op & 3))
        yield execute(load, x, y, addr=addr, cause=2 if op == 7 else 4 if misaligned else None)
        yield execute(store, x, y, addr=addr, cause=2 if op >= 4 else 6 if misaligned else None)

    for insn, cause in ((0x73, 11), (0x100073, 3), (0xffffffff, 2),
                        (0x0f, None), (0x100f, 2), (0, 2)):
        yield execute(insn, 0, 0, cause=cause)


def write_vectors(name, rows, expected):
    count = 0
    with open(name, "w", encoding="ascii") as out:
        for count, row in enumerate(rows, 1):
            print(" ".join(f"{field & MASK:x}" for field in row), file=out)
    if count != expected:
        raise ValueError(f"{name}: expected {expected} vectors, generated {count}")


if __name__ == "__main__":
    rng = random.Random(SEED)
    write_vectors("m.vec", mdu_vectors(rng), 3250)
    write_vectors("ex.vec", itertools.chain(alu_vectors(rng), control_and_memory_vectors(rng)), 9610)
