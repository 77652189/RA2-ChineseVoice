"""Red Alert 2 / Yuri's Revenge MIX archives: read (plain, encrypted, nested) and write (plain)."""
import base64
import struct
import zlib

from .blowfish import Blowfish

_KEY = int.from_bytes(base64.b64decode('AihRvNoIbTn85FZRYNZRcT+i6KpU+maCsEqr3Q5q+LDB5tH7Tz2qQ38V')[2:], 'big')
CHECKSUM, ENCRYPTED = 0x10000, 0x20000


def file_id(name):
    """CRC32 of the upper-case name, padded the Westwood way (length of the tail, then its first byte repeated)."""
    n = name.upper().encode('latin-1')
    tail = len(n) & 3
    if tail:
        start = len(n) - tail
        n += bytes([tail]) + bytes([n[start]]) * (3 - tail)
    return zlib.crc32(n) & 0xffffffff


def _blowfish_key(src):
    out = b''.join(pow(int.from_bytes(src[i:i + 40], 'little'), 65537, _KEY).to_bytes(40, 'little')[:39] for i in (0, 40))
    return out[:56]


class Mix:
    """An archive inside an open file, starting at `base`. entries: {id: (absolute offset, size)}."""

    def __init__(self, f, base=0, size=None):
        self.f, self.base = f, base
        f.seek(base)
        head = f.read(4)
        flags = struct.unpack('<I', head)[0]
        if flags & 0xffff or flags & ~(CHECKSUM | ENCRYPTED):      # old layout: count first, no flags
            self.flags = None
            f.seek(base)
            count, _ = struct.unpack('<HI', f.read(6))
            start = base + 6 + 12 * count
            raw = f.read(12 * count)
        elif flags & ENCRYPTED:
            self.flags = flags
            cipher = Blowfish(_blowfish_key(f.read(80)))
            h = cipher.decrypt(f.read(8))
            count = struct.unpack('<H', h[:2])[0]
            n = (6 + 12 * count + 7) // 8 * 8
            h += cipher.decrypt(f.read(n - 8))
            raw, start = h[6:6 + 12 * count], base + 84 + n
        else:
            self.flags = flags
            count, _ = struct.unpack('<HI', f.read(6))
            raw, start = f.read(12 * count), base + 10 + 12 * count
        if len(raw) != 12 * count:
            raise ValueError('not a mix')
        self.entries = {i: (start + o, s) for i, o, s in struct.iter_unpack('<III', raw)}

    def __contains__(self, name):
        return file_id(name) in self.entries

    def read(self, name):
        o, s = self.entries[name if isinstance(name, int) else file_id(name)]
        self.f.seek(o)
        return self.f.read(s)

    def sub(self, name):
        o, s = self.entries[name if isinstance(name, int) else file_id(name)]
        return Mix(self.f, o, s)


def build(files):
    """{name or id: bytes} -> an unencrypted mix. The game finds entries by binary search on the signed id."""
    ids = {(k if isinstance(k, int) else file_id(k)): v for k, v in files.items()}
    order = sorted(ids, key=lambda i: i - (1 << 32) if i >> 31 else i)
    table, body, at = b'', [], 0
    for i in order:
        table += struct.pack('<III', i, at, len(ids[i]))
        body.append(ids[i])
        at += len(ids[i])
    return struct.pack('<IHI', 0, len(order), at) + table + b''.join(body)
