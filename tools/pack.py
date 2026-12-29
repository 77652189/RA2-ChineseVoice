"""Build the voice mix of each game from the player's own archives plus our clips.

  python -X utf8 tools/pack.py GAME_DIR [--tone NAME ...]    -> GAME_DIR/expand09.mix (RA2), expandmd09.mix (YR)
"""
import argparse
import csv
import os
import shutil
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import audio_io, bank, mix                      # noqa: E402

GAMES = {'ra2': ('language.mix', 'audio.mix', 'expand09.mix'), 'yr': ('langmd.mix', 'audiomd.mix', 'expandmd09.mix')}


def build(game_dir, game, clips):
    lang, inner, _ = GAMES[game]
    with open(os.path.join(game_dir, lang), 'rb') as f:
        m = mix.Mix(f).sub(inner)
        b = bank.Bank(m.read('audio.idx'), m.read('audio.bag'))
        files, n = {}, 0
        for name, pcm in clips.items():
            if name in b.at:
                b.replace(name, pcm)
                n += 1
            elif name + '.wav' in m:
                files[name + '.wav'] = bank.wav_ima_bytes(pcm)
                n += 1
    files['audio.idx'], files['audio.bag'] = b.write()
    return mix.build(files), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('game_dir')
    ap.add_argument('--tone', nargs='*', default=[], help='bench probe: these clips become a 1317 Hz tone')
    a = ap.parse_args()
    clips = {}
    v = os.path.join(ROOT, 'voices')
    for f in sorted(os.listdir(v)) if os.path.isdir(v) else []:
        clips[f[:-4]] = audio_io.to_int16(audio_io.load_mono(os.path.join(v, f), 22050))
    t = np.arange(22050) / 22050
    clips.update({n: (9000 * np.sin(2 * np.pi * 1317 * t)).astype(np.int16) for n in a.tone})
    folder, keep = os.path.join(a.game_dir, 'Taunts'), os.path.join(a.game_dir, 'Taunts_original')
    mine = [n for n in clips if n.startswith('tau')]
    if mine:                                                   # loose files: the originals are kept beside them
        os.makedirs(keep, exist_ok=True)
        real = {f.lower(): f for f in os.listdir(folder)}
        for n in mine:
            f = real[n + '.wav']
            if not os.path.exists(os.path.join(keep, f)):
                shutil.copy2(os.path.join(folder, f), os.path.join(keep, f))
            open(os.path.join(folder, f), 'wb').write(bank.wav_ima_bytes(clips[n]))
        print('taunts', len(mine))
    for g, (_, _, out) in GAMES.items():
        data, n = build(a.game_dir, g, clips)
        open(os.path.join(a.game_dir, out), 'wb').write(data)
        print(g, n, 'clips', round(len(data) / 1e6, 1), 'MB ->', out)


if __name__ == '__main__':
    main()
