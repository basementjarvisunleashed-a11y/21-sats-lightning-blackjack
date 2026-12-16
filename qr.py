"""Minimal QR Code encoder (byte mode, ECC level M, versions 1-10).

Stdlib only, written for HGX Arcade join/invoice QR codes. Produces a
module matrix; qr_svg() renders it. Reed-Solomon over GF(256) with
primitive polynomial x^8+x^4+x^3+x^2+1 (0x11D), mask chosen by the
standard penalty rules.
"""

_ECC_PER_BLOCK_M = (-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26)
_NUM_BLOCKS_M = (-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5)
_ALIGN = ((), (), (6, 18), (6, 22), (6, 26), (6, 30), (6, 34),
          (6, 22, 38), (6, 24, 42), (6, 26, 46), (6, 28, 50))

# GF(256) tables
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_divisor(degree):
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for i in range(len(result)):
            result[i] = _gf_mul(result[i], root)
            if i + 1 < len(result):
                result[i] ^= result[i + 1]
        root = _gf_mul(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


def _num_raw_data_modules(version):
    result = (16 * version + 128) * version + 64
    if version >= 2:
        num_align = version // 7 + 2
        result -= (25 * num_align - 10) * num_align - 55
        if version >= 7:
            result -= 36
    return result


def _data_capacity_bits(version):
    return (_num_raw_data_modules(version) // 8
            - _ECC_PER_BLOCK_M[version] * _NUM_BLOCKS_M[version]) * 8


def _encode_data_codewords(data, version):
    capacity = _data_capacity_bits(version)
    bits = []

    def append(value, length):
        for i in range(length - 1, -1, -1):
            bits.append((value >> i) & 1)

    append(0b0100, 4)  # byte mode
    append(len(data), 8 if version <= 9 else 16)
    for b in data:
        append(b, 8)
    if len(bits) > capacity:
        raise ValueError("data too long for QR version")
    append(0, min(4, capacity - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    pad = (0xEC, 0x11)
    i = 0
    while len(bits) < capacity:
        append(pad[i % 2], 8)
        i += 1
    out = []
    for i in range(0, len(bits), 8):
        byte = 0
        for bit in bits[i:i + 8]:
            byte = (byte << 1) | bit
        out.append(byte)
    return out


def _add_ecc_and_interleave(data_codewords, version):
    num_blocks = _NUM_BLOCKS_M[version]
    ecc_len = _ECC_PER_BLOCK_M[version]
    raw_codewords = _num_raw_data_modules(version) // 8
    num_short_blocks = num_blocks - raw_codewords % num_blocks
    short_block_len = raw_codewords // num_blocks
    blocks = []
    divisor = _rs_divisor(ecc_len)
    k = 0
    for i in range(num_blocks):
        dat_len = short_block_len - ecc_len + (0 if i < num_short_blocks
                                               else 1)
        block = data_codewords[k:k + dat_len]
        k += dat_len
        blocks.append((block, _rs_remainder(block, divisor)))
    result = []
    for i in range(max(len(b[0]) for b in blocks)):
        for block, _ in blocks:
            if i < len(block):
                result.append(block[i])
    for i in range(ecc_len):
        for _, ecc in blocks:
            result.append(ecc[i])
    return result


class _Qr:
    def __init__(self, version, data_codewords):
        self.version = version
        self.size = version * 4 + 17
        self.modules = [[False] * self.size for _ in range(self.size)]
        self.is_function = [[False] * self.size
                            for _ in range(self.size)]
        self._draw_function_patterns()
        self._draw_codewords(data_codewords)

    def _set(self, x, y, dark):
        if 0 <= x < self.size and 0 <= y < self.size:
            self.modules[y][x] = dark
            self.is_function[y][x] = True

    def _draw_function_patterns(self):
        size = self.size
        # timing
        for i in range(size):
            self._set(6, i, i % 2 == 0)
            self._set(i, 6, i % 2 == 0)
        # finder patterns
        for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    dist = max(abs(dx), abs(dy))
                    self._set(cx + dx, cy + dy, dist != 2 and dist != 4)
        # alignment patterns
        align = _ALIGN[self.version]
        for i, cy in enumerate(align):
            for j, cx in enumerate(align):
                if (i == 0 and j == 0) or (i == 0 and j == len(align) - 1) \
                        or (i == len(align) - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._set(cx + dx, cy + dy,
                                  max(abs(dx), abs(dy)) != 1)
        # reserve format bits (drawn after masking) + dark module
        self._draw_format_bits(0)
        self._draw_version_bits()

    def _draw_format_bits(self, mask):
        data = 0b00 << 3 | mask  # ECC level M format indicator = 00
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data << 10 | rem) ^ 0x5412
        size = self.size

        def bit(i):
            return ((bits >> i) & 1) != 0

        for i in range(6):
            self._set(8, i, bit(i))
        self._set(8, 7, bit(6))
        self._set(8, 8, bit(7))
        self._set(7, 8, bit(8))
        for i in range(9, 15):
            self._set(14 - i, 8, bit(i))
        for i in range(8):
            self._set(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self._set(8, size - 15 + i, bit(i))
        self._set(8, size - 8, True)  # dark module

    def _draw_version_bits(self):
        if self.version < 7:
            return
        rem = self.version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = self.version << 12 | rem
        for i in range(18):
            dark = ((bits >> i) & 1) != 0
            self._set(self.size - 11 + i % 3, i // 3, dark)
            self._set(i // 3, self.size - 11 + i % 3, dark)

    def _draw_codewords(self, data):
        size = self.size
        i = 0  # bit index
        right = size - 1
        upward = True
        while right >= 1:
            if right == 6:
                right = 5
            ys = range(size - 1, -1, -1) if upward else range(size)
            for y in ys:
                for x in (right, right - 1):
                    if not self.is_function[y][x]:
                        bit = False
                        if i < len(data) * 8:
                            bit = ((data[i >> 3] >> (7 - (i & 7))) & 1) != 0
                        self.modules[y][x] = bit
                        i += 1
            upward = not upward
            right -= 2

    def apply_mask(self, mask):
        for y in range(self.size):
            for x in range(self.size):
                if self.is_function[y][x]:
                    continue
                if mask == 0:
                    invert = (x + y) % 2 == 0
                elif mask == 1:
                    invert = y % 2 == 0
                elif mask == 2:
                    invert = x % 3 == 0
                elif mask == 3:
                    invert = (x + y) % 3 == 0
                elif mask == 4:
                    invert = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    invert = (x * y) % 2 + (x * y) % 3 == 0
                elif mask == 6:
                    invert = ((x * y) % 2 + (x * y) % 3) % 2 == 0
                else:
                    invert = ((x + y) % 2 + (x * y) % 3) % 2 == 0
                if invert:
                    self.modules[y][x] = not self.modules[y][x]
        self._draw_format_bits(mask)

    def penalty(self):
        size, m = self.size, self.modules
        result = 0
        # runs of same color in rows/columns
        for horizontal in (True, False):
            for a in range(size):
                run_color, run_len = None, 0
                for b in range(size):
                    color = m[a][b] if horizontal else m[b][a]
                    if color == run_color:
                        run_len += 1
                        if run_len == 5:
                            result += 3
                        elif run_len > 5:
                            result += 1
                    else:
                        run_color, run_len = color, 1
        # 2x2 blocks
        for y in range(size - 1):
            for x in range(size - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    result += 3
        # finder-like patterns
        for horizontal in (True, False):
            for a in range(size):
                bits = 0
                for b in range(size):
                    color = m[a][b] if horizontal else m[b][a]
                    bits = ((bits << 1) & 0x7FF) | (1 if color else 0)
                    if b >= 10 and bits in (0b10111010000, 0b00001011101):
                        result += 40
        # balance
        dark = sum(sum(1 for c in row if c) for row in m)
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        result += k * 10
        return result


def encode(text):
    """Return (version, modules) for text (UTF-8 byte mode, ECC M)."""
    data = text.encode("utf-8")
    for version in range(1, 11):
        length_bits = 8 if version <= 9 else 16
        if 4 + length_bits + len(data) * 8 <= _data_capacity_bits(version):
            break
    else:
        raise ValueError("text too long for QR (max ~213 bytes)")
    codewords = _add_ecc_and_interleave(
        _encode_data_codewords(data, version), version)
    best, best_penalty = None, None
    for mask in range(8):
        qr = _Qr(version, codewords)
        qr.apply_mask(mask)
        penalty = qr.penalty()
        if best_penalty is None or penalty < best_penalty:
            best, best_penalty = qr, penalty
    return version, best.modules


def qr_svg(text, scale=8, border=4, dark="#000000", light="#ffffff"):
    version, modules = encode(text)
    size = len(modules)
    dim = (size + border * 2) * scale
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" '
             f'viewBox="0 0 {dim} {dim}" width="{dim}" height="{dim}" '
             f'role="img" aria-label="QR code">',
             f'<rect width="{dim}" height="{dim}" fill="{light}"/>']
    for y, row in enumerate(modules):
        for x, cell in enumerate(row):
            if cell:
                parts.append(
                    f'<rect x="{(x + border) * scale}" '
                    f'y="{(y + border) * scale}" width="{scale}" '
                    f'height="{scale}" fill="{dark}"/>')
    parts.append("</svg>")
    return "".join(parts)
