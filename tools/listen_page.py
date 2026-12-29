"""One self-contained page: original vs Chinese for every line of lines/voice.csv that has a voice.
  python -X utf8 tools/listen_page.py OUT.html [name prefix ...]"""
import base64
import csv
import html
import os
import sys

import lameenc
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from dub import orig                                          # noqa: E402
from ra2voice import audio_io                                 # noqa: E402


def cell(p):
    x = audio_io.load_mono(p, 22050)
    x = np.r_[np.zeros(1100), x, np.zeros(2200)]
    e = lameenc.Encoder()
    e.set_bit_rate(64)
    e.set_in_sample_rate(22050)
    e.set_channels(1)
    e.set_quality(2)
    b = e.encode(audio_io.to_int16(x).tobytes()) + e.flush()
    return f'<td><audio controls preload=none src="data:audio/mpeg;base64,{base64.b64encode(bytes(b)).decode()}"></audio></td>'


GROUP = {'icon': '动员兵', 'vgra': '灰熊坦克', 'ceva': 'EVA（盟军）', 'csof': 'EVA（苏军）', **{'tau' + k: '嘲讽：' + v for k, v in dict(am='美国', br='英国', cu='古巴', fr='法国', ge='德国', ir='伊拉克', ko='韩国', li='利比亚', ru='苏俄', yu='尤里').items()}}
old = os.environ.get('OLD_VOICES')                              # folder with the previous versions: adds a column
only = sys.argv[2:]
out, last, n = [], None, 0
for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'voice.csv'), encoding='utf-8-sig')):
    v = os.path.join(ROOT, 'voices', r['name'] + '.wav')
    if not os.path.exists(v) or (only and not r['name'].startswith(tuple(only))):
        continue
    if r['group'] != last:
        last = r['group']
        out.append(f'<tr><th colspan=5>{GROUP.get(last, last)}</th></tr>')
    n += 1
    out.append(f'<tr><td>{n}</td><td><b>{html.escape(r["zh"])}</b><br><small>{html.escape(r["en"])}</small></td>{cell(orig(r["name"]))}{cell(os.path.join(old, r["name"] + ".wav")) if old else ""}{cell(v)}</tr>')
open(sys.argv[1], 'w', encoding='utf-8').write(
    '<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width"><title>红警2 配音试点</title><style>'
    'body{font:15px "Microsoft YaHei UI",sans-serif;background:#15171b;color:#ddd;margin:24px auto;max-width:1080px;padding:0 16px}'
    'td,th{padding:6px 8px;border-bottom:1px solid #333;text-align:left}th{color:#f0a040;padding-top:18px}small{color:#999}audio{width:230px;height:32px}'
    '</style><h1>红警2 配音试点</h1><p>每行：编号、台词、英文原声、' + ('上一版、' if old else '') + '中文配音。只要记下不满意的编号。</p><table>' + '\n'.join(out) + '</table></html>')
print(n, 'lines')
