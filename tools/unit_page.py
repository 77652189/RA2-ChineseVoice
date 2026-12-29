"""One row per unit: several lines joined into one clip, original and Chinese.  The listener answers only "fine" or "not like him".
  python -X utf8 tools/unit_page.py OUT.html GROUP=名字 [GROUP=名字 ...]"""
import csv
import html
import os
import sys

out, groups = sys.argv[1], [a.split('=') for a in sys.argv[2:]]
sys.argv = ['x', os.devnull, 'nothing']
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'tools', 'listen_page.py'), encoding='utf-8').read().split('GROUP = ')[0]
exec(src)                                                     # noqa: S102  (cell, orig, audio_io)
import tempfile                                               # noqa: E402

KEYS = ('se', 'mo', 'at')


def joined(paths):
    parts = []
    for p in paths:
        x = audio_io.load_mono(p, 22050)
        parts += [x, np.zeros(22050 * 35 // 100)]
    f = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
    f.close()
    audio_io.save_wav(f.name, audio_io.to_int16(np.concatenate(parts)), 22050)
    c = cell(f.name)
    os.unlink(f.name)
    return c


rows = list(csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')))
body, old = [], os.environ.get('OLD_VOICES')
new = os.environ.get('NEW_VOICES', os.path.join(ROOT, 'voices'))
for i, (g, title) in enumerate(groups, 1):
    mine = [r for r in rows if r['group'] == g and r['zh'] and os.path.exists(os.path.join(ROOT, 'voices', r['name'] + '.wav'))]
    pick = []
    for k in KEYS:                                            # two of each kind: selected, move, attack; the longer ones
        pick += sorted([r for r in mine if r['name'][4:].startswith(k)], key=lambda r: -float(r['seconds']))[:2]
    pick = pick or mine[:4]                                    # taunts have no select / move / attack
    text = ' '.join(html.escape(r['zh']) for r in pick)
    body.append(f'<tr><td>{i}</td><td><b>{title}</b><br><small>共 {len(mine)} 句。{text}</small></td>{joined([orig(r["name"]) for r in pick])}'
                f'{joined([os.path.join(old, r["name"] + ".wav") for r in pick]) if old else ""}'
                f'{joined([p if os.path.exists(p := os.path.join(new, r["name"] + ".wav")) else os.path.join(ROOT, "voices", r["name"] + ".wav") for r in pick])}</tr>')
open(out, 'w', encoding='utf-8').write(
    '<!doctype html><html lang=zh><meta charset=utf-8><title>单位配音抽查</title><style>body{font:15px "Microsoft YaHei UI",sans-serif;'
    'background:#15171b;color:#ddd;margin:24px auto;max-width:1040px;padding:0 16px}td,th{padding:10px 8px;border-bottom:1px solid #333;'
    'text-align:left}small{color:#999;line-height:1.6}audio{width:250px;height:34px}</style><h1>单位配音抽查</h1>'
    + os.environ.get('NOTE', '<p>每个单位几句连成一段。只要回答哪几个「不像」。</p>') + '<table><tr><th>#<th>单位<th>英文原声'
    + ('<th>上一版' if old else '') + '<th>中文配音</tr>' + '\n'.join(body) + '</table></html>')
print(len(body), 'units')
