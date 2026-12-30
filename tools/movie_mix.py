"""Movies, step 5: take the English out, lay the Chinese in, write the sound back into the Bink file, make the subtitles.

  python -X utf8 tools/movie_mix.py [--only NAME ...] [--wav]     -> work/movies/out/<name>.bik (and .wav), work/text_out/subtitle*.txt
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import sys

import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from ra2voice import audio_io, bink, eq, movielines, subs, wsola  # noqa: E402

M = os.path.join(ROOT, 'work', 'movies')
MAX_RATE = 1.18


def active(x, sr):
    """RMS over the frames that carry voice"""
    h = sr // 50
    n = len(x) // h
    if not n:
        return 1e-6
    e = np.mean(x[:n * h].reshape(n, h) ** 2, axis=1)
    return float(np.sqrt(np.mean(e[e > e.max() * 1e-3]))) if e.max() > 0 else 1e-6


def trim(x, sr):
    h = sr // 100
    n = len(x) // h
    e = np.abs(x[:n * h]).reshape(n, h).max(1)
    k = np.flatnonzero(e > e.max() * 10 ** (-42 / 20))
    return x[max(0, k[0] * h - int(.02 * sr)):min(len(x), (k[-1] + 1) * h + int(.04 * sr))]


def mix(name, rows, pick, want_wav=False):
    sr, src = wavfile.read(os.path.join(M, name + '.wav'))
    x = src.astype(np.float32) / 32768
    x = x if x.ndim > 1 else x[:, None]
    v = np.load(os.path.join(M, name + '_voc.npy')).astype(np.float32) / 32768
    v = v if v.ndim > 1 else v[:, None]
    n = min(len(x), len(v))
    v = v[:n]
    mono = v.mean(1)
    rows = [r for r in rows if r['key'] in pick]
    dubs, sp = {}, {}
    for r in rows:
        dubs[r['key']] = trim(audio_io.load_mono(os.path.join(M, 'cand', pick[r['key']]), sr), sr)
        sp.setdefault(r['color'], []).append(r)
    for g in sp.values():                                      # one curve per speaker of the movie
        o = np.concatenate([mono[int(r['a'] * sr):int(r['b'] * sr)] for r in g])
        d = np.concatenate([dubs[r['key']] for r in g])
        if len(o) > 3 * sr and len(d) > 3 * sr:
            taps = eq.design([o], [d], sr)
            for r in g:
                dubs[r['key']] = eq.apply(dubs[r['key']], taps)
    cut = np.zeros(n, np.float32)                              # 1 where the English voice goes away
    out = np.zeros(n, np.float32)
    fade = int(.04 * sr)
    placed, notes = [], []
    for i, r in enumerate(rows):
        a, b = int(r['a'] * sr), int(r['b'] * sr)
        cut[max(0, a - int(.12 * sr)):min(n, b + int(.15 * sr))] = 1
        nxt = int(rows[i + 1]['a'] * sr) if i + 1 < len(rows) else n
        room = max(nxt - a - int(.06 * sr), int(.3 * sr))
        room = min(room, n - a)
        d = dubs[r['key']]
        if len(d) > room:
            rate = min(MAX_RATE, len(d) / room)
            d = wsola.stretch(d, rate, sr)
            if len(d) > room * 1.02:
                notes.append((r['key'], round((len(d) - room) / sr, 2)))
        d = d[:n - a]
        d = d * (active(mono[a:b], sr) / (active(d, sr) + 1e-9))
        f = min(len(d) // 4, int(.008 * sr))
        d[:f] *= np.linspace(0, 1, f)
        d[-f:] *= np.linspace(1, 0, f)
        out[a:a + len(d)] += d
        placed.append((r, a / sr, len(d) / sr))
    k = np.hanning(2 * fade + 1).astype(np.float32)
    cut = np.convolve(cut, k / k.sum(), 'same')[:, None]
    y = x.copy()
    y[:n] = x[:n] - v * cut
    y[:n] += out[:, None]
    peak = np.abs(y).max()
    if peak > .985:                                            # soft ceiling, not a level change for the whole movie
        over = np.abs(y) > .85
        y[over] = np.sign(y[over]) * (.85 + .13 * np.tanh((np.abs(y[over]) - .85) / .13))
    pcm = np.clip(np.round(y * 32767), -32768, 32767).astype(np.int16)
    os.makedirs(os.path.join(M, 'out'), exist_ok=True)
    new = bink.replace_audio(open(os.path.join(M, name + '.bik'), 'rb').read(), pcm)
    open(os.path.join(M, 'out', name + '.bik'), 'wb').write(new)
    if want_wav:
        wavfile.write(os.path.join(M, 'out', name + '.wav'), sr, pcm)
    return name, placed, notes


def cards(text, limit=22):
    """Cut a line at punctuation into subtitle cards."""
    bits, out = re.findall(r'[^，。！？；：…、]+[，。！？；：…、]*”?', text) or [text], []
    for b in bits:
        if out and len(out[-1]) + len(b) <= limit:
            out[-1] += b
        else:
            out.append(b)
    return out


def subtitles(done):
    """done: {(game, movie): [(row, start, length)]}"""
    from movie_segments import S
    from text_rules import apply
    for g, fn in (('ra2', 'subtitle.txt'), ('yr', 'subtitlemd.txt')):
        res = {}
        for m, old in S[g].items():
            if (g, m) not in done:                             # not dubbed: the old text in mainland Simplified
                res[m] = [dict(x, text=apply(CC(x['text']))) for x in old]
                continue
            res[m] = []
            for r, t, d in done[g, m]:
                c = cards(r['zh'].replace('"', '”'))
                total = sum(map(len, c))
                for k in c:
                    s = d * len(k) / total
                    res[m].append(dict(t=t, dur=s, pos='14:Center', color=r['color'] or '255:255:0', text=k))
                    t += s
                res[m][-1]['dur'] += .25
            for p, q in zip(res[m], res[m][1:]):
                p['dur'] = max(.3, min(p['dur'], q['t'] - p['t']))
        for (gg, m), rows in done.items():                     # dubbed movies that had no subtitles
            if gg == g and m not in res:
                res[m] = [dict(t=t, dur=d, pos='14:Center', color='255:255:0', text=r['zh']) for r, t, d in rows]
        open(os.path.join(ROOT, 'work', 'text_out', fn), 'w', encoding='utf-16', newline='').write(subs.write(res))
        print(fn, len(res), 'movies', sum(map(len, res.values())), 'cards')


def CC(t):
    from opencc import OpenCC
    CC.c = getattr(CC, 'c', None) or OpenCC('tw2s')
    return CC.c.convert(t)


def cached(name, rows, pick, wav, reuse):
    """mix(), or its earlier result when neither the lines nor the chosen takes changed (--reuse)."""
    takes = [os.path.join(M, 'cand', pick[r['key']]) for r in rows if r['key'] in pick]    # by content: a redubbed take keeps its name
    sums = [hashlib.sha1(open(t, 'rb').read()).hexdigest() for t in takes]
    key = json.dumps([rows, sums], ensure_ascii=False, sort_keys=True)
    p = os.path.join(M, 'out', name + '.json')
    if reuse and os.path.exists(p) and os.path.exists(p[:-5] + '.bik'):
        old = json.load(open(p, encoding='utf-8'))
        if old['key'] == key:
            return old['result']
    r = mix(name, rows, pick, wav)
    json.dump({'key': key, 'result': r}, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--wav', action='store_true')
    ap.add_argument('--reuse', action='store_true')
    a = ap.parse_args()
    rows = json.load(open(os.path.join(M, 'lines.json'), encoding='utf-8'))
    pick = json.load(open(os.path.join(M, 'pick.json')))
    by = {}
    for r in rows:
        by.setdefault(r['name'], []).append(r)
    names = [n for n in by if not a.only or n in a.only or by[n][0]['movie'] in a.only]
    done = {}
    with concurrent.futures.ProcessPoolExecutor(4) as ex:
        for name, placed, notes in ex.map(cached, names, [by[n] for n in names], [pick] * len(names), [a.wav] * len(names),
                                          [a.reuse] * len(names)):
            done[by[name][0]['game'], by[name][0]['movie']] = placed
            if notes:
                print('runs into the next line:', notes)
    if not a.only:
        subtitles(done)
    print('FINISHED', len(done))


if __name__ == '__main__':
    main()
