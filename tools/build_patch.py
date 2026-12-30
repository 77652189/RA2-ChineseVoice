"""Online update: patches/<build>/ = manifest.json + the files that changed since a full package.  Same scheme as RA3-ChineseVoice.

  python -X utf8 tools/build_patch.py 1.0.1 --base BUILD [BUILD ...] --notes "what changed" [--out DIR]
BUILD = releases/<build>.json of every full package players may have (newest first).  A patch is cumulative against its base: the
installer lays only the newest one over the package.  Publish: every file of the folder = one GitHub release, set as latest.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys

import build_package as bp
from build_package import J


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('version')
    ap.add_argument('--base', nargs='+', required=True)
    ap.add_argument('--notes', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    now = bp.index()
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M')
    out = a.out or J('patches', stamp)
    os.makedirs(out)
    entries = []
    for i, base in enumerate(a.base):
        if stamp <= base:
            sys.exit(f'the clock says {stamp}, not after base {base}')
        old = json.load(open(J('releases', base + '.json'), encoding='utf-8'))
        gone = [n for k in ('voice', 'movie', 'text') for n in old[k] if n not in now[k]]
        if gone:
            sys.exit(f'{len(gone)} files of base {base} no longer exist, a patch cannot delete them: {gone[:5]}')
        diff = {k: {n for n, h in now[k].items() if old[k].get(n) != h} for k in now}
        files = []

        def add(kind, path):
            files.append({'kind': kind, 'path': os.path.basename(path), 'size': os.path.getsize(path),
                          'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest()})
        name = lambda x: os.path.join(out, f'ra2cnv_{base}_{x}')   # noqa: E731  flat names: release assets have no folders
        if diff['voice']:
            bp.voice_pak(name('voice.pak'), diff['voice'])
            add('voice', name('voice.pak'))
        if diff['movie']:
            bp.movie_pak(name('movie.pak'), diff['movie'])
            add('movie', name('movie.pak'))
        for n in sorted(diff['text']):
            shutil.copyfile(J('work/text_out', n), name(n))
            add(n, name(n))
        entries.append({'build': stamp if i == 0 else f'{stamp}.{base}', 'version': a.version, 'base': base, 'notes': a.notes, 'files': files})
        print(f'base {base}:', {k: len(v) for k, v in diff.items()}, round(sum(f['size'] for f in files) / 1e6, 1), 'MB')
    json.dump({'patches': entries, 'mirrors': bp.UPDATE_MIRRORS}, open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('->', out)


if __name__ == '__main__':
    main()
