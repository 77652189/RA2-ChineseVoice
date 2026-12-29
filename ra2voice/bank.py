"""audio.idx / audio.bag (the sound bank of both games): read, decode, replace clips."""
import io
import struct
import wave

import numpy as np

STEP = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118,
        130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060,
        1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484,
        7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767]
ADJ = [-1, -1, -1, -1, 2, 4, 6, 8]
STEREO, PCM, UNK4, IMA = 1, 2, 4, 8


def _step(p, ix, n):
    s = STEP[ix]
    d = (s >> 3) + (s >> 2 if n & 1 else 0) + (s >> 1 if n & 2 else 0) + (s if n & 4 else 0)
    p = max(-32768, min(32767, p - d if n & 8 else p + d))
    return p, max(0, min(88, ix + ADJ[n & 7]))


def ima_decode(b, block):
    """Mono MS IMA ADPCM blocks (header: first sample, step index, 0; then low nibble first)."""
    out = []
    for i in range(0, len(b) - 3, block):
        k = b[i:i + block]
        p, ix = struct.unpack('<hB', k[:3])
        ix = min(ix, 88)
        out.append(p)
        for y in k[4:]:
            p, ix = _step(p, ix, y & 15)
            out.append(p)
            p, ix = _step(p, ix, y >> 4)
            out.append(p)
    return np.array(out, dtype=np.int16)


def ima_encode(pcm, block=512):
    per, out, ix = 1 + (block - 4) * 2, bytearray(), 0
    pcm = [int(v) for v in pcm]
    pcm += [0] * (-len(pcm) % per)
    for i in range(0, len(pcm), per):
        p = pcm[i]
        out += struct.pack('<hBB', p, ix, 0)
        nib = []
        for v in pcm[i + 1:i + per]:
            s, d = STEP[ix], v - p
            n = 8 if d < 0 else 0
            d = abs(d)
            if d >= s:
                n |= 4
                d -= s
            if d >= s >> 1:
                n |= 2
                d -= s >> 1
            if d >= s >> 2:
                n |= 1
            p, ix = _step(p, ix, n)
            nib.append(n)
        out += bytes(a | b << 4 for a, b in zip(nib[::2], nib[1::2]))
    return bytes(out)


class Bank:
    def __init__(self, idx, bag):
        self.magic, self.version, count = struct.unpack('<4sII', idx[:12])
        self.clips = []                    # [name, data, rate, flags, block]
        for i in range(count):
            n, off, size, rate, flags, block = struct.unpack_from('<16sIIIII', idx, 12 + 36 * i)
            self.clips.append([n, bag[off:off + size], rate, flags, block])
        self.at = {c[0].split(b'\0')[0].decode('latin-1').lower(): i for i, c in enumerate(self.clips)}

    def decode(self, name):
        _, data, rate, flags, block = self.clips[self.at[name]]
        if flags & IMA:
            pcm = ima_decode(data, block)
        else:
            pcm = np.frombuffer(data[:len(data) & ~1], '<i2')
        return (pcm[::2] if flags & STEREO else pcm), rate

    def replace(self, name, pcm, rate=22050):
        """Mono int16 -> an IMA clip under the same name (the index keeps its order: the game may search it)."""
        c = self.clips[self.at[name]]
        c[1:] = [ima_encode(pcm), rate, 12, 512]

    def write(self):
        idx, bag = [struct.pack('<4sII', self.magic, self.version, len(self.clips))], []
        at = 0
        for n, data, rate, flags, block in self.clips:
            idx.append(struct.pack('<16sIIIII', n, at, len(data), rate, flags, block))
            bag.append(data)
            at += len(data)
        return b''.join(idx), b''.join(bag)


def wav_bytes(pcm, rate=22050):
    f = io.BytesIO()
    with wave.open(f, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.asarray(pcm, dtype='<i2').tobytes())
    return f.getvalue()


def wav_decode(b):
    """The loose speech files of audio.mix: RIFF, IMA ADPCM or PCM16 -> (mono int16, rate)."""
    at, fmt, data, fact = 12, None, b'', None
    while at + 8 <= len(b):
        tag, n = struct.unpack_from('<4sI', b, at)
        if tag == b'fmt ':
            fmt = struct.unpack_from('<HHIIHH', b, at + 8)
        elif tag == b'fact':
            fact = struct.unpack_from('<I', b, at + 8)[0]
        elif tag == b'data':
            data = b[at + 8:at + 8 + n]
        at += 8 + n + (n & 1)
    if fmt[0] == 17:
        return ima_decode(data, fmt[4])[:fact], fmt[2]
    x = np.frombuffer(data[:len(data) & ~1], '<i2')
    return (x[::2] if fmt[1] == 2 else x), fmt[2]


def wav_ima_bytes(pcm, rate=22050, block=512):
    """The same layout the game ships: WAVE_FORMAT_IMA_ADPCM mono."""
    data = ima_encode(pcm, block)
    per = 1 + (block - 4) * 2
    fmt = struct.pack('<HHIIHHHH', 17, 1, rate, rate * block // per, block, 4, 2, per)
    body = (b'WAVE' + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'fact' + struct.pack('<II', 4, len(pcm))
            + b'data' + struct.pack('<I', len(data)) + data)
    return b'RIFF' + struct.pack('<I', len(body)) + body
