"""Other people's game folders, faked from a clean copy: install, check, uninstall, everything must come back.

  python -X utf8 tools/compat_check.py PACKAGE_WITH_test.exe CLEAN_GAME_COPY [CASE ...]      (big files are hard links into the clean copy; never point it at the real game)
"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import csf, fnt                           # noqa: E402
from ra2voice.bink import Bik                           # noqa: E402
from ra2voice.mix import Mix, build, file_id            # noqa: E402

PKG, CLEAN = map(os.path.abspath, sys.argv[1:3])
WORK = os.path.join(ROOT, 'work', 'compat')
CORE = 'ra2.mix ra2md.mix language.mix langmd.mix game.exe gamemd.exe expandmd01.mix'.split()
MOVIES = 'movies01.mix movies02.mix movmd03.mix'.split()


def folder(name, files, taunts=True):
    d = os.path.join(WORK, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for f in files:
        os.link(os.path.join(CLEAN, f), os.path.join(d, f))
    if taunts:
        shutil.copytree(os.path.join(CLEAN, 'Taunts'), os.path.join(d, 'Taunts'))
    return d


def state(d):
    out = {}
    for r, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, d).lower()] = (os.path.getsize(p), hashlib.sha1(open(p, 'rb').read()).hexdigest() if os.path.getsize(p) < 9e6 else os.stat(p).st_ino)
    return out


def run(d, comps, games='ra2,yr'):
    r = subprocess.run([os.path.join(PKG, 'test.exe'), '--dir', d, '--games', games, '--components', comps], capture_output=True, text=True, encoding='mbcs', errors='replace')
    return r.stdout.strip()


def installed(d):
    return json.load(open(os.path.join(d, 'CNVoice.json'), encoding='utf-8'))


def bag(path, inner=None):
    m = Mix(open(path, 'rb'))
    m = m.sub(inner) if inner else m
    idx, b = m.read('audio.idx'), m.read('audio.bag')
    return {idx[p:p + 16].split(b'\0')[0].decode().lower(): b[struct.unpack_from('<I', idx, p + 16)[0]:][:struct.unpack_from('<I', idx, p + 20)[0]] for p in range(12, len(idx) - 35, 36)}


def english():
    """Steam in English: no loose text, no font, upper-case names; one movie differs in its sound, one in the picture, one in frame rate."""
    d = folder('english', CORE + ['movmd03.mix'])
    src = open(os.path.join(CLEAN, 'movies01.mix'), 'rb')
    m = Mix(src)
    ids = [i for i in sorted(m.entries, key=lambda i: m.entries[i][1]) if m.read(i)[:3] == b'BIK' and os.path.exists(os.path.join(ROOT, 'work', 'movies', 'out', f'ra2_{i:08x}.bik'))][:3]
    f = {i: bytearray(m.read(i)) for i in ids}
    a = Bik(bytes(f[ids[0]]))
    f[ids[0]][int(a.offsets[2]) + 12] ^= 0xff                       # inside a sound packet
    b = Bik(bytes(f[ids[1]]))
    f[ids[1]][int(b.offsets[3]) - 3] ^= 0xff                        # inside a picture: must still get our sound
    struct.pack_into('<I', f[ids[2]], 28, 30)                       # another frame rate: cannot fit
    open(os.path.join(d, 'MOVIES01.MIX'), 'wb').write(build({i: bytes(x) for i, x in f.items()}))
    before = state(d)
    log = run(d, 'all')
    s = installed(d)
    assert set(s['ra2']) == set(s['yr']) == {'unit', 'eva', 'movie', 'taunt', 'text', 'speed'}, (s, log)
    got = Mix(open(os.path.join(d, s['ra2_movie']), 'rb'))
    ours = [open(os.path.join(ROOT, 'work', 'movies', 'out', f'ra2_{i:08x}.bik'), 'rb').read() for i in ids]
    assert got.read(ids[0]) == ours[0] and ids[2] not in got.entries, log
    x, y = Bik(got.read(ids[1])), Bik(ours[1])
    assert [p for p, _ in x.packets()] == [p for p, _ in y.packets()] and [v for _, v in x.packets()] != [v for _, v in y.packets()]
    assert sum(p != q for p, q in zip(got.read(ids[1]), ours[1])) == 1 and len(got.read(ids[1])) == len(ours[1])
    z = Mix(open(os.path.join(d, s['yr_movie']), 'rb'))            # every Yuri movie, byte for byte what we mixed
    assert all(z.read(i) == open(os.path.join(ROOT, 'work', 'movies', 'out', f'yr_{i:08x}.bik'), 'rb').read() for i in z.entries) and len(z.entries) > 40, len(z.entries)
    font = fnt.Font(open(os.path.join(d, 'game.fnt'), 'rb').read())
    need = {c for n in ('ra2.csf', 'ra2md.csf') for t in csf.parse(open(os.path.join(d, n), 'rb').read()).values() for c in t if '\u4e00' <= c <= '\u9fff'}
    assert max(Counter(font.index[0x4e00:0x9fa6]).values()) < 5, 'boxes left'          # the stock font shares one box among 3644 characters
    assert all(font.has(c) for c in need)
    return d, before, log


def mod():
    """A big mod: own voice bank (one changed clip, one new), own rules, own text."""
    d = folder('mod', CORE)
    m = Mix(open(os.path.join(CLEAN, 'langmd.mix'), 'rb')).sub('audiomd.mix')
    idx, b = bytearray(m.read('audio.idx')), m.read('audio.bag')
    names = [idx[p:p + 16].split(b'\0')[0].decode().lower() for p in range(12, len(idx) - 35, 36)]
    p = 12 + 36 * names.index('vkirsea')
    struct.pack_into('<II', idx, p + 16, len(b), 1024)
    extra = bytearray(idx[p:p + 36])
    extra[:16] = b'modnewunit'.ljust(16, b'\0')
    idx += extra
    struct.pack_into('<I', idx, 8, len(names) + 1)
    b += bytes(range(256)) * 4
    open(os.path.join(d, 'expandmd56.mix'), 'wb').write(build({'audiomd.mix': build({'audio.idx': bytes(idx), 'audio.bag': b}), 'rulesmd.ini': b'[General]'}))
    before = state(d)
    log = run(d, 'all', 'yr')
    s = installed(d)
    assert int(s['yr_voice'][8:10]) > 56 and 'text' not in s['yr'] and 'unit' in s['yr'], (s, log)
    v, o = bag(os.path.join(d, s['yr_voice'])), bag(os.path.join(CLEAN, 'langmd.mix'), 'audiomd.mix')
    assert v['vkirsea'] == v['modnewunit'] == bytes(range(256)) * 4 and v['vkirata'] != o['vkirata']
    return d, before, log


def slim():
    """A slimmed-down repack: no movies, no taunts, extra text entries of its own, in a sub-folder of what the player picks."""
    d = folder('slim/games/RA2', CORE, taunts=False)
    h, e = csf.parse_full(open(os.path.join(PKG, 'files', 'text', 'ra2.csf'), 'rb').read())
    open(os.path.join(d, 'ra2.csf'), 'wb').write(csf.write(h, e[:50] + [('NAME:MyOwnUnit', '自制单位', None, 1)]))
    before = state(d)
    log = run(os.path.join(WORK, 'slim'), 'all')
    s = installed(d)
    assert set(s['ra2']) == {'unit', 'eva', 'text', 'speed'} | (set(s['ra2']) & {'taunt'}) and 'ra2_movie' not in s, (s, log)
    t = csf.parse(open(os.path.join(d, 'ra2.csf'), 'rb').read())
    assert t['NAME:MyOwnUnit'] == '自制单位' and len(t) == len({n for n, *_ in e}) + 1, (len(t), len({n for n, *_ in e}), len({n.lower() for n, *_ in e}))
    return d, before, log


def cncnet():
    """Ares launcher alone: the exe stays; CnCNet (own gamemd-spawn.exe): everything goes in.  No langmd.mix: voices are skipped, not fatal."""
    d = folder('ares', [f for f in CORE if f != 'langmd.mix'])
    open(os.path.join(d, 'Syringe.exe'), 'wb').write(b'x')
    before = state(d)
    log = run(d, 'all', 'yr')
    s = installed(d)
    assert 'speed' not in s['yr'] and 'unit' not in s['yr'] and 'text' in s['yr'], (s, log)
    open(os.path.join(d, 'gamemd-spawn.exe'), 'wb').write(b'x')
    log += '\n' + run(d, 'text,speed', 'yr')
    assert 'speed' in installed(d)['yr'], log
    os.remove(os.path.join(d, 'gamemd-spawn.exe'))
    return d, before, log


def broken():
    """Unreadable foreign mix and a font that is not one: never fatal."""
    d = folder('broken', CORE)
    open(os.path.join(d, 'expandmd44.mix'), 'wb').write(b'\0\0\3\0' + os.urandom(500))
    open(os.path.join(d, 'game.fnt'), 'wb').write(b'nonsense')
    before = state(d)
    log = run(d, 'unit,text', 'yr')
    assert installed(d)['yr'] == ['unit'], (installed(d), log)
    return d, before, log


if __name__ == '__main__':
    bad = 0
    for case in [english, mod, slim, cncnet, broken]:
        if sys.argv[3:] and case.__name__ not in sys.argv[3:]:
            continue
        try:
            d, before, log = case()
            out = run(d, 'none')
            after = state(d)
            diff = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
            print('PASS' if not diff else 'NOT RESTORED', case.__name__, sorted(diff)[:5] or '', '\n   ' + log.replace('\n', '\n   ') + ('\n   ' + out if diff else ''))
            bad += bool(diff)
        except (AssertionError, OSError, KeyError) as e:
            bad += 1
            print('FAIL', case.__name__, repr(e)[:1500])
    sys.exit(bad)
