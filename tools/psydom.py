"""spsydom: "Be one with Yuri" inside the Psychic Dominator blast. sep -> tts (IndexTTS venv) -> mix -> voices/spsydom.wav"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RA3 = os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
sys.path.append(RA3)
from ra2voice import audio_io, wsola                           # noqa: E402
D = os.path.join(ROOT, 'work', 'psydom'); os.makedirs(D, exist_ok=True)
SRC, SR, ZH = os.path.join(ROOT, 'original', 'yr', 'spsydom.wav'), 22050, '与尤里融为一体。'
step = sys.argv[1]
if step == 'sep':
    from ra3voice import separate
    x = audio_io.to_int16(audio_io.load_mono(SRC, 44100))
    v = np.asarray(separate.vocals(x, 44100)); v = v if v.ndim == 1 else v.mean(1)
    audio_io.save_wav(os.path.join(D, 'voc.wav'), v.astype(np.int16), 44100)
    e = np.sqrt(np.mean((v[:len(v) // 4410 * 4410].reshape(-1, 4410) / 32768.) ** 2, 1)); print('voice level per 0.1 s', (20 * np.log10(e + 1e-6)).round().astype(int).tolist())
elif step == 'tts':
    from dub import TTS
    os.chdir(TTS); sys.path.insert(0, TTS)
    import torch
    from ra2voice import throttle
    throttle.setup(torch, owner='RA2-ChineseVoice')
    from indextts.infer_v2 import IndexTTS2
    tts = IndexTTS2(cfg_path='checkpoints/config.yaml', model_dir='checkpoints', use_fp16=True, use_cuda_kernel=False, use_qwen_emo=False)
    ref = os.path.join(ROOT, 'original', 'yr', 'iyurmoa.wav')
    for k in range(4):
        with throttle.work():
            tts.infer(spk_audio_prompt=ref, text=ZH, output_path=os.path.join(D, f't{k}.wav'), emo_audio_prompt=os.path.join(D, 'voc.wav'), emo_alpha=0.6)
else:
    a, b, take = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    x, v = audio_io.load_mono(SRC, SR), audio_io.load_mono(os.path.join(D, 'voc.wav'), SR)
    n = min(len(x), len(v)); x, v = x[:n], v[:n]
    from movie_mix import active, trim
    d = trim(audio_io.load_mono(os.path.join(D, take), SR), SR)
    room = n - int(a * SR)
    if len(d) > room: d = wsola.stretch(d, min(1.2, len(d) / room), SR)[:room]
    i, j = int(a * SR), int(b * SR)
    w = np.zeros(n); w[max(0, i - 1500):j + 1500] = 1; w = np.convolve(w, np.hanning(1201) / np.hanning(1201).sum(), 'same')
    y = x - v * w
    y[i:i + len(d)] += d * active(v[i:j], SR) / active(d, SR)
    audio_io.save_wav(os.path.join(ROOT, 'voices', 'spsydom.wav'), audio_io.to_int16(y / max(1, np.abs(y).max() / .98)), SR); print('mixed', len(y) / SR)
