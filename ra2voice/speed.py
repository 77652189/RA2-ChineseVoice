"""Speed 4.5: the game waits GameSpeed ticks (16 ms) per frame; slider 4 = 2 ticks (31 fps), slider 5 = 1 tick (62 fps).
The patch makes the slider-5 position wait 1 and 2 ticks on alternating frames (about 42 fps). Game logic, maps and network
data are untouched; the wait only paces the main loop.

  python -m ra2voice.speed GAME.EXE on|off|status
"""
import re
import struct
import sys

# mov esi,[GameSpeed] / lea ecx,[esp+n] / call SystemTimer / ... / mov [delay],esi
SITE = re.compile(rb'(?:\x8b\x35(....)|\xe8(....)\x90)\x8d\x4c\x24.\xe8....\x8b\x4c\x24.\xa3....\x89\x0d....\x89\x35....', re.S)
FRAME = re.compile(rb'\xa1(....)\x83\xe0\x07\x3c\x07\x75', re.S)           # mov eax,[Frame] / and eax,7 / cmp al,7
SETTER = re.compile(rb'\xc7\x05(....)\x02\x00\x00\x00\xe8....\xa3', re.S)   # mov [GameSpeed],2, just above the site
MARK = b'CNV45'


def sections(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    n, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    base = struct.unpack_from('<I', d, pe + 52)[0]
    for i in range(n):
        vs, va, rs, ro = struct.unpack_from('<IIII', d, pe + 24 + opt + 40 * i + 8)
        yield base + va, vs, ro, rs


def patch(d, on):
    va, vs, ro, rs = next(sections(d))
    text = d[ro:ro + rs]
    site, frame = list(SITE.finditer(text)), {m[1] for m in FRAME.finditer(text)}
    if len(site) != 1 or len(frame) != 1:
        raise ValueError('not a supported exe')
    s = site[0].start()
    gs = {m[1] for m in SETTER.finditer(text, s - 64, s)}
    if len(gs) != 1:
        raise ValueError('not a supported exe')
    gs, frame = gs.pop(), frame.pop()
    code = MARK + (b'\x8b\x35' + gs + b'\x83\xfe\x01\x75\x0a' + b'\xf6\x05' + frame + b'\x01\x74\x01\x46' + b'\xc3')
    at = (vs + 15) & ~15
    if at + len(code) > rs or text[at:at + len(code)] not in (bytes(len(code)), code):
        raise ValueError('no room for the patch')
    out = bytearray(d)
    if on:
        out[ro + at:ro + at + len(code)] = code
        out[ro + s:ro + s + 6] = b'\xe8' + struct.pack('<i', at + len(MARK) - (s + 5)) + b'\x90'
    else:
        out[ro + at:ro + at + len(code)] = bytes(len(code))
        out[ro + s:ro + s + 6] = b'\x8b\x35' + gs
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    first = pe + 24 + struct.unpack_from('<H', d, pe + 20)[0]                # .text must map the whole cave
    if vs < at + len(code) and rs <= (vs + 0xfff & ~0xfff):
        pass                                                                 # same page, already mapped
    elif vs < at + len(code):
        raise ValueError(f'cave outside the mapped page ({first})')
    return bytes(out)


if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read()
    if sys.argv[2] == 'status':
        print('on' if patch(data, True) == data else 'off' if patch(data, False) == data else 'unknown')
    else:
        open(sys.argv[1], 'wb').write(patch(data, sys.argv[2] == 'on'))
