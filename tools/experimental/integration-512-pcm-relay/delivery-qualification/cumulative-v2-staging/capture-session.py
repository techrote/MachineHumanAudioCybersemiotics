"""Refs #456/#512. Package a closed schema-71 session for offline replay."""
import argparse
import hashlib
import json
import pathlib
import runpy
import zipfile

P = pathlib.Path
R = runpy.run_path(str(P(__file__).with_name('scenario-replay.py')))
D = R['D']
BASE = '53d71ae4c96ca6e5edc86cd4244718a21154fe26'


def read_closed(root, export):
    root, export = P(root), P(export)
    log = root / 'dialogue.json'
    D.require(log.is_file() and not log.is_symlink() and not (root / 'dialogue.json.tmp').exists(), 'missing or unfinished persisted trace')
    D.require(log.stat().st_size <= 4_000_000, 'persisted trace too large')
    raw = log.read_bytes()
    state, recordings, digest = D.read_session(export, root)
    D.require(D.paired.same(D.paired.strict_json(raw), state['trace']), 'export differs from closed persisted trace')
    return raw, state, recordings, digest


def capture(root, export, output, plan=None, label='Owner capture'):
    root, export, output = map(P, (root, export, output))
    plan = P(plan) if plan is not None else None
    D.require(not output.exists() and not output.is_symlink(), 'output already exists')
    D.require(not output.resolve().is_relative_to(root.resolve()), 'output must be outside the session')
    raw, state, recordings, digest = read_closed(root, export)
    model = R['session'](label, export, root, plan)
    payload = {'export.json': export.read_bytes(), 'replay.html': R['render']([model]).encode('utf-8')}
    D.require(D.paired.digest(payload['export.json']) == digest == model['digest'], 'export changed during capture')
    if plan is not None:
        payload['plan.json'] = plan.read_bytes()
        D.require(D.paired.digest(payload['plan.json']) == model['planHash'], 'plan changed during capture')
    for (n, kind), (data, _) in recordings.items():
        D.require(D.paired.digest(data) == model['rows'][n-1]['tracks'][kind]['sha256'], 'recording changed during capture')
        payload[f'{n:02d}-{kind}.wav'] = data
    again, _, _, _ = read_closed(root, export)
    D.require(raw == again, 'persisted trace changed during capture')
    receipt = {'schema': 'mhac-closed-capture-1', 'replay_base': BASE, 'actions': len(state['trace']),
               'recordings': len(recordings), 'charged_samples': sum(t['wireSamples'] for t in state['trace']),
               'claim': 'Supplied-byte replay capture; not authentication or complete persistence qualification.'}
    payload['capture.json'] = (json.dumps(receipt, indent=2) + '\n').encode()
    payload['SHA256SUMS'] = ''.join(f'{hashlib.sha256(b).hexdigest()}  {name}\n' for name, b in sorted(payload.items())).encode()
    # Exclusive creation prevents overwriting any prior capture. Remove only our own failed output.
    with output.open('xb') as f:
        try:
            with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for name, b in sorted(payload.items()):
                    z.writestr(zipfile.ZipInfo(name), b, compress_type=zipfile.ZIP_DEFLATED)
        except BaseException:
            f.close()
            output.unlink()
            raise
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('session', 'export', 'output'):
        p.add_argument(name, type=P)
    p.add_argument('--plan', type=P)
    p.add_argument('--label', default='Owner capture')
    a = p.parse_args()
    print(json.dumps(capture(a.session, a.export, a.output, a.plan, a.label), indent=2))
