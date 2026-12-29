"""Make a clean dub sit in the original's recording: pitch of the actor, no gaps inside a call, the grit of a vehicle radio.

The user's ear decided (12-28): the grit helps, pitch and tempo changes hurt the timbre and are not used.
median_f0 needs librosa (the IndexTTS venv)."""
import os
import subprocess

import numpy as np
from scipy.signal import butter, sosfiltfilt


def median_f0(x, sr):
    import librosa
    f, _, p = librosa.pyin(np.asarray(x, np.float32), fmin=60, fmax=420, sr=sr)
    f = f[~np.isnan(f)]
    return float(np.median(f)) if len(f) > 4 else None


FFMPEG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'RA3Modding', 'RA3-ChineseVoice',
                      'third_party', 'ffmpeg')


def _ffmpeg():
    for d, _, fs in os.walk(FFMPEG):
        if 'ffmpeg.exe' in fs:
            return os.path.join(d, 'ffmpeg.exe')
    raise FileNotFoundError(FFMPEG)


def shift(x, sr, semitones, tempo=1.0, limit=4.0):
    """Pitch (formants kept) and tempo with rubberband. Plain phase-vocoder shifting also moved the formants and cost
    a third of the speaker likeness (0.60 -> 0.36, 12-28)."""
    st = float(np.clip(semitones, -limit, limit))
    if abs(st) < 0.3 and abs(tempo - 1) < 0.02:
        return x
    r = subprocess.run([_ffmpeg(), '-v', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-', '-af',
                        f'apad=pad_dur=0.2,rubberband=pitch={2 ** (st / 12):.5f}:tempo={tempo:.4f}:formant=preserved:pitchq=quality:transients=smooth',
                        '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-'],
                       input=np.asarray(x, np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(r.stdout, np.float32).astype(float)
    e = envelope(y, sr)
    on = np.flatnonzero(e > e.max() * 0.0125)
    return y[on[0]:on[-1] + 1]


def envelope(x, sr, ms=12):
    n = max(1, int(sr * ms / 1000))
    return np.sqrt(np.convolve(np.asarray(x, float) ** 2, np.ones(n) / n, 'same'))


def close_gaps(x, sr, keep=0.035, floor_db=-34):
    """Shorten silences inside the line to `keep` seconds, with a crossfade."""
    e = envelope(x, sr)
    quiet = e < e.max() * 10 ** (floor_db / 20)
    out, i, n, k, f = [], 0, len(x), int(keep * sr), int(0.004 * sr)
    edges = np.flatnonzero(np.diff(np.r_[0, quiet.astype(int), 0]))
    for a, b in zip(edges[::2], edges[1::2]):
        if a == 0 or b == n or b - a <= k + 2 * f:
            continue
        cut = a + k // 2
        head = np.array(x[i:cut + f], float)
        tail = x[b - k // 2 - f:b - k // 2]
        r = np.linspace(0, 1, f)
        head[-f:] = head[-f:] * r[::-1] + tail * r
        out.append(head)
        i = b - k // 2
    return np.concatenate(out + [np.asarray(x[i:], float)])


def grit(x, sr, amount, seed=1):
    """Noise that rises and falls with the voice (what a radio or a hot 4-bit recording adds). amount: noise / voice level."""
    if amount <= 0:
        return x
    rng = np.random.default_rng(seed)
    env = envelope(x, sr, 6)
    noise = rng.standard_normal(len(x)) * env
    sos = butter(2, [300, min(9000, sr * 0.45)], 'band', fs=sr, output='sos')
    noise = sosfiltfilt(sos, noise)
    tilt = butter(1, 2500, 'low', fs=sr, output='sos')
    noise = 0.35 * noise + sosfiltfilt(tilt, noise)
    return x + noise * amount * np.sqrt((x ** 2).mean() / ((noise ** 2).mean() + 1e-12))


def flatness(x, sr, n=1024, hop=256):
    """Median spectral flatness x 1000: how noisy the recording is between and under the harmonics."""
    x = np.pad(np.asarray(x, float), n // 2, 'reflect' if len(x) > n else 'constant')
    w = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    p = np.maximum(np.abs(np.fft.rfft(w, axis=1)) ** 2, 1e-10)
    return float(np.median(np.exp(np.log(p).mean(1)) / p.mean(1))) * 1000


def fit_grit(clips, target, sr, finish=lambda x: x):
    """The noise amount that gives the clips the originals' median flatness."""
    best = min(np.arange(0, 0.5, 0.03), key=lambda a: abs(np.median([flatness(finish(grit(x, sr, a)), sr) for x in clips]) - target))
    return float(best)


BANDS = ((2000, 5500), (5500, 11000))                        # presence, sibilance: where a dub starts to sting


def _bands(x, sr):
    from scipy.signal import stft
    f, _, z = stft(x, sr, nperseg=512, noverlap=384)
    p = np.abs(z) ** 2
    total = p[f >= 300].sum(0) + 1e-12
    on = total > total.max() * 1e-3
    return f, z, on, [p[(f >= a) & (f < b)].sum(0) / total for a, b in BANDS]


def ceilings(originals, sr):
    """How bright the actor's own brightest moments are: the 85th percentile of the
    presence band's share over all voiced frames, the 95th of the sibilance band's (s and sh are rare but must stay crisp)."""
    shares = [[], []]
    for x in originals:
        _, _, on, s = _bands(x, sr)
        for k in (0, 1):
            shares[k].append(s[k][on])
    return [float(np.percentile(np.concatenate(s), q)) for s, q in zip(shares, (85, 95))]


def soften(x, sr, limit, max_db=9.0):
    """Turn a band down only in the moments where its share is above the actor's ceiling; everything else is untouched."""
    from scipy.signal import istft
    f, z, on, shares = _bands(x, sr)
    for (a, b), s, top in zip(BANDS, shares, limit):
        s = np.clip(s, 1e-9, 0.999)
        top = min(max(top, 0.02), 0.95)
        gain = np.where(on & (s > top), np.sqrt(top / (1 - top) * (1 - s) / s), 1.0)      # brings the share down to the ceiling
        gain = np.maximum(gain, 10 ** (-max_db / 20))
        gain = np.convolve(np.pad(gain, 2, 'edge'), [0.1, 0.2, 0.4, 0.2, 0.1], 'valid')
        edge = np.clip(np.minimum((f - a) / 400 + 0.5, (b - f) / 400 + 0.5 if b < sr / 2 - 100 else 1), 0, 1)[:, None]
        z = z * (1 - edge * (1 - gain[None, :]))
    y = istft(z, sr, nperseg=512, noverlap=384)[1]
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def tame_top(x, sr, originals, at=7000):
    """For finished clips: a plain shelf that brings the band above `at` down to the originals' level (never up)."""
    from scipy.signal import firwin2, fftconvolve

    def level(y):
        p = np.abs(np.fft.rfft(y)) ** 2
        f = np.fft.rfftfreq(len(y), 1 / sr)
        return 10 * np.log10(p[f > at + 1000].sum() / p[(f > 300) & (f < at)].sum())
    cut = min(0.0, level(np.concatenate(originals)) - level(x))
    taps = firwin2(255, [0, at, at + 1000, sr / 2], [1, 1, 10 ** (cut / 20), 10 ** (cut / 20)], fs=sr)
    return fftconvolve(x, taps, 'same')
