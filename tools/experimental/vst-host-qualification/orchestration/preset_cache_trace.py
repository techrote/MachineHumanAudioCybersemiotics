"""Admission of the single Hinge Hocket native cache-repair trace; not host execution."""
import math
import re
from pathlib import Path

STAGES = ('before', 'after-load', 'after-reset')
EXPECTED = {2300: .75, 2301: 0., 2302: 0., 2303: 0.}
SYNC = re.compile(r'MHAC_PRESET_SYNC stage=(\S+) controller=([01])')
PARAM = re.compile(r'MHAC_PRESET_PARAM stage=(\S+) id=(\d+) controller=(\S+) cache=(\S+)')
LOAD = re.compile(r'MHAC_PRESET_LOAD result=([01])')


def verify_trace(text, phase):
    def need(ok, why):
        if not ok:
            raise ValueError('preset cache trace: ' + why)

    need(phase in ('save', 'restore'), 'unknown phase')
    lines = [x.strip() for x in text.splitlines() if x.startswith('MHAC_PRESET_')]
    if phase == 'restore':
        need(not lines, 'fresh restore invoked preset loader')
        return {'status': 'PASS', 'phase': phase, 'loader_calls': 0}
    observations = {}
    cursor = 0
    for stage in STAGES:
        if stage == 'after-load':
            need(cursor < len(lines) and LOAD.fullmatch(lines[cursor]) is not None
                 and lines[cursor] == 'MHAC_PRESET_LOAD result=1', 'one successful load required')
            cursor += 1
        need(cursor < len(lines) and SYNC.fullmatch(lines[cursor]) is not None
             and lines[cursor] == f'MHAC_PRESET_SYNC stage={stage} controller=1', 'missing live controller at ' + stage)
        cursor += 1
        values = {}
        for _ in EXPECTED:
            m = PARAM.fullmatch(lines[cursor]) if cursor < len(lines) else None
            need(m is not None and m[1] == stage, 'missing parameter observation at ' + stage)
            pid = int(m[2]); ctrl, cache = float(m[3]), float(m[4])
            need(pid in EXPECTED and pid not in values and math.isfinite(ctrl) and math.isfinite(cache)
                 and 0 <= ctrl <= 1 and 0 <= cache <= 1, 'invalid or duplicate parameter')
            values[pid] = (ctrl, cache)
            cursor += 1
        observations[stage] = values
    need(cursor == len(lines), 'duplicate loader or unexpected observation')
    close = lambda a, b: abs(a-b) <= 1e-6
    for pid, expected in EXPECTED.items():
        before = .8 if pid == 2300 else expected
        need(all(close(v, before) for v in observations['before'][pid]), 'unexpected baseline')
        need(close(observations['after-load'][pid][0], expected)
             and close(observations['after-load'][pid][1], before), 'controller/cache hypothesis not observed')
        need(all(close(v, expected) for v in observations['after-reset'][pid]), 'cache reset did not preserve controller and repair cache')
    return {'status': 'PASS', 'phase': phase, 'loader_calls': 1, 'observations': observations}


def verify_file(path, phase):
    return verify_trace(Path(path).read_text(encoding='utf-8', errors='replace'), phase)
