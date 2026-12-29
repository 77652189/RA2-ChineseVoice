"""Pick the best candidate per line, EQ it to its voice group, match loudness -> voices/<name>.wav (22.05 kHz, mono).

  python -X utf8 tools/pick.py [--only PREFIX ...]      report: lines/qc.csv

As in RA3-ChineseVoice: misread syllables, extra pauses and length decide; nothing scores likeness or pitch, no effects.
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
from ra2voice import audio_io, eq, pauses, throttle                  # noqa: E402
from dub import NOT_SPOKEN, orig                                         # noqa: E402
import importlib.util                                        # noqa: E402
_s = importlib.util.spec_from_file_location('ra3pick', os.path.join(RA3, 'tools', 'pick.py'))
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)
SR = 22050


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
    for r in rows:
        if only and not r['name'].startswith(tuple(only)):
            continue
        o = audio_io.load_mono(orig(r['name']), SR)
        scored = []
        for p in sorted(glob.glob(os.path.join(ROOT, 'candidates', r['name'] + '_*.wav'))):
            x = base.trim(audio_io.load_mono(p, SR), SR)
            key = f'{os.path.basename(p)}|{os.path.getsize(p)}|{int(os.path.getmtime(p))}'
            if key not in cache:
                y = audio_io.load_mono(p, 16000)
                with throttle.work():
                    cache[key] = asr({'raw': y, 'sampling_rate': 16000}, **({'chunk_length_s': 30} if len(y) > 28 * 16000 else {}), generate_kwargs={'language': 'zh', 'task': 'transcribe', 'max_new_tokens': 200})['text']
            e = base.cer(r['zh'], cache[key])
            gaps = pauses.extra(base.trim(audio_io.load_mono(p, 16000), 16000), 16000, r['zh'])[0]
            score = e + base.PAUSE_PENALTY * gaps + max(0.0, len(x) / len(o) - 1.3)
            scored.append((score, os.path.basename(p), e, x, cache[key], gaps))
        if not scored:
            continue
        s = min([t for t in scored if t[1] == locked.get(r['name'])] or scored, key=lambda t: t[:2])
        best[r['name']] = r, o, s[3]
        flag = '+'.join(k for k, bad in (('READ', s[2] > 0.2), ('PAUSE', s[5] > 0),
                                         ('LONG', len(s[3]) > 1.6 * len(o) and len(s[3]) - len(o) > SR / 2)) if bad)
        qc.append([r['name'], r['zh'], s[4], round(s[2], 2), s[5], round(len(o) / SR, 2), round(len(s[3]) / SR, 2), s[1], flag])
    json.dump(cache, open(cache_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    os.makedirs(os.path.join(ROOT, 'voices'), exist_ok=True)
    for g in {v[0]['group'] for v in best.values()}:
        mine = {n: v for n, v in best.items() if v[0]['group'] == g}
        design = [v for n, v in mine.items() if not n[4:].startswith(NOT_SPOKEN)] or list(mine.values())     # shouts would bend the curve
        taps = eq.design([np.concatenate([v[1] for v in design])], [np.concatenate([v[2] for v in design])], SR)
        for n, (r, o, x) in mine.items():
            frozen = os.path.join(ROOT, 'approved', n + '.wav')          # finished files the user has approved
            if os.path.exists(frozen):
                shutil.copyfile(frozen, os.path.join(ROOT, 'voices', n + '.wav'))
                continue
            y = audio_io.match_level(eq.apply(x, taps), audio_io.to_int16(o))
            f = min(len(y), 110)
            y[:f] *= np.linspace(0, 1, f)
            y[-f:] *= np.linspace(1, 0, f)
            audio_io.save_wav(os.path.join(ROOT, 'voices', n + '.wav'), audio_io.to_int16(y), SR)
    qc_p = os.path.join(ROOT, 'lines', 'qc.csv')
    done = {q[0] for q in qc}
    kept = [q for q in csv.reader(open(qc_p, encoding='utf-8-sig')) if len(q) == 9 and q[0] not in done | {'name'}] if os.path.exists(qc_p) else []
    with open(qc_p, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh)
        w.writerow('name zh heard cer pauses orig_s new_s take flag'.split())
        w.writerows(kept + qc)
    print(len(qc), 'lines;', [q for q in qc if q[-1]])


if __name__ == '__main__':
    main()
