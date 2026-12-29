"""The dubbed movie lines: lines/zh/movies.txt joined with the transcripts, snapped to where the actor starts to speak."""
import json
import os
import re
import sys

import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
M = os.path.join(ROOT, 'work', 'movies')


def script():
    """{(game, movie): [(index, forced times or None, text)]}"""
    out, cur = {}, None
    for n, l in enumerate(open(os.path.join(ROOT, 'lines', 'zh', 'movies.txt'), encoding='utf-8'), 1):
        l = l.strip()
        if not l or l[0] == '#':
            continue
        if l.startswith('=='):
            _, g, m = l.split()
            assert (g, m) not in out, f'{n}: {m} twice'
            cur = out[g, m] = []
            continue
        k, t = l.split('|', 1)
        m = re.fullmatch(r'(\d+)(?:@([\d.]+)-([\d.]+))?', k)
        assert m and t, f'line {n}: {l}'
        cur.append((int(m[1]), (float(m[2]), float(m[3])) if m[2] else None, t))
    return out


def vocals(name):
    """(sample rate, vocals [n, channels] float)"""
    sr = wavfile.read(os.path.join(M, name + '.wav'), mmap=True)[0]
    v = np.load(os.path.join(M, name + '_voc.npy')).astype(np.float32) / 32768
    return sr, v if v.ndim > 1 else v[:, None]


def voiced(v, sr):
    """10 ms frames within 30 dB of the movie's loudest voice"""
    x = v.mean(1)
    h = sr // 100
    n = len(x) // h
    e = np.sqrt(np.mean(x[:n * h].reshape(n, h) ** 2, axis=1))
    return 20 * np.log10(e / (np.percentile(e, 99.5) + 1e-9) + 1e-9) > -30


def lines(name, segs, items, v=None, sr=None):
    """[dict(key, a, b, color, en, zh)]; zh None = keep the original sound"""
    todo = {i: (f, t) for i, f, t in items}
    missing = set(range(len(segs))) ^ set(todo)
    assert not missing, f'{name}: segments {sorted(missing)} do not match'
    out = []
    for i, s in enumerate(segs):
        force, t = todo[i]
        if t == '^':
            out[-1]['b'] = s['b']
            out[-1]['en'] += s['en']
            continue
        cuts = re.findall(r'//(.+?)//', t)
        parts = re.split(r'//.+?//', t)
        words, a0 = s['w'], 0
        at = []
        for c in cuts:
            j = next((j for j in range(a0 + 1, len(words)) if words[j][0].strip().lower().startswith(c.strip().lower())), None)
            assert j, f'{name} {i}: "{c}" not found in: {s["en"]}'
            at.append(j)
            a0 = j
        edges = [0, *at, len(words)]
        for k, p in enumerate(parts):
            w = words[edges[k]:edges[k + 1]]
            a, b = (w[0][1], w[-1][2]) if not force else force
            out.append(dict(key=f'{name}_{i:02d}' + ('abcd'[k] if cuts else ''), a=a, b=b, color=s['color'], en=''.join(x[0] for x in w).strip(),
                            zh=None if p.strip() == '-' else p.strip()))
    if v is not None:
        on = voiced(v, sr)
        for q in out:
            i, j = max(0, int(q['a'] * 100) - 15), int(q['b'] * 100)
            hit = [k for k in range(i, max(i, j - 20)) if on[k:k + 8].mean() > 0.7]
            if hit:
                q['a'] = max(0.0, hit[0] / 100 - 0.03)
            tail = [k for k in range(int(q['a'] * 100), min(len(on), j + 25)) if on[k]]
            if tail and tail[-1] / 100 > q['a'] + 0.2:
                q['b'] = tail[-1] / 100 + 0.05
        for p, q in zip(out, out[1:]):
            p['b'] = min(p['b'], max(q['a'], p['a'] + 0.2))
    return out


def everything(audio=True):
    """yield (name, game, movie, [lines], sr, vocals) for each translated movie that has been transcribed"""
    from movie_segments import S, movies, segments
    sc = script()
    for n, g, t in movies():
        if (g, t) not in sc or not os.path.exists(os.path.join(M, n + '.json')):
            continue
        sr, v = vocals(n) if audio else (None, None)
        yield n, g, t, lines(n, segments(n, S[g].get(t, [])), sc[g, t], v, sr), sr, v
