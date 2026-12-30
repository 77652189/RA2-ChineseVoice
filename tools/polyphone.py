"""Did the dub read every polyphonic character right?  RA3-ChineseVoice's scorer on all our lines -> lines/polyphone.csv (worst first).

  python -X utf8 tools/polyphone.py            Whisper weighs each reading's homophone against the sound; margin < 0 = sounds like another
A (character, reading) pair that scores low everywhere is the scorer's bias, so each spot is also compared with its pair's median.
"""
import csv
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RA3 = os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice')
sys.path[:0] = [RA3, os.path.join(RA3, 'tools')]
import polyphone_score as ps                                  # noqa: E402


def main():
    voice = [('voice', r['name'], r['zh']) for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')) if r['zh']]
    pick = json.load(open(os.path.join(ROOT, 'work', 'movies', 'pick.json')))
    movie = [('movie', pick[r['key']][:-4], r['zh']) for r in json.load(open(os.path.join(ROOT, 'work', 'movies', 'lines.json'), encoding='utf-8')) if r['key'] in pick]
    ps.released = lambda _: voice + movie
    ps.OUT = os.path.join(ROOT, 'work', 'polyphone')
    ps.score_lines([v for v in voice if os.path.exists(os.path.join(ROOT, 'voices', v[1] + '.wav'))], os.path.join(ROOT, 'voices'), 'voice.csv')
    ps.score_lines(movie, os.path.join(ROOT, 'work', 'movies', 'cand'), 'movie.csv')
    rows = [r for f in ('voice.csv', 'movie.csv') for r in csv.DictReader(open(os.path.join(ps.OUT, f), encoding='utf-8-sig'))]
    group = {}
    for r in rows:
        group.setdefault((r['char'], r['reading']), []).append(float(r['margin']))
    for r in rows:
        g = group[r['char'], r['reading']]
        r['n'], r['against_group'] = len(g), round(float(r['margin']) - statistics.median(g), 2) if len(g) >= 4 else ''
    rows.sort(key=lambda r: float(r['margin']))
    with open(os.path.join(ROOT, 'lines', 'polyphone.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), 'spots,', sum(float(r['margin']) < 0 for r in rows), 'sound like another reading')


if __name__ == '__main__':
    main()
