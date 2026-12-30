"""Package folder for the installer: release/<name>/RA2CNVoiceSetup.exe + files/{voice.pak, movie.pak, text/*, package.json}.

  python -X utf8 tools/build_package.py VERSION [OUT_DIR]
voice.pak   our clips, already IMA-encoded; the installer splices them into the player's own audio archives
movie.pak   per movie: copy ranges of the player's own file + our new sound packets (tools/movie_mix.py makes work/movies/out)
"""
import concurrent.futures
import csv
import datetime
import hashlib
import json
import os
import shutil
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from ra2voice import audio_io, bank                           # noqa: E402

J = lambda *a: os.path.join(ROOT, *a)                          # noqa: E731
TEXT = ('ra2.csf', 'ra2md.csf', 'subtitle.txt', 'subtitlemd.txt')
# hosted manifest (manifest.json + patch files, one GitHub release each); the installer reads it when the player asks
UPDATE_URL = os.environ.get('RA2CNV_UPDATE_URL', 'https://github.com/77652189/RA2-ChineseVoice/releases/latest/download/manifest.json')
UPDATE_MIRRORS = []                                            # URL prefixes tried after a direct download fails


def component(name, store):
    if name.startswith('tau'):
        return 'taunt'
    return 'unit' if store == 'bag' else 'eva'                 # wav store: EVA, missions, tutorial, World Domination


def encoded(path):
    """(samples, IMA bytes); kept in work/ima because encoding every clip takes minutes."""
    raw = open(path, 'rb').read()
    c = J('work/ima', hashlib.sha1(raw).hexdigest())
    if os.path.exists(c):
        b = open(c, 'rb').read()
        return struct.unpack('<I', b[:4])[0], b[4:]
    pcm = audio_io.to_int16(audio_io.load_mono(path, 22050))
    d = bank.ima_encode(pcm)
    os.makedirs(J('work/ima'), exist_ok=True)
    with open(c + '.tmp', 'wb') as f:
        f.write(struct.pack('<I', len(pcm)) + d)
    os.replace(c + '.tmp', c)
    return len(pcm), d


def index():
    """What a package made now would hold: {voice: {clip: hash}, movie: {name: hash}, text: {file: hash}}. Patches are cut against it."""
    h = lambda q: hashlib.sha1(open(q, 'rb').read()).hexdigest()   # noqa: E731
    out = J('work/movies/out')
    return {'voice': {f[:-4]: h(J('voices', f)) for f in sorted(os.listdir(J('voices'))) if f.endswith('.wav')},
            'movie': {f[:-4]: h(os.path.join(out, f)) for f in sorted(os.listdir(out)) if f.endswith('.bik')} if os.path.isdir(out) else {},
            'text': {n: h(J('work/text_out', n)) for n in TEXT if os.path.exists(J('work/text_out', n))}}


def voice_pak(dst, only=None):
    store = {r['name'].lower(): r['store'] for r in csv.DictReader(open(J('lines/voice.csv'), encoding='utf-8-sig'))}
    store['spsydom'] = 'bag'
    names = [f[:-4] for f in sorted(os.listdir(J('voices'))) if f.endswith('.wav') and (f[:-4] in store or f.startswith('tau'))
             and (only is None or f[:-4] in only)]
    with concurrent.futures.ProcessPoolExecutor(6) as ex:
        done = list(ex.map(encoded, [J('voices', n + '.wav') for n in names], chunksize=20))
    rows = [(n, component(n, store.get(n)), k, len(d)) for n, (k, d) in zip(names, done)]
    blobs = [d for _, d in done]
    at = 8 + 36 * len(rows)
    with open(dst, 'wb') as o:
        o.write(b'CNV1' + struct.pack('<I', len(rows)))
        for n, c, k, size in rows:
            o.write(struct.pack('<16s8siIi', n.encode(), c.encode(), k, at, size))
            at += size
        o.write(b''.join(blobs))
    print('voice.pak', len(rows), 'clips', {c: sum(r[1] == c for r in rows) for c in ('unit', 'eva', 'taunt')}, os.path.getsize(dst) >> 20, 'MB')


def delta(src, dst):
    """Copy ranges for the video packets and frame table layout we know, literal bytes for the rest."""
    from ra2voice.bink import Bik
    a, b = Bik(src), Bik(dst)
    ops, lit = [], []

    def data(x):
        if ops and ops[-1][0] == 0xffffffff:
            ops[-1][1] += len(x)
        else:
            ops.append([0xffffffff, len(x)])
        lit.append(x)
    data(dst[:b.offsets[0]])
    for i in range(b.frames):
        so, do, de = int(a.offsets[i]), int(b.offsets[i]), int(b.offsets[i + 1])
        sn, dn = (struct.unpack_from('<I', x, o)[0] for x, o in ((src, so), (dst, do)))
        data(dst[do:do + 4 + dn])
        n = de - do - 4 - dn
        assert src[so + 4 + sn:so + 4 + sn + n] == dst[do + 4 + dn:de]
        if n:
            ops.append([so + 4 + sn, n])
    if len(dst) > b.offsets[-1]:
        data(dst[b.offsets[-1]:])
    return ops, b''.join(lit)


def movie_pak(dst, only=None):
    out = J('work/movies/out')
    items = []
    seen = set()
    for _, i, name in json.load(open(J('work/movies/index.json'), encoding='utf-8')):
        p = os.path.join(out, name + '.bik')
        if (i, name) in seen or not os.path.exists(p) or (only is not None and name not in only):
            continue
        seen.add((i, name))
        src, new = open(J('work/movies', name + '.bik'), 'rb').read(), open(p, 'rb').read()
        ops, lit = delta(src, new)
        # which game's movie it is (both use the same names), then what tells two versions apart in an update
        copied = name.split('_')[0].encode().ljust(4, b'\0') + hashlib.sha1(src).digest()[:16]
        items.append((int(i, 16), len(src), len(new), copied, ops, lit))
    if not items:
        return print('no movies')
    with open(dst, 'wb') as o:
        at = 8 + 52 * len(items)
        o.write(b'CNM1' + struct.pack('<I', len(items)))
        for i, a, b, h, ops, lit in items:
            o.write(struct.pack('<Iii20siqq', i, a, b, h, len(ops), at, at + 8 * len(ops)))
            at += 8 * len(ops) + len(lit)
        for *_, ops, lit in items:
            o.write(np.array(ops, dtype='<u4').tobytes() + lit)
    print('movie.pak', len(items), 'movies', os.path.getsize(dst) >> 20, 'MB')


def main():
    ver = sys.argv[1]
    out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else J('release', f'红警2中文配音_v{ver}')
    files = os.path.join(out, 'files')
    os.makedirs(os.path.join(files, 'text'), exist_ok=True)
    voice_pak(os.path.join(files, 'voice.pak'))
    movie_pak(os.path.join(files, 'movie.pak'))
    for n in TEXT:
        if os.path.exists(J('work/text_out', n)):
            shutil.copy2(J('work/text_out', n), os.path.join(files, 'text', n))
    build = datetime.datetime.now().strftime('%Y%m%d-%H%M')
    json.dump({'version': ver, 'build': build, 'base': build, 'update_url': UPDATE_URL, 'update_mirrors': UPDATE_MIRRORS},
              open(os.path.join(files, 'package.json'), 'w', encoding='utf-8'), indent=1)
    if len(sys.argv) <= 2:                                     # a release, not a test folder: later patches need its index
        os.makedirs(J('releases'), exist_ok=True)
        json.dump(dict(version=ver, build=build, **index()), open(J('releases', build + '.json'), 'w', encoding='utf-8'), indent=0)
        json.dump({'patches': [], 'mirrors': UPDATE_MIRRORS}, open(J('release', 'manifest.json'), 'w', encoding='utf-8'), indent=1)
    readme = open(J('installer', 'README.txt'), encoding='utf-8').read().replace('{VERSION}', ver)
    open(os.path.join(out, '说明.txt'), 'w', encoding='utf-8-sig', newline='\r\n').write(readme)
    import build_installer
    sys.argv = [sys.argv[0]]
    build_installer.main()
    shutil.copy2(os.path.join(build_installer.OUT, build_installer.EXE), os.path.join(out, '安装红警2中文配音.exe'))
    print('->', out)


if __name__ == '__main__':
    main()
