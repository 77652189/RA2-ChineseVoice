"""Pick the best candidate per line, EQ it to its voice group, match loudness -> voices/<name>.wav (22.05 kHz, mono).

  python -X utf8 tools/pick.py [--only NAME ...]      report: lines/qc.csv
"""
import argparse
import csv
import glob
import json
import os
import shutil
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RA3 = os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
sys.path.append(RA3)
sys.path.append(os.path.join(RA3, 'tools'))
from ra2voice import audio_io, eq, radio, throttle                  # noqa: E402
from dub import orig                                         # noqa: E402
import importlib.util                                        # noqa: E402
_s = importlib.util.spec_from_file_location('ra3pick', os.path.join(RA3, 'tools', 'pick.py'))
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)
SR = 22050
CLEAN = ('ceva', 'csof', 'cyur')                             # studio-clean speakers


def bright(x):
    """1.5-4.5 kHz against 100-600 Hz in dB: a shouted or pressed voice is bright."""
    p, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / SR)
    return 10 * np.log10(p[(f > 1500) & (f < 4500)].sum() / p[(f > 100) & (f < 600)].sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    only = ap.parse_args().only
    import torch
    from transformers import pipeline
    throttle.setup(torch, owner='RA2-ChineseVoice')
    asr = pipeline('automatic-speech-recognition', model=base.MODEL, dtype=torch.float16, device='cuda:0')
    cache_p = os.path.join(ROOT, 'lines', 'asr_zh.json')
    cache = json.load(open(cache_p, encoding='utf-8')) if os.path.exists(cache_p) else {}
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')) if r['zh']]
    lock_p = os.path.join(ROOT, 'lines', 'locked.json')         # takes the user has approved: {name: candidate file}
    locked = json.load(open(lock_p)) if os.path.exists(lock_p) else {}
    best, qc = {}, []
    like_p = os.path.join(ROOT, 'lines', 'likeness.json')
    like = json.load(open(like_p)) if os.path.exists(like_p) else {}
    for r in rows:
        o = audio_io.load_mono(orig(r['name']), SR)
        scored = []
        for p in sorted(glob.glob(os.path.join(ROOT, 'candidates', r['name'] + '_*.wav'))):
            x = base.trim(audio_io.load_mono(p, SR), SR)
            key = f'{os.path.basename(p)}|{os.path.getsize(p)}|{int(os.path.getmtime(p))}'
            if key not in cache:
                y = audio_io.load_mono(p, 16000)
                with throttle.work():
                    cache[key] = asr({'raw': y, 'sampling_rate': 16000}, generate_kwargs={'language': 'zh', 'task': 'transcribe', 'max_new_tokens': 200})['text']
            e = base.cer(r['zh'], cache[key])
            late = max(0, len(x) / SR - max(1.4 * len(o) / SR, len(o) / SR + 0.4))
            sim, st = like.get(f'{os.path.basename(p)}|{int(os.path.getmtime(p))}', (0, 0))
            # sound like the actor, at about the actor's pitch, not more shouted than the original line
            off = max(0, abs(st) - 2) * 0.06 + max(0, bright(x) - bright(o) - 2) * 0.03 - 1.0 * sim
            scored.append((e * 2 + 0.5 * late + off, os.path.basename(p), e, x, cache[key]))
        if not scored:
            continue
        s = min([t for t in scored if t[1] == locked.get(r['name'])] or scored, key=lambda t: t[:2])
        best[r['name']] = r, o, s[3]
        qc.append([r['name'], r['zh'], s[4], round(s[2], 2), round(len(o) / SR, 2), round(len(s[3]) / SR, 2), s[1], like.get(f"{s[1]}|{int(os.path.getmtime(os.path.join(ROOT, 'candidates', s[1])))}", ['', ''])[0],
                   'READ' if s[2] > 0.25 else 'LONG' if len(s[3]) > 1.6 * len(o) and len(s[3]) - len(o) > SR / 2 else ''])
    json.dump(cache, open(cache_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    os.makedirs(os.path.join(ROOT, 'voices'), exist_ok=True)
    for g in {v[0]['group'] for v in best.values()}:
        mine = {n: v for n, v in best.items() if v[0]['group'] == g}
        taps = eq.design([np.concatenate([v[1] for v in mine.values()])], [np.concatenate([v[2] for v in mine.values()])], SR)
        # the originals' grit (radio, hot recording): just enough noise to reach their median flatness, 0 if already there
        dirty = np.median([radio.flatness(base.trim(v[1], SR), SR) for v in mine.values()])
        amount = 0.0 if g in CLEAN else radio.fit_grit([v[2] for v in mine.values()], dirty, SR, lambda z: eq.apply(z, taps))
        limit = radio.ceilings([base.trim(v[1], SR) for v in mine.values()], SR)
        print(g, 'grit', round(amount, 2), 'ceilings', np.round(limit, 2), flush=True)
        for n, (r, o, x) in mine.items():
            if only and n not in only:
                continue
            frozen = os.path.join(ROOT, 'approved', n + '.wav')          # finished files the user has approved
            if os.path.exists(frozen):
                shutil.copyfile(frozen, os.path.join(ROOT, 'voices', n + '.wav'))
                continue
            y = audio_io.match_level(radio.soften(eq.apply(radio.grit(x, SR, amount), taps), SR, limit), audio_io.to_int16(o))
            f = min(len(y), 110)
            y[:f] *= np.linspace(0, 1, f)
            y[-f:] *= np.linspace(1, 0, f)
            audio_io.save_wav(os.path.join(ROOT, 'voices', n + '.wav'), audio_io.to_int16(y), SR)
    with open(os.path.join(ROOT, 'lines', 'qc.csv'), 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh)
        w.writerow('name zh heard cer orig_s new_s take like flag'.split())
        w.writerows(qc)
    print(len(qc), 'lines;', [q for q in qc if q[-1]])


if __name__ == '__main__':
    main()
