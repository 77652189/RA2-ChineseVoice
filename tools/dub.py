"""Chinese candidates with IndexTTS2 -> candidates/<name>_<k>.wav (needs the IndexTTS venv of RA3-ChineseVoice).

  <index-tts>/.venv/Scripts/python -X utf8 tools/dub.py [--takes 3] [--emo-alpha 0.6] [--only PREFIX ...]

The method of RA3-ChineseVoice (tools/dub.py there): timbre and emotion both come from the original clip of the same line;
clips under MIN_REF seconds take their timbre from the group's longest spoken line.  Never join clips into one reference
(the model copies the seams) and do not swap in calm long sentences (12-29: the user heard it as reading aloud).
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
PRONOUNCE = (os.path.join(ROOT, 'lines', 'pronounce.json'), os.path.join(RA3, 'work', 'terms', 'pronounce.json'))    # ours first


def tts_text(t):
    for p in PRONOUNCE:
        for r in json.load(open(p, encoding='utf-8')):
            if 'assets' not in r:
                t = re.sub(r['pattern'], r['to'], t)
    return t


def orig(name):
    for g in ('yr', 'ra2'):
        p = os.path.join(ROOT, 'original', g, name + '.wav')
        if os.path.exists(p):
            return p


MIN_REF = 1.0
NOT_SPOKEN = ('fe', 'di', 'cr', 'at1', 'at2')          # after the 4-letter prefix: fear, death, crash, weapon sounds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--takes', type=int, default=3)
    ap.add_argument('--emo-alpha', type=float, default=0.6)
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')) if r['zh']]
    ref = {}
    for r in rows:
        sr, x = wavfile.read(orig(r['name']))
        r['len'] = len(x) / sr
        # the longest spoken line stands in for short ones, but not a 10 s briefing: its calm delivery would leak into a bark
        if ref.get(r['group'], (0,))[0] < r['len'] <= 4.5 and not r['name'][4:].startswith(NOT_SPOKEN):
            ref[r['group']] = r['len'], orig(r['name'])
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
            dst = os.path.join(out, f"{r['name']}_{k}.wav")
            if os.path.exists(dst):
                continue
            try:
                with throttle.work():
                    own = orig(r['name'])
                    tts.infer(spk_audio_prompt=own if r['len'] >= MIN_REF else ref.get(r['group'], (0, own))[1], text=tts_text(r['zh']),
                              output_path=dst, emo_audio_prompt=own, emo_alpha=a.emo_alpha)
                made += 1
            except Exception as e:
                failed += 1
                print('FAILED', r['name'], k, repr(e), flush=True)
    print(f'FINISHED made={made} failed={failed}', flush=True)


if __name__ == '__main__':
    main()
