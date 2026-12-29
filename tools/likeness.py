"""How much each candidate sounds like the actor (needs the IndexTTS venv) -> lines/likeness.json {candidate file: [similarity, pitch offset]}.

Similarity: CAMPPlus fingerprint against the mean of the group's spoken originals. Pitch: semitones from the line's own original.
"""
import csv
import glob
import json
import os
import sys

import numpy as np

from dub import NOT_SPOKEN, ROOT, RA3, TTS, orig

sys.path[:0] = [os.path.join(RA3, 'tools'), TTS]


def main():
    out = os.path.join(ROOT, 'lines', 'likeness.json')
    done = json.load(open(out)) if os.path.exists(out) else {}
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')) if r['zh']]
    os.chdir(TTS)
    import speakers
    fp = speakers.Fingerprint()

    def emb(y):
        v = np.asarray(fp(y)).ravel()
        return v / np.linalg.norm(v)
    for g in sorted({r['group'] for r in rows}):
        mine = [r['name'] for r in rows if r['group'] == g]
        c = np.mean([emb(speakers.load_16k(orig(n))) for n in mine if not n[4:].startswith(NOT_SPOKEN)], 0)
        c /= np.linalg.norm(c)
        mid = [f for f in (speakers.median_f0(speakers.load_16k(orig(n))) for n in mine) if f]
        for n in mine:
            f0 = speakers.median_f0(speakers.load_16k(orig(n))) or np.median(mid)
            for p in glob.glob(os.path.join(ROOT, 'candidates', n + '_*.wav')):
                key = f'{os.path.basename(p)}|{int(os.path.getmtime(p))}'
                if key not in done:
                    y = speakers.load_16k(p)
                    f = speakers.median_f0(y)
                    done[key] = [round(float(emb(y) @ c), 3), round(12 * float(np.log2(f / f0)), 1) if f else 0]
    json.dump(done, open(out, 'w'), indent=0)
    print('FINISHED', len(done))


if __name__ == '__main__':
    main()
