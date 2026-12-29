"""Movie subtitles (subtitle.txt / subtitlemd.txt, UTF-16). Times are HH:MM:SS:TT with TT in 1/60 s; the colour marks the
speaker; a duration of 0 means "until the next line"."""
import re

LINE = re.compile(r'<Time=(\d+):(\d+):(\d+):(\d+), *Duration=(\d+):(\d+):(\d+):(\d+), *Position=([^,]*), *Color=([\d:]+),? *Text="(.*)">')


def _sec(a):
    h, m, s, t = map(int, a)
    return h * 3600 + m * 60 + s + t / 60


def parse(text):
    """-> {MOVIE: [dict(t, dur, pos, color, text)]}"""
    out, cur = {}, None
    for l in text.splitlines():
        l = l.strip()
        if m := re.match(r'BeginMovie\s+(\S+)', l, re.I):
            cur = out.setdefault(m[1].upper(), [])
        elif l.lower().startswith('endmovie'):
            cur = None
        elif cur is not None and (m := LINE.match(l)):
            g = m.groups()
            cur.append(dict(t=_sec(g[:4]), dur=_sec(g[4:8]), pos=g[8], color=g[9], text=g[10]))
    return out


def stamp(x):
    n = round(x * 60)
    return f'{n // 216000:02d}:{n // 3600 % 60:02d}:{n // 60 % 60:02d}:{n % 60:02d}'


def write(movies):
    o = ['; Comments begin with a semicolon character.']
    for name, lines in movies.items():
        o += ['', 'BeginMovie ' + name]
        o += [f'<Time={stamp(l["t"])}, Duration={stamp(l["dur"])}, Position={l["pos"]}, Color={l["color"]}, Text="{l["text"]}">' for l in lines]
        o.append('EndMovie')
    return '\r\n'.join(o) + '\r\n'
