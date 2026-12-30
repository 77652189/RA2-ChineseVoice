"""Only what we are not sure of, for the user's ears -> work/ask_listen.html.   python -X utf8 tools/ask_page.py"""
import base64
import csv
import html
import json
import os
import subprocess

import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
V = {r['name']: r for r in csv.DictReader(open('lines/voice.csv', encoding='utf-8-sig'))}
L = {r['key']: r for r in json.load(open('work/movies/lines.json', encoding='utf-8'))}
P = json.load(open('work/movies/pick.json'))
FF = imageio_ffmpeg.get_ffmpeg_exe()


def orig(n):
    return f'work/movies/ref/{n}.wav' if n in L else next(p for g in ('yr', 'ra2') if os.path.exists(p := f'original/{g}/{n}.wav'))


def now(n):
    return f'work/movies/cand/{P[n]}' if n in L else f'voices/{n}.wav'


def audio(path):
    b = subprocess.run([FF, '-v', 'error', '-i', path, '-ac', '1', '-b:a', '64k', '-f', 'mp3', '-'], capture_output=True, check=True).stdout
    return f'<audio controls preload=none src="data:audio/mpeg;base64,{base64.b64encode(b).decode()}"></audio>'


def zh(n):
    return (L.get(n) or V.get(n) or {}).get('zh', '')


READ = [('vbledia', '「弹」要念 tán'), ('vintdia', '「弹」要念 tán'), ('ra2_e1ca02e2_04', '「加勒比」的「勒」要念 lè'), ('irommob', '「步调」要念 bù diào'), ('vsubmoc', '「潜行」要念 qián xíng'),
        ('xc1so01', '「重型」要念 zhòng'), ('cevau08', '「重型」要念 zhòng'), ('yr_c7b6a86e_02', '「重型」要念 zhòng'), ('yr_c7b6a86e_00', '原来是「正朝你逼近」，改成「正向」'), ('ra2_add91de1_01', '原来是「模样」，改成「样子」')]
READ2 = [('tauyu01', '「感觉」念 gǎn jué'), ('ra2_0501dbb1_00', '「传来情报」念 chuán'), ('tauyu07', '「尊重」念 zhòng'), ('mt2ds03', '「红色」念 sè'), ('icraata', '「快乐」念 lè'), ('ra2_33939dd6_01', '「卡维利」念 kǎ'), ('ra2_ee3660b2_00', '前半句「摇起来」听不听得清'), ('yr_f21d4216_09', '「博士」听不听得清')]
WHO = [('yr_1ddf2928_09a', '尤里复仇开场。我当成总统杜根认出尤里时说的'), ('ra2_1f204132_01b', '原版苏联第 7 关开场。听说总理病倒后的一句「Really?」，我当成弗拉基米尔说的'),
       ('ra2_f417fa31_07', '原版苏联第 4 关开场。我当成尤里说的，也可能是洛马诺夫'), ('ra2_1ddf2928_29', '原版开场。发射核弹前的「Verification?」，我当成总统说的')]
PITCH = ['vaposeb', 'idesatb', 'iarnate', 'iarnseb', 'icfssea', 'ienyseb', 'islyata', 'vslaatb', 'vslahaa', 'vslasec', 'isnimob', 'vscosea', 'cyur056', 'cyur084', 'cyur140', 'mt2ds19', 'ra2_e32810f5_05', 'ra2_d3b0eeb5_11', 'ra2_123e3175_15', 'yr_081fabf6_02']
rows, k = [], 0


def section(title, note, items, choices, old=False):
    global k
    rows.append(f'<h2>{title}</h2><p>{note}</p>')
    for n, why in items:
        k += 1
        cells = [f'<div><small>英文原声</small>{audio(orig(n))}</div>']
        o = f'work/ask/old/{n}.wav'
        if old and os.path.exists(o):
            cells.append(f'<div><small>旧版</small>{audio(o)}</div>')
        if zh(n):
            cells.append(f'<div><small>{"新版" if old else "中文配音"}</small>{audio(now(n))}</div>')
        opts = ''.join(f'<label><input type=radio name=q{k} value="{c}">{c}</label>' for c in choices)
        rows.append(f'<section data-n="{k} {n}"><b>{k}. {html.escape(zh(n) or "（保留英文原声）")}</b><i>{html.escape((L.get(n) or V.get(n))["en"][:120])}</i><p>{html.escape(why)}</p>'
                    f'<div class=a>{"".join(cells)}</div><div class=o>{opts}<input type=text placeholder="想说的（可不填）"></div></section>')


section('一、读音：新版念对了吗', '这几句刚按多音字检查的结果重配。旧版也放着，如果旧版本来就对，选「旧版更好」。', READ, ['新版对', '新版还是错', '旧版更好'], True)
section('二、读音：机器有点怀疑，我觉得没问题', '没有重配，请帮忙确认。', READ2, ['没问题', '念错了'])
section('三、这句是谁说的', '官方字幕没写清楚说话人，我是按上下文和声纹猜的。听听中文声音跟画面里的人对不对得上。', WHO, ['对', '不是这个人'])
section('四、音高和原声差得较多', '电脑量出来比原声高或低不少，也没有更接近的版本。多数是喊叫或很短的句子，可能只是量不准。', [(n, '') for n in PITCH], ['可以', '不像，重配'])
section('五、英文听不清', '请听听原声到底说的是什么。', [('ibruatb', '狂兽人攻击时说的，后半句是 my friend，前半句听不清'), ('icramof', '疯狂伊文的嘟囔，听不清，现在保留英文')], ['现在这样就行', '我听出来了（写在后面）'])
open('work/ask_listen.html', 'w', encoding='utf-8').write('''<!doctype html><html lang=zh><meta charset=utf-8><title>红警2 配音：拿不准的句子</title><style>
body{font:16px "Microsoft YaHei UI",sans-serif;background:#15171b;color:#ddd;max-width:900px;margin:24px auto 90px;padding:0 16px}h2{margin-top:36px;color:#fff}section{border:1px solid #333;border-radius:8px;padding:12px 14px;margin:10px 0}
i{color:#888;display:block;font-size:13px;margin-top:3px}section p{margin:4px 0;color:#aaa;font-size:14px}.a{display:flex;flex-wrap:wrap;gap:14px;margin:8px 0}.a small{display:block;color:#999}audio{width:250px;height:34px}
label{margin-right:16px;cursor:pointer}input[type=text]{background:#1f2228;border:1px solid #444;color:#ddd;border-radius:5px;padding:4px 8px;width:220px}#bar{position:fixed;bottom:0;left:0;right:0;background:#1f2228;padding:12px;text-align:center}
button{background:#d7262e;color:#fff;border:0;border-radius:6px;font-size:16px;padding:8px 22px;cursor:pointer}</style><h1>拿不准的句子</h1><p>只点有意见的也行，没点的我当成「可以」。选完点最下面的按钮，粘贴给我。</p>'''
    + ''.join(rows) + '''<div id=bar><button onclick="go()">复制结果</button> <span id=m></span></div><script>
function go(){let t=[...document.querySelectorAll('section')].map(s=>{let c=s.querySelector('input:checked'),x=s.querySelector('input[type=text]').value.trim();return c||x?s.dataset.n+'：'+(c?c.value:'')+(x?'（'+x+'）':''):''}).filter(x=>x).join('\\n')||'都可以';
navigator.clipboard.writeText(t).then(()=>m.textContent='已复制，粘贴给我就行',()=>{let a=document.createElement('textarea');a.value=t;document.body.append(a);a.select();document.execCommand('copy');a.remove();m.textContent='已复制，粘贴给我就行'})}
document.addEventListener('play',e=>document.querySelectorAll('audio').forEach(a=>a!==e.target&&a.pause()),true)</script></html>''')
print(k, 'items', os.path.getsize('work/ask_listen.html') >> 10, 'KB')
