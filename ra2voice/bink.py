"""Bink 1 (BIKi) movies: replace the sound track, leave every video byte alone.

Audio is Bink's RDFT codec: blocks of frame_len interleaved samples, neighbouring blocks overlap by 1/16 and are
cross-faded, 25 critical bands with one quantiser each, coefficients packed in runs of 8 with a common bit width.
Each video frame starts with one audio packet (u32 size, u32 decoded bytes, blocks aligned to 32 bits).
"""
import struct

import numpy as np

CRITICAL = [100, 200, 300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700, 3150, 3700, 4400, 5300, 6400,
            7700, 9500, 12000, 15500, 24500]
RLE = [2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 32, 64]


class Format:
    def __init__(self, rate, channels):
        bits = 9 if rate < 22050 else 10 if rate < 44100 else 11
        self.n = n = 1 << (bits + (channels == 2))
        self.rate, self.channels, self.overlap = rate, channels, n // 16
        half = (rate * channels + 1) // 2
        k = 1
        while k < 25 and half > CRITICAL[k - 1]:
            k += 1
        self.bands = [2] + [(CRITICAL[i - 1] * n // half) & ~1 for i in range(1, k)] + [n]
        self.count = k
        self.quant = np.exp(np.arange(96) * 0.15289164787221953823)
        # band of every coefficient (the decoder switches when it reaches bands[k])
        self.band = np.clip(np.searchsorted(self.bands[:k], np.arange(n), side='right') - 1, 0, k - 1)

    @property
    def step(self):
        return self.n - self.overlap


class Bik:
    def __init__(self, data):
        self.data = data
        if data[:3] != b'BIK':
            raise ValueError('not a Bink movie')
        self.frames, self.largest = struct.unpack_from('<II', data, 8)
        self.fps = struct.unpack_from('<I', data, 28)[0] / struct.unpack_from('<I', data, 32)[0]
        self.tracks = struct.unpack_from('<I', data, 40)[0]
        if self.tracks != 1:
            raise ValueError(f'{self.tracks} sound tracks')
        self.rate, flags = struct.unpack_from('<HH', data, 48)
        self.channels = 2 if flags & 0x2000 else 1
        if flags & 0x1000:
            raise ValueError('DCT audio')
        self.table = 56
        raw = np.frombuffer(data, '<u4', self.frames + 1, self.table)
        self.keys, self.offsets = raw & 1, raw & ~np.uint32(1)
        self.fmt = Format(self.rate, self.channels)

    def packets(self):
        """[(audio packet bytes without its size field, video bytes)] per frame"""
        for a, b in zip(self.offsets[:-1], self.offsets[1:]):
            f = self.data[a:b]
            n = struct.unpack_from('<I', f)[0]
            yield f[4:4 + n], f[4 + n:]


class _Bits:
    def __init__(self, b):
        self.v, self.p = int.from_bytes(b, 'little'), 0

    def get(self, n):
        r = (self.v >> self.p) & ((1 << n) - 1)
        self.p += n
        return r


def decode_blocks(packet, fmt):
    """Coefficient blocks of one packet, in 16-bit sample units times sqrt(n)/2 (slow; for checking)."""
    out, b, end = [], _Bits(packet[4:]), (len(packet) - 4) * 8
    while b.p < end:
        c = np.zeros(fmt.n)
        for i in (0, 1):
            e = b.get(5)
            m = b.get(23)
            c[i] = m * 2.0 ** (e - 23) * (-1 if b.get(1) else 1)
        q = fmt.quant[np.minimum([b.get(8) for _ in range(fmt.count)], 95)]
        i = 2
        while i < fmt.n:
            j = min(fmt.n, i + (RLE[b.get(4)] * 8 if b.get(1) else 8))
            w = b.get(4)
            if w:
                for i in range(i, j):
                    v = b.get(w)
                    if v:
                        c[i] = (-v if b.get(1) else v) * q[fmt.band[i]]
            i = j
        out.append(c)
        b.p = -(-b.p // 32) * 32
    return out


def synth(blocks, fmt):
    """Blocks -> interleaved samples."""
    out, prev = [], None
    ramp = (np.arange(fmt.overlap) if fmt.channels else 0) / fmt.overlap
    for c in blocks:
        s = np.zeros(fmt.n // 2 + 1, complex)
        s[0], s[-1] = c[0], c[1]
        s[1:-1] = c[2::2] - 1j * c[3::2]
        x = np.fft.irfft(s, fmt.n) * np.sqrt(fmt.n)
        if prev is not None:
            x[:fmt.overlap] = prev * (1 - ramp) + x[:fmt.overlap] * ramp
        prev = x[-fmt.overlap:].copy()
        out.append(x[:-fmt.overlap])
    return np.concatenate(out)


def _float_bits(v):
    """29 bits: 5 exponent, 23 mantissa, 1 sign."""
    a = abs(float(v))
    e = min(31, max(0, int(np.frexp(a)[1]))) if a else 0
    m = min((1 << 23) - 1, int(round(a * 2.0 ** (23 - e))))
    return e | m << 5 | (v < 0) << 28


def encode_block(x, fmt):
    """fmt.n interleaved samples (16-bit scale) -> one coded block."""
    s = np.fft.rfft(x) / np.sqrt(fmt.n)
    c = np.empty(fmt.n)
    c[0], c[1] = s[0].real, s[-1].real
    c[2::2], c[3::2] = s[1:-1].real, -s[1:-1].imag
    q = np.zeros(fmt.count, int)
    top = fmt.rate * fmt.channels / 2
    for k in range(fmt.count):
        part = c[max(2, fmt.bands[k]):fmt.bands[k + 1]]
        if len(part):
            hz = fmt.bands[k] / fmt.n * top / fmt.channels          # of one channel
            want = np.sqrt((part ** 2).mean()) * (0.22 if hz < 4500 else 0.4 if hz < 9000 else 0.7)
            want = max(want, np.abs(part).max() / 32000, 1.0)
            q[k] = min(95, max(0, int(round(np.log(want) / 0.15289164787221953823))))
    step = fmt.quant[q][fmt.band]
    v = np.rint(c / step).astype(np.int64)
    v[:2] = 0
    a = np.abs(v[2:])
    pad = np.r_[a, np.zeros(2, np.int64)].reshape(-1, 8)             # the last run is two coefficients short
    width = np.ceil(np.log2(pad.max(1) + 1)).astype(np.int64)
    w = np.repeat(width, 8)[:len(a)]
    # tokens in stream order: per run a header (flag 0, width), then value and sign of each coefficient
    val = np.zeros((len(width), 17), np.int64)
    ln = np.zeros_like(val)
    val[:, 0], ln[:, 0] = width << 1, 5
    val[:, 1::2], ln[:, 1::2] = pad, width[:, None]
    neg = np.r_[v[2:] < 0, False, False].reshape(-1, 8)
    val[:, 2::2], ln[:, 2::2] = neg, pad > 0
    ln[-1, 13:] = 0
    vals = np.r_[_float_bits(c[0]), _float_bits(c[1]), q, val.ravel()]
    lens = np.r_[29, 29, np.full(fmt.count, 8), ln.ravel()]
    start = np.cumsum(lens) - lens
    bits = (np.repeat(vals, lens) >> (np.arange(lens.sum()) - np.repeat(start, lens))) & 1
    out = np.packbits(bits.astype(np.uint8), bitorder='little').tobytes()
    return out + bytes(-len(out) % 4)


def replace_audio(data, samples):
    """data: a movie; samples: float/int array [frames, channels] in 16-bit scale -> the movie with that sound track."""
    m = Bik(data)
    fmt, step = m.fmt, m.fmt.step
    x = np.asarray(samples, float).reshape(-1)
    packets = list(m.packets())
    blocks = [struct.unpack_from('<I', a)[0] // (2 * step) if a else 0 for a, _ in packets]
    need = sum(blocks) * step + fmt.overlap
    x = np.clip(np.r_[x[:need], np.zeros(max(0, need - len(x)))], -32768, 32767)
    body, offsets, largest, at, pos = [], [], 0, m.table + 4 * (m.frames + 1), 0
    for (old, video), n in zip(packets, blocks):
        if n:
            coded = old[:4] + b''.join(encode_block(x[(pos + k) * step:(pos + k) * step + fmt.n], fmt) for k in range(n))
            pos += n
        else:
            coded = old
        frame = struct.pack('<I', len(coded)) + coded + video
        body.append(frame)
        offsets.append(at)
        largest = max(largest, len(frame))
        at += len(frame)
    offsets.append(at)
    head = bytearray(data[:m.table])
    struct.pack_into('<I', head, 4, at - 8)
    struct.pack_into('<I', head, 12, largest)
    table = (np.array(offsets, np.uint32) | m.keys).astype('<u4').tobytes()
    return bytes(head) + table + b''.join(body)
