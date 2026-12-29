"""Movies, step 1: extract the unique Bink files and list which archive entries they fill (CPU), then separate the
voices with Demucs and transcribe them with word times (GPU, throttled, resumable).

  python -X utf8 tools/movie_prep.py            work/movies/<name>.{bik,wav} -> <name>_voc.npy, <name>.json
work/movies/index.json: [archive, entry id, name]
"""
import glob
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RA3 = os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice')
sys.path[:0] = [ROOT]
sys.path.append(RA3)
DIR = os.path.join(ROOT, 'work', 'movies')


def main():
    import torch
    from scipy.io import wavfile
    from transformers import pipeline
    from ra2voice import audio_io, throttle
    from ra3voice import separate
    names = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(DIR, '*_*.wav')))
    throttle.setup(torch, owner='RA2-ChineseVoice')
    for n in names:
        dst = os.path.join(DIR, n + '_voc.npy')
        if not os.path.exists(dst):
            sr, x = wavfile.read(os.path.join(DIR, n + '.wav'))
            np.save(dst, separate.vocals(x, sr))
    separate._model.cache_clear()
    torch.cuda.empty_cache()
    print('separated', len(names), flush=True)
    asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3', dtype=torch.float16, device='cuda:0')
    for n in names:
        dst = os.path.join(DIR, n + '.json')
        if os.path.exists(dst):
            continue
        sr, _ = wavfile.read(os.path.join(DIR, n + '.wav'), mmap=True)
        v = np.load(os.path.join(DIR, n + '_voc.npy')).astype(np.float32) / 32768
        v = v.mean(1) if v.ndim > 1 else v
        y = audio_io.resample(v, sr, 16000) if hasattr(audio_io, 'resample') else __import__('scipy.signal', fromlist=['x']).resample_poly(v, 16000, sr)
        with throttle.work():
            r = asr({'raw': y.astype(np.float32), 'sampling_rate': 16000}, return_timestamps='word', chunk_length_s=30,
                    generate_kwargs={'language': 'en', 'task': 'transcribe'})
        json.dump([[c['text'], *c['timestamp']] for c in r['chunks']], open(dst, 'w', encoding='utf-8'), ensure_ascii=False)
    print('FINISHED', len(names), flush=True)


if __name__ == '__main__':
    main()
