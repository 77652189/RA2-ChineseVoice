"""lines/zh/*.txt (name|Chinese|corrected English or note) -> lines/voice.csv; other rows stay.  python -X utf8 tools/merge_zh.py"""
import csv
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
MERGE = {'igia': 'igi_', 'igim': 'igi_', 'igis': 'igi_', 'igif': 'igi_', 'igid': 'igi_'}      # one actor, a three-letter prefix
MISSION = re.compile(r'(?:ma|ms|mt|mc|xa|xs|xc|mb)[0-9a-z]([a-z]{2})\d+$')


def group(n):
    """Unit voices: the four-letter prefix. Campaign files carry the speaker at letters 4-5: one group per speaker."""
    if re.match(r'maaei\d\db$', n):
        return 'm_ev'                                          # Eva answering Einstein
    m = MISSION.match(n.rstrip('ab') if n.startswith('maaei') else n)
    return 'm_' + m.group(1) if m else n[:5] if n.startswith('wdom') else n[0] + '_p' if re.match(r'[as]0\d_p', n) else MERGE.get(n[:4], n[:4])


asr = json.load(open('lines/asr_en.json', encoding='utf-8'))
cat = {}
for r in csv.DictReader(open('lines/catalog.csv', encoding='utf-8-sig')):
    cat[r['name']] = r                                          # Yuri's Revenge comes second and wins
rows = {r['name']: r for r in csv.DictReader(open('lines/voice.csv', encoding='utf-8-sig'))}
fields = list(next(iter(rows.values())))
for p in sorted(set(glob.glob('lines/zh/*.txt')) - {os.path.join('lines/zh', 'movies.txt')}):
    for i, line in enumerate(open(p, encoding='utf-8'), 1):
        if not line.strip() or line[0] == '#':
            continue
        n, zh, extra = (line.rstrip('\n').split('|') + [''])[:3]
        if n not in cat and n[:-1] in cat and n[-1] in 'ab':       # one speaker's part of a clip (tools/join_parts.py)
            cat[n] = dict(cat[n[:-1]], store='part', zh_old='')
        if n not in cat:
            raise SystemExit(f'{p}:{i}: no such clip {n}')
        c = cat[n]
        en = asr.get(f"{c['game']}/{n}", [''])[0][:200]
        rows[n] = dict(zip(fields, [n, group(n), c['store'], c['seconds'], extra if zh and extra else c['en'] or en, zh,
                                    c['zh_old'], '' if zh else extra]))
with open('lines/voice.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fields)
    w.writeheader()
    w.writerows(rows.values())
print(len(rows), 'lines,', sum(bool(r['zh']) for r in rows.values()), 'to dub')
