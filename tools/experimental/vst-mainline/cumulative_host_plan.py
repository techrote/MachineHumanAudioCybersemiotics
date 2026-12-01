"""Select the exact staged host matrix; no implicit population expansion."""
from verify_cumulative_host import CHAINS, verify


def plan(lock, catalogue, cumulative21=False):
    selected = [p for p in lock['plugins'] if cumulative21 or p['origin']=='corrected17']
    expected = {p['bundle']: p['classes'] for p in selected}
    rows = catalogue['plugins']
    actual = {p['bundle']: p['classes'] for p in rows}
    count = 21 if cumulative21 else 17
    if len(selected)!=count or len(expected)!=count or len(rows)!=count or actual!=expected:
        raise ValueError('host population/class identity mismatch')
    if len({n.casefold() for n in actual})!=count:
        raise ValueError('host bundle collision')
    routes = [(name, instruments, effects) for name,(instruments,effects) in CHAINS.items()
              if cumulative21 or not name.startswith('tts-')]
    kinds = {p['bundle'][:-5]:p['kind'] for p in rows}
    if any(kinds.get(n)!='Instruments' for _,inst,_ in routes for n in inst):
        raise ValueError('chain instrument category mismatch')
    if any(kinds.get(n)!='Effects' for _,_,fx in routes for n in fx):
        raise ValueError('chain effect category mismatch')
    return routes


def admit_completed(lock, catalogue, report, cumulative21=False):
    if cumulative21:
        return verify(lock, catalogue, report, catalogue['source'])
    return None
