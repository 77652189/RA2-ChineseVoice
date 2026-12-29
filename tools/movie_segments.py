"""Movies, step 2: cut the word-timed transcripts into dubbing segments, with the speaker taken from the subtitle colours.

  python -X utf8 tools/movie_segments.py [NAME ...]   -> work/movies/segments.csv and a compact listing on stdout
A segment ends at a speaker change, at a pause of 0.7 s, or at a sentence end followed by 0.35 s; the subtitle lines
that fall inside it are kept as the old translation.
"""
import bisect
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import subs                                      # noqa: E402

COL = {}
M = os.path.join(ROOT, 'work', 'movies')


S = {'ra2': subs.parse(open(os.path.join(ROOT, 'work/text_orig/subtitle.txt'), encoding='utf-16').read()),
     'yr': subs.parse(open(os.path.join(ROOT, 'work/text_orig/subtitlemd.txt'), encoding='utf-16').read())}


def movies():
    """[(name, game, title)] of the unique movies"""
    seen, out = set(), []
    for a, _, n, t in json.load(open(os.path.join(M, 'names.json'))):
        if n not in seen:
            seen.add(n)
            out.append((n, 'yr' if 'movmd' in a else 'ra2', (t or '?').replace('.BIK', '')))
    return out


def words(name):
    out = []
    for w, a, b in json.load(open(os.path.join(M, name + '.json'), encoding='utf-8')):
        if a is None:
            continue
        b = a + 0.3 if b is None or b < a else b
        out.append([w, a, b])
    return out


def halve(s):
    """Cut a segment over 12 s at its longest gap (at least 1.5 s of speech on either side)."""
    w = s['w']
    if s['b'] - s['a'] <= 12:
        return [s]
    cut = max((i for i in range(1, len(w)) if w[i][1] - s['a'] > 1.5 and s['b'] - w[i][1] > 1.5),
              key=lambda i: w[i][1] - w[i - 1][2] + (0.3 if re.search(r'[.,?!]$', w[i - 1][0]) else 0), default=None)
    if cut is None:
        return [s]
    return [q for part in (w[:cut], w[cut:]) for q in halve(dict(s, a=part[0][1], b=part[-1][2], en=''.join(x[0] for x in part), w=part))]


def segments(name, sub):
    w = words(name)
    times = [s['t'] for s in sub]

    def line_at(a):                                            # subtitles tend to come a little early or late
        i = bisect.bisect_right(times, a + 0.35) - 1
        return max(i, 0) if sub else None
    out = []
    for i, (t, a, b) in enumerate(w):
        k = line_at((a + b) / 2)
        c = sub[k]['color'] if sub else ''
        new = not out
        if out:
            gap = a - out[-1]['b']
            end = re.search(r'[.?!]"?$', out[-1]['en'].strip())
            new = gap > 0.7 or (end and gap > 0.35) or (c != out[-1]['color'] and (end or gap > 0.2)) or (end and b - out[-1]['a'] > 11)
        if new:
            out.append(dict(a=a, b=b, en='', color=c, lines=set()))
        out[-1]['en'] += t
        out[-1]['b'] = b
        out[-1].setdefault('w', []).append((t, a, b, k))
    out = [q for p in out for q in halve(p)]
    for s in out:
        s['lines'] = {x[3] for x in s['w']} - {None}
    used = set()
    for s in out:
        s['old'] = ''.join(sub[k]['text'] for k in sorted(s['lines'] - used))
        used |= s['lines']
    return out


def main():
    rows = []
    for n, g, t in sorted(movies(), key=lambda x: (x[1], x[2])):
        if not os.path.exists(os.path.join(M, n + '.json')) or (len(sys.argv) > 1 and t not in sys.argv[1:]):
            continue
        sub = S[g].get(t, [])
        print(f'== {g} {t} {n}' + ('' if sub else ' (no subtitles)'))
        for i, s in enumerate(segments(n, sub)):
            rows.append([n, g, t, i, round(s['a'], 2), round(s['b'], 2), s['color'], s['en'].strip(), s['old']])
            print(f"{i}|{s['a']:.1f}-{s['b']:.1f}|{COL.setdefault(s['color'], chr(97 + len(COL)))}|{s['en'].strip()}|{s['old']}")
    with open(os.path.join(M, 'segments.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow('name game movie i start end color en old'.split())
        w.writerows(rows)


if __name__ == '__main__':
    main()
