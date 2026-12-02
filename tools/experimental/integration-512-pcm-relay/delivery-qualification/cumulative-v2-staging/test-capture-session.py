"""Native HTTP capture test; no browser, Windows or independent acceptance claim."""
import hashlib
import json
import pathlib
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

P = pathlib.Path
HERE = P(__file__).resolve().parent
capture = runpy.run_path(str(HERE / 'capture-session.py'))['capture']


def refuse(fn):
    try:
        fn()
    except (ValueError, AssertionError, RuntimeError, OSError):
        return
    raise AssertionError('expected refusal')


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = P(tmp)
        runtime = tmp / 'runtime'
        shutil.copytree(HERE / 'composer-runtime', runtime)
        proc = subprocess.Popen(['node', str(runtime / 'cumulative-v2-staging/launch-v2.cjs'), 'interaction', '--new'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for line in proc.stdout:
                if line.startswith('Session: '): root = P(line.strip()[9:])
                if line.startswith('http://127.0.0.1:'): url = line.strip().rstrip('/'); break
            else: raise RuntimeError('launcher failed')
            html = urllib.request.urlopen(url, timeout=10).read().decode()
            token = re.search(r'const T="([0-9a-f]{48})"', html)[1]
            def action(rev, op, loss):
                data = dict(type='send', op=op, id=23, seq=1, prev=0, loss=loss)
                h = {'X-Desk':token, 'X-Desk-Revision':str(rev), 'Content-Type':'application/json', 'Origin':url}
                req = urllib.request.Request(url+'/action', data=json.dumps(data).encode(), headers=h)
                with urllib.request.urlopen(req, timeout=20) as r: return json.load(r)
            first = action(0, 'observe', 'clean')
            final = action(1, 'apply', 'reply')
            assert final['trace'][-1]['result'] == 'unknown: no authenticated reply'
            export = tmp / 'export.json'; export.write_text(json.dumps(final), encoding='utf-8')
            stale = tmp / 'stale.json'; stale.write_text(json.dumps(first), encoding='utf-8')
            output = tmp / 'capture.zip'
            refuse(lambda: capture(root, export, output))
            assert not output.exists()
        finally:
            if proc.poll() is None:
                proc.stdin.write('stop\n'); proc.stdin.flush(); proc.communicate(timeout=20)
            assert proc.returncode == 0
        refuse(lambda: capture(root, stale, output))
        assert not output.exists()
        forged = tmp / 'forged.json'
        forged_state = json.loads(export.read_bytes()); forged_state['trace'][0]['result'] = 'forged'
        forged.write_text(json.dumps(forged_state), encoding='utf-8')
        refuse(lambda: capture(root, forged, output))
        pending = root / 'dialogue.json.tmp'; pending.write_text('[]', encoding='utf-8')
        refuse(lambda: capture(root, export, output)); pending.unlink()
        refuse(lambda: capture(root, export, root/'capture.zip'))
        assert not output.exists()
        plan = tmp / 'plan.json'
        plan.write_text(json.dumps({'schema':'mhac-dialogue-plan-1','steps':[{'action':r['action'],'expect':r['result']} for r in final['trace']]}), encoding='utf-8')
        receipt = capture(root, export, output, plan)
        before = output.read_bytes()
        refuse(lambda: capture(root, export, output))
        assert output.read_bytes() == before
        with zipfile.ZipFile(output) as z:
            assert z.testzip() is None
            for line in z.read('SHA256SUMS').decode().splitlines():
                h, name = line.split('  ', 1)
                assert hashlib.sha256(z.read(name)).hexdigest() == h
            assert z.read('export.json') == export.read_bytes()
            assert z.read('plan.json') == plan.read_bytes()
            for row in final['trace']:
                for k, meta in row['wavs'].items():
                    name = f"{row['n']:02d}-{k}.wav"
                    assert z.read(name) == (root/name).read_bytes()
                    assert hashlib.sha256(z.read(name)).hexdigest() == meta['sha256']
            z.extractall(tmp/'extracted')
        rebuild = runpy.run_path(str(HERE/'scenario-replay.py'))
        e = tmp/'extracted'
        assert rebuild['render']([rebuild['session']('Owner capture', e/'export.json', e, e/'plan.json')]).encode() == (e/'replay.html').read_bytes()
        if len(sys.argv) == 2:
            with P(sys.argv[1]).open('xb') as f: f.write(before)
        bad = root/'01-tx.wav'; b = bad.read_bytes(); bad.write_bytes(b[:-1]+bytes([b[-1]^1]))
        refuse(lambda: capture(root, export, tmp/'bad.zip'))
        assert not (tmp/'bad.zip').exists()
        print(json.dumps(dict(receipt, locked_refused=True, stale_refused=True, forged_trace_refused=True, unfinished_log_refused=True, inside_session_refused=True, altered_pcm_refused=True, overwrite_refused=True, extracted_rebuild_equal=True), indent=2))


if __name__ == '__main__':
    main()
