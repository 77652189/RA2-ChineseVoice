"""Online update rehearsal: an installed old package + a patch must give the very files a fresh install of the new package gives.

  python -X utf8 tools/update_e2e.py OLD_PACKAGE PATCH_DIR NEW_PACKAGE GAME_COPY      (each package holds test.exe, see build_installer --test)
The local server drops the first download half way (resume), then serves one corrupted file (must be refused), then behaves.
"""
import hashlib
import http.server
import json
import os
import re
import subprocess
import sys
import threading

old, patch, new, game = map(os.path.abspath, sys.argv[1:5])
state = {'mode': 'drop', 'log': []}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        p = os.path.join(patch, os.path.basename(self.path))
        if not os.path.exists(p):
            return self.send_error(404)
        b = open(p, 'rb').read()
        r = re.match(r'bytes=(\d+)-', self.headers.get('Range', ''))
        at = int(r.group(1)) if r else 0
        state['log'].append((os.path.basename(p), at))
        if p.endswith('.pak') and state['mode'] == 'bad':
            b = b[:-5] + b'\0\1\2\3\4'
        self.send_response(206 if r else 200)
        if r:
            self.send_header('Content-Range', f'bytes {at}-{len(b) - 1}/{len(b)}')
        self.send_header('Content-Length', str(len(b) - at))
        self.end_headers()
        if p.endswith('.pak') and state['mode'] == 'drop':
            self.wfile.write(b[at:at + (len(b) - at) // 2])
            self.wfile.flush()
            self.connection.close()
            return
        self.wfile.write(b[at:])


def run(pkg, *a):
    r = subprocess.run([os.path.join(pkg, 'test.exe'), '--dir', game, *a], capture_output=True, text=True, encoding='mbcs', errors='replace')
    print('   ', ' '.join(a), '->', r.returncode, (r.stdout + r.stderr).strip().replace('\n', ' | ')[:400], flush=True)
    return r.returncode, r.stdout


def snap():
    out = {}
    for d, _, fs in os.walk(game):
        for f in fs:
            p = os.path.join(d, f)
            if re.search(r'^expand(md)?(09|1\d)\.mix$|\.csf$|^subtitle|^tau|\.exe$', f, re.I) and 'CNVoice_backup' not in d:
                out[os.path.relpath(p, game).lower()] = hashlib.sha1(open(p, 'rb').read()).hexdigest()
    return out


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
pj = os.path.join(old, 'files', 'package.json')
pkg = json.load(open(pj, encoding='utf-8'))
pkg['update_url'] = f'http://127.0.0.1:{srv.server_port}/manifest.json'
json.dump(pkg, open(pj, 'w', encoding='utf-8'))
ALL = 'unit,eva,movie,taunt,text,speed'
run(old, '--games', 'ra2,yr', '--components', 'none')
run(old, '--games', 'ra2,yr', '--components', ALL)
before = snap()
assert run(old, '--update')[0] != 0 and snap() == before, 'a broken download must change nothing'
state['mode'] = 'bad'
assert run(old, '--update')[0] != 0 and snap() == before, 'a corrupted download must change nothing'
state['mode'] = 'ok'
assert run(old, '--update')[0] == 0
assert any(at > 0 for _, at in state['log']), 'never resumed'
updated = snap()
assert updated != before
n = len([x for x in state['log'] if x[0].endswith('.pak')])
assert 'up to date' in run(old, '--update')[1] and len([x for x in state['log'] if x[0].endswith('.pak')]) == n, 'second check must download nothing'
run(old, '--games', 'ra2,yr', '--components', ALL)
assert snap() == updated, 'installing again from the updated package keeps the update'
run(old, '--games', 'ra2,yr', '--components', 'none')
run(new, '--games', 'ra2,yr', '--components', ALL)
fresh = snap()
diff = [k for k in fresh if fresh[k] != updated.get(k)] + [k for k in updated if k not in fresh]
print('files compared', len(fresh), 'changed by the update', sum(before.get(k) != v for k, v in updated.items()), 'different from a fresh install:', diff)
run(new, '--games', 'ra2,yr', '--components', 'none')
sys.exit(bool(diff))
