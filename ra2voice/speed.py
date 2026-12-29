"""Speed patch for game.exe / gamemd.exe (Steam and 1.006 / 1.001 code; found by pattern, anything else is refused).

The game waits GameSpeed ticks (16 ms) per frame: slider 4 = 2 ticks (31 fps), slider 5 = 1 tick (62 fps).
- slider 4 becomes 4.5: it waits 2 and 1 ticks on alternating frames (about 42 fps);
- + and - (main keys or keypad) change the speed in a game and show it on screen;
- campaign missions, which the game holds at slider 4 unless started with -SPEEDCONTROL, start at 4.5 and can be changed.
Only the pacing of the single-player loop changes: network games take another branch, game logic is untouched.

  python -m ra2voice.speed GAME.EXE on|off|status
"""
import re
import struct
import sys

SITE = re.compile(rb'(?:\x8b\x35(....)|\xe8(....)\x90)\x8d\x4c\x24.\xe8....\x8b\x4c\x24.\xa3....\x89\x0d....\x89\x35....', re.S)
FRAME = re.compile(rb'\xa1(....)\x83\xe0\x07\x3c\x07\x75', re.S)          # mov eax,[Frame] / and eax,7 / cmp al,7 / jne
# mov al,[SpeedControl] / test al,al / jne site / 44 bytes: hold the speed at 2
LOCK = re.compile(rb'\xa0(....)\x84\xc0\x75\x2e(.{46})', re.S)
HOLD = re.compile(rb'\x8d\x4c\x24\x14\xc7\x05(....)\x02\x00\x00\x00\xe8', re.S)
OPEN = re.compile(rb'\xc6\x05....\x01\xc7\x05(....)\x02\x00\x00\x00\xeb', re.S)
SAY = re.compile(rb'\x68\x46\x40\x00\x00\x8d\x94\x24....\x51\x52\x6a\x00\x6a\x00\xb9(....)\xe8(....)', re.S)
NAMES = ['6（最快）', '5', '4.5', '3', '2', '1', '0（最慢）']             # by GameSpeed value
MARK = b'CNVSPEED2\0\0\0'
SAVED = 19                                                                # bytes of the lock block that are replaced
COLOR, FRAMES = 3, 120


def u32(b, at=0):
    return struct.unpack_from('<I', b, at)[0]


def sections(d):
    pe = u32(d, 0x3c)
    n, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    base = u32(d, pe + 52)
    for i in range(n):
        vs, va, rs, ro = struct.unpack_from('<IIII', d, pe + 24 + opt + 40 * i + 8)
        yield base + va, vs, ro, rs


def import_slot(d, name):
    secs, base = list(sections(d)), u32(d, u32(d, 0x3c) + 52)

    def off(rva):
        for va, vs, ro, rs in secs:
            if va <= base + rva < va + rs:
                return base + rva - va + ro
        raise ValueError('bad import table')
    at = off(u32(d, u32(d, 0x3c) + 24 + 104))
    while u32(d, at + 12):
        names, slots, i = u32(d, at) or u32(d, at + 16), u32(d, at + 16), 0
        while (t := u32(d, off(names) + 4 * i)):
            if not t >> 31 and d[off(t) + 2:off(t) + 3 + len(name)] == name + b'\0':
                return base + slots + 4 * i
            i += 1
        at += 20
    raise ValueError('import not found')


def cave(at, gs, frame, keys, box, say):
    p = lambda v: struct.pack('<I', v)                                    # noqa: E731
    c = b'\x53\x52\x31\xdb'                                               # push ebx / push edx / xor ebx,ebx
    for vk, op in ((0x6b, b'\x4b'), (0xbb, b'\x4b'), (0x6d, b'\x43'), (0xbd, b'\x43')):
        c += b'\x68' + p(vk) + b'\xff\x15' + p(keys) + b'\x66\x3d\x01\x80\x75\x01' + op   # down now and newly pressed
    show = (b'\xa3' + p(gs) + b'\x6a\x00\x6a' + bytes([FRAMES]) + b'\x68\x46\x40\x00\x00\x6a' + bytes([COLOR])
            + b'\xc1\xe0\x05\x05' + b'TABL' + b'\x50\x6a\x00\x6a\x00\xb9' + p(box) + b'\xe8' + b'CALL')
    step = b'\xa1' + p(gs) + b'\x01\xd8\x83\xf8\x06\x77' + bytes([len(show)]) + show
    c += b'\x85\xdb\x74' + bytes([len(step)]) + step
    c += b'\x8b\x35' + p(gs) + b'\x83\xfe\x02\x75\x0a\xf6\x05' + p(frame) + b'\x01\x74\x01\x4e' + b'\x5a\x5b\xc3'
    c = c.ljust(-(-len(c) // 16) * 16, b'\x90')
    c = c.replace(b'TABL', p(at + len(c)))
    i = c.index(b'CALL')
    c = c[:i] + struct.pack('<i', say - (at + i + 4)) + c[i + 4:]
    return c + b''.join(('游戏速度：' + n).encode('utf-16-le').ljust(32, b'\0') for n in NAMES)


def one(it):
    it = list(it)
    if len(it) != 1:
        raise ValueError('not a supported exe')
    return it[0]


def patch(d, on):
    va, vs, ro, rs = next(sections(d))
    text = d[ro:ro + rs]
    site = one(SITE.finditer(text)).start()
    frame = u32(one({m[1] for m in FRAME.finditer(text)}))
    lock = one(m for m in LOCK.finditer(text) if m.end() == site)
    flag, body = lock[1], lock[2]
    gs = one(m for m in (HOLD.match(body), OPEN.match(body)) if m)[1]
    say = one({(m[1], (va + m.end() + struct.unpack('<i', m[2])[0])) for m in SAY.finditer(text)
               if gs in text[m.start() - 0xa0:m.start()]})                # the "player changed the speed" message
    at = (vs + 15) & ~15
    code = cave(va + at + len(MARK) + SAVED + 1, u32(gs), frame, import_slot(d, b'GetAsyncKeyState'), u32(say[0]), say[1])
    size = len(MARK) + SAVED + 1 + len(code)
    old = text[at:at + size]
    if at + size > rs or (vs + 0xfff & ~0xfff) < at + size or not (old == bytes(size) or old.startswith(MARK)):
        raise ValueError('no room for the patch')
    original = old[len(MARK):len(MARK) + SAVED] if old.startswith(MARK) else body[:SAVED]
    out, b = bytearray(d), ro + lock.start(2)
    if on:
        out[ro + at:ro + at + size] = MARK + original + b'\x90' + code
        out[b:b + SAVED] = b'\xc6\x05' + flag + b'\x01\xc7\x05' + gs + b'\x02\x00\x00\x00\xeb' + bytes([len(body) - SAVED])
        out[ro + site:ro + site + 6] = b'\xe8' + struct.pack('<i', at + len(MARK) + SAVED + 1 - (site + 5)) + b'\x90'
    else:
        out[ro + at:ro + at + size] = bytes(size)
        out[b:b + SAVED] = original
        out[ro + site:ro + site + 6] = b'\x8b\x35' + gs
    return bytes(out)


if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read()
    if sys.argv[2] == 'status':
        print('on' if patch(data, True) == data else 'off' if patch(data, False) == data else 'unknown')
    else:
        open(sys.argv[1], 'wb').write(patch(data, sys.argv[2] == 'on'))
