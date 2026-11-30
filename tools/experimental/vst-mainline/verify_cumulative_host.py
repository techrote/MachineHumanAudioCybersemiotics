"""Admission gate for the staged 21-plugin host receipt; not a host runner."""
import itertools
import json
import math
import re
import sys
from pathlib import Path

RATES = (44100, 48000, 96000)
BLOCKS = (127, 1024)
CHAINS = {
    'golden-freeze-receipt': (['MHACGoldenReceipt'], ['MHACFreezeSocket', 'MHACReceiptFold']),
    'orbit-counterfactual': (['MHACOrbitLantern'], ['MHACCounterfactualResonator']),
    'winters-afterimage-memory': (['MHACThreeWinters', 'MHACAfterimage'], ['MHACHarmonicMemoryBank']),
    'offcut-erasure-xl': (['MHACOffcutLoom'], ['MHACErasureLoom', 'MHACErasureLoomXL']),
    'guest-clock-shuttle': (['MHACGuestOrgan'], ['MHACClockFold', 'MHACPalimpsestShuttle']),
    'guest-axis': (['MHACGuestOrgan'], ['MHACAxisMemory']),
    'tts-logos-articulum': (['MHACLogos', 'MHACArticulum'], ['MHACFreezeSocket']),
    'tts-polyphoneme-semantic': (['MHACPolyphoneme', 'MHACSemanticVoices'], ['MHACAxisMemory']),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def number(x, lo, hi):
    return type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi


def verify(lock, catalogue, report, source):
    need(re.fullmatch(r'[0-9a-f]{40}', source), 'invalid exact source')
    need(catalogue['source'] == report['source'] == source, 'source mismatch')
    need(report['status'] == 'pass' and report['failures'] == [], 'host failure')
    pinned = {p['bundle']: p['classes'] for p in lock['plugins']}
    rows = catalogue['plugins']
    need(len(lock['plugins']) == len(pinned) == len(rows) == 21, 'catalogue count')
    need(len({p['bundle'].casefold() for p in rows}) == 21, 'bundle collision')
    need({p['bundle']: p['classes'] for p in rows} == pinned, 'class identity mismatch')
    need(len({c for p in rows for c in p['classes'].values()}) == 42, 'class collision')
    hashes = {}
    for p in rows:
        need(p['bundle'].endswith('.vst3') and p['source'] == source, 'module source mismatch')
        need(re.fullmatch(r'[0-9a-f]{64}', p['binary_sha256']), 'invalid binary hash')
        hashes[p['bundle'][:-5]] = p['binary_sha256']
    expected = set(itertools.product(hashes, RATES, BLOCKS))
    seen = set()
    for case in report['modules']:
        key = (case['bundle'], case['rate'], case['block'])
        need(key in expected and key not in seen, 'unexpected or duplicate host case')
        seen.add(key)
        need(case['status'] == 'pass' and case['binary_sha256'] == hashes[key[0]], 'host case/hash mismatch')
        need(number(case['peak'], 1e-7, 8) and case['peak'] > 1e-7, 'invalid peak')
        need(number(case['matched_restore_max_error'], 0, 2e-5), 'restore error')
        need(number(case['default_vs_restored_max_error'], 0, 16), 'invalid default error')
        need(number(case['offline_seconds'], 0, sys.float_info.max), 'invalid duration')
        if key[2] == 1024:
            need(number(case.get('partition_max_error'), 0, 2e-4), 'partition error or absent')
    need(seen == expected and len(seen) == 126, 'incomplete host matrix')
    seen = set()
    for chain in report['chains']:
        name = chain['name']
        need(name in CHAINS and name not in seen, 'unexpected or duplicate chain')
        seen.add(name)
        need((chain['instruments'], chain['effects']) == CHAINS[name], 'incorrect chain routing')
        need(chain['rate'] == 48000 and chain['frames'] == 144000, 'chain timing')
        for k in ('input_peak', 'output_peak'):
            need(number(chain[k], 1e-7, 0.220001) and chain[k] > 1e-7, 'chain peak')
    need(seen == set(CHAINS), 'incomplete chain matrix')
    return {'source': source, 'modules': 126, 'chains': len(CHAINS), 'status': 'pass',
            'scope': 'receipt admission only; SDK, native execution and formal acceptance separate'}


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('usage: verify_cumulative_host.py LOCK CATALOGUE HOST_REPORT EXACT_SHA')
    print(json.dumps(verify(*(json.loads(Path(p).read_text(encoding='utf-8')) for p in sys.argv[1:4]), sys.argv[4]), indent=2))
