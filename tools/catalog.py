"""List every voice line of Red Alert 2 and Yuri's Revenge into lines/catalog.csv.

  python tools/catalog.py [GAME_DIR]

Kinds: unit (audio.bag clip used by an event that a unit's Voice* key names), eva (eva.ini / evamd.ini), and `other`
bag clips / wav entries left for a listening check. en = Text= of eva.ini; zh_old = the VOX: string of the game's csf.
"""
import collections
import csv
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import bank                                     # noqa: E402
from ra2voice.mix import Mix, file_id                         # noqa: E402

# campaign heroes and map-only units have no Voice* key in the main rules: their events still follow the naming
VOICE_EVENT = re.compile(r'(select|move|attackcommand|fear|created?|capture|deploy|enter|harvest|specialattackcommand)$')

GAME = r'C:\Program Files (x86)\Steam\steamapps\common\Command & Conquer Red Alert II'
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'RA3Modding', 'RA3-ChineseVoice'))
from ra3voice import csf                                      # noqa: E402


def ini(data):
    out, cur = {}, None
    for line in data.decode('latin-1').splitlines():
        line = line.split(';')[0].strip()
        m = re.match(r'\[(.+?)\]', line)
        if m:
            cur = out.setdefault(m.group(1).lower(), {})
        elif cur is not None and '=' in line:
            k, v = line.split('=', 1)
            cur[k.strip().lower()] = v.strip()
    return out


def bag_index(data):
    count = struct.unpack('<I', data[8:12])[0]
    for i in range(count):
        n, off, size, rate, flags, block = struct.unpack_from('<16sIIIII', data, 12 + 36 * i)
        yield n.split(b'\0')[0].decode('latin-1').lower(), off, size, rate, flags, block


def seconds(size, rate, flags):
    if flags & 8:
        return size * 2 / rate
    return size / rate / (2 if flags & 4 else 1) / (2 if flags & 1 else 1)


def main(game=GAME):
    op = lambda n: Mix(open(os.path.join(game, n), 'rb'))     # noqa: E731
    loc, locmd, exp = op('ra2.mix').sub('local.mix'), op('ra2md.mix').sub('localmd.mix'), op('expandmd01.mix')
    sets = [('ra2', op('language.mix'), 'audio.mix', 'ra2.csf', loc.read('sound.ini'), loc.read('eva.ini'), loc.read('rules.ini')),
            ('yr', op('langmd.mix'), 'audiomd.mix', 'ra2md.csf', exp.read('soundmd.ini'), locmd.read('evamd.ini'), exp.read('rulesmd.ini'))]
    rows = []
    for g, lang, amix, table, sound, eva, rules in sets:
        sound, eva, rules = ini(sound), ini(eva), ini(rules)
        audio = lang.sub(amix)
        text = {k.upper(): v for k, v in csf.parse(open(os.path.join(game, table), 'rb').read()).items()}
        voiced = collections.defaultdict(set)                  # event -> {(unit, key)}
        for unit, kv in rules.items():
            for k, v in kv.items():
                if k.startswith('voice') or k in ('diesound', 'crashingsound', 'taunt'):
                    for ev in v.split(','):
                        voiced[ev.strip().lower()].add((unit, k))
        used = collections.defaultdict(list)                   # clip -> [event]
        for ev, kv in sound.items():
            for s in kv.get('sounds', '').split():
                used[s.strip('$').lower()].append(ev)
        for n, off, size, rate, flags, block in bag_index(audio.read('audio.idx')):
            hits = sorted({h for ev in used[n] for h in voiced.get(ev, ()) if h[1].startswith('voice')})
            is_voice = hits or any(VOICE_EVENT.search(ev) for ev in used[n])
            rows.append([g, 'unit' if is_voice else 'other', 'bag', n, round(seconds(size, rate, flags), 2),
                         '/'.join(sorted({u for u, _ in hits})), ' '.join(used[n]), '', text.get('VOX:' + n.upper(), '')])
        known = {}
        for ev, kv in eva.items():
            for side in ('allied', 'russian', 'yuri'):
                if kv.get(side):
                    known[kv[side].lower()] = (ev, side, kv.get('text', ''))
        vox = {k[4:].lower() for k in text if k.startswith('VOX:')}
        named = {file_id(n + '.wav'): n for n in vox | set(known)}
        for i, (o, s) in audio.entries.items():
            head = audio.read(i)[:64]
            if head[:4] != b'RIFF':
                continue
            n = named.get(i, f'{i:08x}')
            ev = known.get(n, ('', '', ''))
            byte_rate = struct.unpack_from('<I', head, 28)[0]
            rows.append([g, 'eva' if n in known else 'other', 'wav', n, round(s / byte_rate, 2), ev[1], ev[0], ev[2],
                         text.get('VOX:' + n.upper(), '')])
    for f in sorted(os.listdir(os.path.join(game, 'Taunts'))):      # loose files both games read; the multiplayer taunts F5-F12
        if f.lower().endswith('.wav'):
            n = f[:-4].lower()
            pcm, sr = bank.wav_decode(open(os.path.join(game, 'Taunts', f), 'rb').read())
            rows.append(['yr', 'taunt', 'file', n, round(len(pcm) / sr, 2), n[3:5], 'taunt', '', text.get('VOX:' + n.upper(), '')])
    with open(os.path.join(ROOT, 'lines', 'catalog.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow('game kind store name seconds owner event en zh_old'.split())
        w.writerows(rows)
    for g in ('ra2', 'yr'):
        for kind, store in (('unit', 'bag'), ('eva', 'wav'), ('other', 'bag'), ('other', 'wav'), ('taunt', 'file')):
            r = [x for x in rows if x[:3] == [g, kind, store]]
            print(g, kind, store, len(r), 'min', round(sum(x[4] for x in r) / 60, 1), 'en', sum(bool(x[7]) for x in r), 'zh', sum(bool(x[8]) for x in r))


if __name__ == '__main__':
    main(*sys.argv[1:])
