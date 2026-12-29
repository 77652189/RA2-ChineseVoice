"""Game text: Traditional -> old Simplified (work/text_all.csv) -> rules -> hand fixes -> subtitles that follow our dub.
Writes lines/text/final.csv (game,key,text) and, with a folder argument, ra2.csf / ra2md.csf there."""
import csv, re, sys
from pathlib import Path
sys.path[:0] = ['.', 'tools']
from ra2voice import csf
from text_rules import apply

TITLE = {'ra2': '红色警戒 2 ', 'yr': '尤里的复仇'}


def load_base():
    ids, first = {}, {}
    for l in open('lines/text/base.tsv', encoding='utf-8'):
        i, k, s = l.rstrip('\n').split('\t', 2)
        first[int(i)] = eval(s)
        for x in k.split(';'):
            ids[x] = int(i)
    return ids, first


def fixes(first):
    out = {}
    for n, l in enumerate(open('lines/text/fixes.txt', encoding='utf-8'), 1):
        l = l.rstrip('\n')
        if not l or l[0] == '#':
            continue
        a, t = l.split('|', 1)
        for i in map(int, a.split('+')):
            assert i in first, (n, i)
            assert i not in out, f'line {n}: {i} fixed twice'
            new = t.replace('\\n', '\n')
            if re.fullmatch('<.*>', new) and new != '<t>':  # keep the "(2-4)" player count of the old name
                tail = re.search(r'（[\d-]+）$', first[i])
                new = new[1:-1] + (tail.group() if tail else '')
            out[i] = new
    return out


def spec(s):
    return re.findall(r'%[-0-9]*(?:hs|[a-zA-Z])', s)


def build():
    ids, first = load_base()
    fix = fixes(first)
    voice = {x['name'].lower(): x['zh'] for x in csv.DictReader(open('lines/voice.csv', encoding='utf-8-sig')) if x['zh']}
    out, bad = {}, []
    for r in csv.DictReader(open('work/text_all.csv', encoding='utf-8-sig')):
        key, old = r['key'], r['simp']
        for g in r['games'].split('+'):
            tag = key + ('' if '+' in r['games'] else '~1' if g == 'ra2' else '~2')
            if key.startswith('VOX:'):
                zh = voice.get(key[4:].lower())
                new = zh if zh and re.search('[\u4e00-\u9fff]', zh) else apply(old)
            else:
                i = ids[tag]
                new = fix[i].replace('<t>', TITLE[g]) if i in fix else apply(old)
            if spec(new) != spec(old):
                bad.append((g, key, old, new))
            out[g, key] = new.replace('\u3000', '') if old.strip() else old
    return out, bad


if __name__ == '__main__':
    out, bad = build()
    with open('lines/text/final.csv', 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f); w.writerow(['game', 'key', 'text']); w.writerows((g, k, t) for (g, k), t in out.items())
    print(len(out), 'strings; placeholder mismatches:', len(bad))
    for b in bad:
        print('  ', b)
    if len(sys.argv) > 1:
        dst = Path(sys.argv[1])
        for g, name in (('ra2', 'ra2.csf'), ('yr', 'ra2md.csf')):
            head, entries = csf.parse_full(open('work/text_orig/' + name, 'rb').read())
            new = [(k, out.get((g, k.upper()), t), x, n) for k, t, x, n in entries]
            data = csf.write(head, new)
            assert csf.parse(data).keys() == {k: 0 for k, *_ in entries}.keys()
            (dst / name).write_bytes(data)
            print(name, len(new), 'labels,', sum(a[1] != b[1] for a, b in zip(entries, new)), 'changed')
