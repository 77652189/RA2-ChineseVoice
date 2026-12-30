"""Movies, step 4: choose a candidate per line -> work/movies/pick.json, report work/movies/qc.csv (system python, GPU for Whisper).

Misread syllables + extra pauses + running past the slot (until the next line starts) decide, as for the unit voices."""
import csv
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from pick import audio_io, base, pauses, throttle              # noqa: E402

M = os.path.join(ROOT, 'work', 'movies')


def main():
    import torch
    from transformers import pipeline
    rows = json.load(open(os.path.join(M, 'lines.json'), encoding='utf-8'))
    cp = os.path.join(M, 'asr.json')
    cache = json.load(open(cp, encoding='utf-8')) if os.path.exists(cp) else {}
    cands = {r['key']: sorted(glob.glob(os.path.join(M, 'cand', r['key'] + '_[0-9].wav'))) for r in rows}
    ident = lambda p: f'{os.path.basename(p)}|{os.path.getsize(p)}|{int(os.path.getmtime(p))}'                 # noqa: E731
    todo = [p for c in cands.values() for p in c if ident(p) not in cache]
    if todo:
        throttle.setup(torch, owner='RA2-ChineseVoice')
        asr = pipeline('automatic-speech-recognition', model=base.MODEL, dtype=torch.float16, device='cuda:0')
        for i, p in enumerate(todo):
            y = audio_io.load_mono(p, 16000)
            with throttle.work():
                cache[ident(p)] = asr({'raw': y, 'sampling_rate': 16000}, generate_kwargs={'language': 'zh', 'task': 'transcribe', 'max_new_tokens': 200})['text']
            if i % 100 == 99:
                json.dump(cache, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        json.dump(cache, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    pick, qc = {}, []
    lp = os.path.join(ROOT, 'lines', 'movie_locked.json')      # {line: take} settled by pitch or by a listener
    locked = json.load(open(lp)) if os.path.exists(lp) else {}
    for r, nxt in zip(rows, rows[1:] + [None]):
        slot = (nxt['a'] if nxt and nxt['name'] == r['name'] else r['b'] + 1.5) - r['a'] - 0.08
        best = []
        for p in cands[r['key']]:
            x = base.trim(audio_io.load_mono(p, 16000), 16000)
            e = base.cer(r['zh'], cache[ident(p)])
            gaps = pauses.extra(x, 16000, r['zh'])[0]
            sec = len(x) / 16000
            best.append((e + base.PAUSE_PENALTY * gaps + 2 * max(0.0, sec / slot - 1.05) + 0.5 * max(0.0, sec / (r['b'] - r['a']) - 1.3), os.path.basename(p), e, gaps, sec))
        if not best:
            continue
        s = min([t for t in best if t[1] == locked.get(r['key'])] or best)
        pick[r['key']] = s[1]
        flag = '+'.join(k for k, bad in (('READ', s[2] > 0.2), ('PAUSE', s[3] > 0), ('OVER', s[4] > slot * 1.15)) if bad)
        qc.append([r['key'], r['movie'], r['zh'], cache[ident(os.path.join(M, 'cand', s[1]))], round(s[2], 2), s[3], round(r['b'] - r['a'], 2), round(slot, 2), round(s[4], 2), s[1], flag])
    json.dump(pick, open(os.path.join(M, 'pick.json'), 'w'), indent=0)
    with open(os.path.join(M, 'qc.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow('key movie zh heard cer pauses orig_s slot_s new_s take flag'.split())
        w.writerows(qc)
    bad = [q for q in qc if q[-1]]
    print(len(qc), 'lines, flagged', len(bad))
    for q in bad:
        print('  ', q[0], q[-1], q[2], '|', q[3], q[4:9])


if __name__ == '__main__':
    main()
