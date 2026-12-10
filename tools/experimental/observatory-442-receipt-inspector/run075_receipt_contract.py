"""Additional Run075 receipt checks. No PCM or human qualification is implied."""
from collections import Counter, defaultdict
from itertools import product
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_contract(rows, groups, *, conditions, policies, unpack, valid):
    """Conjoin with the original replay; do not use as a replacement."""
    expected_keys = set(product(range(108), conditions, policies))
    keys = [(r['fixture'], r['condition'], r['policy']) for r in rows]
    require(len(keys) == len(expected_keys) and set(keys) == expected_keys,
            'incomplete or duplicate fixture-condition-policy population')
    grouped = defaultdict(list)
    matched = {}
    for r in rows:
        i, c, p = r['fixture'], r['condition'], r['policy']
        require(type(i) is int, 'non-integer fixture')
        require(r['expected'] == (None if c == 'absent' else i), 'expected rank contradicts fixture')
        require(len(r['initial']) == 7, 'initial body length')
        require(isinstance(r['initial_sha'], str) and re.fullmatch('[0-9a-f]{64}', r['initial_sha']), 'invalid initial digest syntax')
        require(isinstance(r['header']['pcm_sha256'], str) and re.fullmatch('[0-9a-f]{64}', r['header']['pcm_sha256']), 'invalid header digest syntax')
        identity = (r['initial_sha'], r['initial'], r['header'])
        require(matched.setdefault((i,c), identity) == identity,
                'cross-policy initial observations or header metadata disagree')
        grouped[c,p].append(r)
        parts = r['parts']
        if p.startswith('rank'):
            require(r['timeouts'] == r['body_count'] == 0, 'rank-only counters not zero')
            continue
        x = list(r['initial']); count = 0; h = unpack(r['header']['observed'])
        eligible = h is not None and h[0] == i and h[1] < 108
        g = valid(x, h[1]) if eligible else None
        stopped_on_invalid = False
        for part in parts:
            require(eligible and g is None and count < 2 and not (p == 'abort' and stopped_on_invalid), 'request after termination')
            mask = (sum(1 << k for k,v in enumerate(x) if v is None) if count == 0 else 127) or 127
            require(part['mask'] == mask, 'request mask contradicts current observations')
            if 'body' not in part:
                stopped_on_invalid = True
                continue
            ids = [k for k in range(7) if mask >> k & 1]
            observed = part['body']['observed']
            require(len(observed) == len(ids), 'reply body length contradicts request')
            count += 1
            stopped_on_invalid = unpack(part['reply']['observed']) != [i,mask]
            if not stopped_on_invalid:
                for k,v in zip(ids,observed):
                    x[k] = v
                g = valid(x,h[1])
        if eligible and g is None:
            cap = 3 if p == 'retry' else 2
            require(count == 2 or len(parts) == cap or (p == 'abort' and stopped_on_invalid),
                    'eligible decision terminated prematurely')
    actual = {}
    for g in groups:
        k = (g['condition'], g['policy'])
        require(k not in actual, 'duplicate aggregate')
        actual[k] = g
    require(set(actual) == set(grouped), 'incomplete or unexpected aggregate population')
    for k, rr in grouped.items():
        counts = Counter(r['status'] for r in rr)
        expected = dict(condition=k[0], policy=k[1], **{s:counts[s] for s in ('correct','wrong','withheld')},
                        ms=sum(r['ms'] for r in rr), timeouts=sum(r['timeouts'] for r in rr),
                        bodies=sum(r['body_count'] for r in rr))
        require(actual[k] == expected, 'aggregate recount mismatch: '+str(k))
