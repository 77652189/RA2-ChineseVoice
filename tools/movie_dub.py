"""Movies, step 3: Chinese candidates for every translated line -> work/movies/cand/<key>_<k>.wav (IndexTTS venv; resumable).

  python -X utf8 tools/movie_dub.py refs                     work/movies/ref/<key>.wav + lines.json   (system python)
  <index-tts>/.venv/Scripts/python -X utf8 tools/movie_dub.py [--takes 2] [--only KEY ...]
As in RA3: each line's own separated voice gives timbre and emotion, cut where the actor really speaks.
"""
import argparse
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
M = os.path.join(ROOT, 'work', 'movies')
SHORT, LONG = 1.5, 12.0


def refs():
    from ra2voice import audio_io, movielines
    os.makedirs(os.path.join(M, 'ref'), exist_ok=True)
    rows = []
    for n, g, t, ls, sr, v in movielines.everything():
        x = v.mean(1)
        best = {}
        for q in ls:
            if q['zh'] is None:
                continue
            d = q['b'] - q['a']
            seg = x[int(max(0, q['a'] - .03) * sr):int((min(q['b'], q['a'] + LONG) + .05) * sr)]
            seg = seg / (np.abs(seg).max() + 1e-9) * 0.8
            audio_io.save_wav(os.path.join(M, 'ref', q['key'] + '.wav'), audio_io.to_int16(seg), sr)
            if best.get(q['color'], (0,))[0] < d <= 8:
                best[q['color']] = d, q['key']
            rows.append(dict(q, game=g, movie=t, name=n))
        for r in rows:
            if r['name'] == n:
                r['timbre'] = r['key'] if r['b'] - r['a'] >= SHORT else best.get(r['color'], (0, r['key']))[1]
    # the official subtitles sometimes give two people one colour: who really speaks a short line, settled by voice print (12-29)
    fix = json.load(open(os.path.join(ROOT, 'lines', 'movie_timbre.json')))
    for r in rows:
        r['timbre'] = fix.get(r['key'], r['timbre'])
    json.dump(rows, open(os.path.join(M, 'lines.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(rows), 'lines', round(sum(r['b'] - r['a'] for r in rows)), 's in', len({r['name'] for r in rows}), 'movies')
    slow = [(r['key'], round(len(r['zh']) / (r['b'] - r['a']), 1), r['zh']) for r in rows if len(r['zh']) / (r['b'] - r['a']) > 6.5]
    print('over 6.5 characters a second:', slow)


def main():
    if sys.argv[1:2] == ['refs']:
        return refs()
    ap = argparse.ArgumentParser()
    ap.add_argument('--takes', type=int, default=2)
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    rows = json.load(open(os.path.join(M, 'lines.json'), encoding='utf-8'))
    from dub import TTS, tts_text
    os.makedirs(os.path.join(M, 'cand'), exist_ok=True)
    os.chdir(TTS)
    sys.path.insert(0, TTS)
    import torch
    from ra2voice import throttle
    throttle.setup(torch, owner='RA2-ChineseVoice')
    from indextts.infer_v2 import IndexTTS2
    tts = IndexTTS2(cfg_path='checkpoints/config.yaml', model_dir='checkpoints', use_fp16=True, use_cuda_kernel=False, use_qwen_emo=False)
    made = failed = 0
    for r in rows:
        if a.only and not r['key'].startswith(tuple(a.only)):
            continue
        for k in range(a.takes):
            dst = os.path.join(M, 'cand', f"{r['key']}_{k}.wav")
            if os.path.exists(dst):
                continue
            try:
                with throttle.work():
                    tts.infer(spk_audio_prompt=os.path.join(M, 'ref', r['timbre'] + '.wav'), text=tts_text(r['zh']), output_path=dst,
                              emo_audio_prompt=os.path.join(M, 'ref', r['key'] + '.wav'), emo_alpha=0.6)
                made += 1
            except Exception as e:
                failed += 1
                print('FAILED', r['key'], k, repr(e), flush=True)
    print(f'FINISHED made={made} failed={failed}', flush=True)


if __name__ == '__main__':
    main()
