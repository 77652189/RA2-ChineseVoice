"""Chinese candidates with IndexTTS2 -> candidates/<name>_<k>.wav (needs the IndexTTS venv of RA3-ChineseVoice).

  <index-tts>/.venv/Scripts/python -X utf8 tools/dub.py [--takes 6] [--emo-alpha 0.6] [--only NAME ...]

Timbre: one fixed reference per voice group (refs/<group>.wav): every spoken line of the group, trimmed and joined without
gaps, about 10 s. Single RA2 clips are 1 s long and gave each line another voice (12-28 test: likeness 0.51 -> 0.66 of an
own-clip ceiling of 0.70). Better still, when the actor has mission dialogue or EVA briefings (file names carry the speaker: ..ta.. Tanya, ..yu.. Yuri, ..bo.. Boris),
lines/refs.json names those full sentences and they are used instead. Emotion: the original clip of the line.
"""
import argparse
import csv
import json
import os
import re
import sys

from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
RA3 = os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice')
TTS = os.path.join(RA3, 'third_party', 'index-tts')
PRONOUNCE = os.path.join(RA3, 'work', 'terms', 'pronounce.json')


def tts_text(t):
    for r in json.load(open(PRONOUNCE, encoding='utf-8')):
        if 'assets' not in r:
            t = re.sub(r['pattern'], r['to'], t)
    return t


def orig(name):
    for g in ('yr', 'ra2'):
        p = os.path.join(ROOT, 'original', g, name + '.wav')
        if os.path.exists(p):
            return p


OWN_REF = ()
NOT_SPOKEN = ('fe', 'di', 'cr', 'at1', 'at2')          # after the 4-letter prefix: fear, death, crash, weapon sounds


def group_ref(group, names, seconds=11):
    import numpy as np
    from ra2voice import audio_io
    dst = os.path.join(ROOT, 'refs', group + '.wav')
    if os.path.exists(dst):
        return dst
    chosen = json.load(open(os.path.join(ROOT, 'lines', 'refs.json'), encoding='utf-8')).get(group)
    if chosen:                                             # long natural sentences by the same actor beat joined one-second calls
        x = np.concatenate([y / np.sqrt((y ** 2).mean()) for y in (audio_io.load_mono(orig(n), 22050) for n in chosen)])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        audio_io.save_wav(dst, audio_io.to_int16(x / np.abs(x).max() * 0.9), 22050)
        return dst
    clips = []
    for n in names:
        if not n[4:].startswith(NOT_SPOKEN):
            x = audio_io.load_mono(orig(n), 22050)
            e = np.sqrt(np.convolve(x ** 2, np.ones(220) / 220, 'same'))
            on = np.where(e > e.max() * 10 ** (-38 / 20))[0]
            clips.append(x[on[0]:on[-1] + 1])
    clips.sort(key=len, reverse=True)
    out, level = clips[0], np.sqrt((clips[0] ** 2).mean())
    ramp = np.linspace(0, 1, 220)
    for y in clips[1:]:
        if len(out) > seconds * 22050:
            break
        y = y * level / np.sqrt((y ** 2).mean())
        out = np.r_[out[:-220], out[-220:] * ramp[::-1] + y[:220] * ramp, y[220:]]
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    audio_io.save_wav(dst, audio_io.to_int16(out / np.abs(out).max() * 0.9), 22050)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--takes', type=int, default=6)
    ap.add_argument('--emo-alpha', type=float, default=0.6)
    ap.add_argument('--flat', action='store_true', help='emotion from the group reference too (steady delivery): files <name>_f<k>.wav')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')) if r['zh']]
    ref = {}
    for r in rows:
        sr, x = wavfile.read(orig(r['name']))
        r['len'] = len(x) / sr
        if r['len'] > ref.get(r['group'], (0,))[0]:
            ref[r['group']] = r['len'], orig(r['name'])
    for g in {r['group'] for r in rows} - set(OWN_REF):
        ref[g] = None, group_ref(g, [r['name'] for r in rows if r['group'] == g])
    out = os.path.join(ROOT, 'candidates')
    os.makedirs(out, exist_ok=True)
    os.chdir(TTS)
    sys.path.insert(0, TTS)
    import torch
    from ra2voice import throttle
    throttle.setup(torch, owner='RA2-ChineseVoice')
    from indextts.infer_v2 import IndexTTS2
    tts = IndexTTS2(cfg_path='checkpoints/config.yaml', model_dir='checkpoints', use_fp16=True, use_cuda_kernel=False, use_qwen_emo=False)
    made = failed = 0
    for r in rows:
        if a.only and not r['name'].startswith(tuple(a.only)):
            continue
        for k in range(a.takes):
            dst = os.path.join(out, f"{r['name']}_{'f' if a.flat else ''}{k}.wav")
            if os.path.exists(dst):
                continue
            try:
                with throttle.work():
                    tts.infer(spk_audio_prompt=orig(r['name']) if r['group'] in OWN_REF and r['len'] >= 1 else ref[r['group']][1], text=tts_text(r['zh']),
                              output_path=dst, emo_audio_prompt=ref[r['group']][1] if a.flat else orig(r['name']), emo_alpha=1.0 if a.flat else a.emo_alpha)
                made += 1
            except Exception as e:
                failed += 1
                print('FAILED', r['name'], k, repr(e), flush=True)
    print(f'FINISHED made={made} failed={failed}', flush=True)


if __name__ == '__main__':
    main()
