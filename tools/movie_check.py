"""Listen to finished movies as the player gets them: decode the Bink file with ffmpeg, transcribe, look for English and garble.

  python -X utf8 tools/movie_check.py [NAME ...]    -> work/movies/check.json (resumable; keyed by file time)"""
import json, os, re, subprocess, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
import imageio_ffmpeg, torch                                   # noqa: E402
from transformers import pipeline                              # noqa: E402
from pick import base, throttle                                # noqa: E402
from movie_prep import stretches                               # noqa: E402
M = os.path.join(ROOT, 'work', 'movies')
throttle.setup(torch, owner='RA2-ChineseVoice')
asr = pipeline('automatic-speech-recognition', model=base.MODEL, dtype=torch.float16, device='cuda:0')
rows = {}
for r in json.load(open(os.path.join(M, 'lines.json'), encoding='utf-8')):
    rows.setdefault(r['name'], []).append(r)
P = os.path.join(M, 'check.json')
done = json.load(open(P, encoding='utf-8')) if os.path.exists(P) else {}
only = os.path.join(ROOT, 'work', 'check_only.txt')             # movies touched since the last full check
for n in sys.argv[1:] or (open(only).read().split() if os.path.exists(only) else None) or sorted(f[:-4] for f in os.listdir(os.path.join(M, 'out')) if f.endswith('.bik')):
    p = os.path.join(M, 'out', n + '.bik')
    t = int(os.path.getmtime(p))
    if done.get(n, [0])[0] == t:
        continue
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-i', p, '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    y = np.frombuffer(raw, '<i2').astype(np.float32) / 32768
    text = ''
    for a, b in stretches(y):
        with throttle.work():
            text += asr({'raw': y[int(a * 16000):int(b * 16000)], 'sampling_rate': 16000}, generate_kwargs={'task': 'transcribe', 'max_new_tokens': 200})['text'] + ' '
    want = ''.join(r['zh'] for r in rows[n])
    done[n] = [t, round(base.cer(want, text), 2), re.findall(r'[A-Za-z]{4,}', text), text]
    print(n, rows[n][0]['movie'], done[n][1:3], text[:300], flush=True)
    json.dump(done, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('FINISHED', [(n, v[1]) for n, v in done.items() if v[1] > .15 or v[2]])
