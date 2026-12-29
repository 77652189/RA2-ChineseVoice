"""Decode the original clips to original/<game>/<name>.wav.   python tools/extract.py [name prefix ...]"""
import csv
import multiprocessing as mp
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import audio_io, bank                           # noqa: E402
from ra2voice.mix import Mix                                  # noqa: E402

GAME = os.path.join(ROOT, 'work', 'bench', 'RA2')
SRC = {'ra2': ('language.mix', 'audio.mix'), 'yr': ('langmd.mix', 'audiomd.mix')}
_open = {}


def work(job):
    game, store, name = job
    if game not in _open:
        m = Mix(open(os.path.join(GAME, SRC[game][0]), 'rb')).sub(SRC[game][1])
        _open[game] = m, bank.Bank(m.read('audio.idx'), m.read('audio.bag'))
    m, b = _open[game]
    dst = os.path.join(ROOT, 'original', game, name + '.wav')
    if not os.path.exists(dst):
        if store == 'file':
            pcm, sr = bank.wav_decode(open(os.path.join(GAME, 'Taunts', name + '.wav'), 'rb').read())
        else:
            pcm, sr = b.decode(name) if store == 'bag' else bank.wav_decode(m.read(name + '.wav'))
        audio_io.save_wav(dst, pcm, sr)


def main(prefixes):
    rows = csv.DictReader(open(os.path.join(ROOT, 'lines', 'catalog.csv'), encoding='utf-8-sig'))
    jobs = [(r['game'], r['store'], r['name']) for r in rows if not prefixes or r['name'].startswith(tuple(prefixes))]
    for g in SRC:
        os.makedirs(os.path.join(ROOT, 'original', g), exist_ok=True)
    with mp.Pool(6) as p:
        p.map(work, jobs, chunksize=20)
    print(len(jobs), 'clips')


if __name__ == '__main__':
    main(sys.argv[1:])
