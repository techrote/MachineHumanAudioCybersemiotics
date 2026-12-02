"""Strict cumulative source-profile boundary; historical fixtures are not delivery."""
import re

HISTORICAL_SOURCE = '6e7bf403add872b51a75ddbc76f0e8d6daddd006'
HISTORICAL_TREE = '9942b7450525c7628fe839b966eb280ea43cf84b'
HISTORICAL_SECOND = '83a819dfc8ca2d327e703891f92868f62ac21fd8'
FRESH_SECOND = '068ed2392e6ccbc96f0822b6e54e545901ab302c'
FIRST = '1227465e2a609e894d30d22270a6d0f358366898'


def expected_source(source, tree, *, historical_fixture=False):
    if not all(isinstance(x, str) and re.fullmatch('[0-9a-f]{40}', x) for x in (source, tree)):
        raise ValueError('expected identity')
    old = (source, tree) == (HISTORICAL_SOURCE, HISTORICAL_TREE)
    if historical_fixture != old or (not historical_fixture and (source == HISTORICAL_SOURCE or tree == HISTORICAL_TREE)):
        raise ValueError('fresh source / historical fixture identity')
    return {'source': source, 'tree': tree, 'waves': {
        'first': {'path': 'tools/experimental/tts-foundry/vst-tts-foundry-001', 'tree': FIRST},
        'second': {'path': 'tools/experimental/tts-foundry/vst-tts-foundry-003',
                   'tree': HISTORICAL_SECOND if historical_fixture else FRESH_SECOND},
    }}


def verify_source_receipts(started, done, source, tree, *, historical_fixture=False):
    expected = expected_source(source, tree, historical_fixture=historical_fixture)
    if started != expected or not all(done.get(k) == v for k, v in expected.items()) or done.get('mode') != 'vst3' or done.get('status') != 'PASS':
        raise ValueError('fresh source suite identity')


def verify_runtime_controls(lines, first):
    marker = f'FOUNDRY_RUNTIME_CONTROLS_PASS {first} actual gain/flush/seek/invalid tuning'
    continuity = f'WORKSHOP_M5_CONTINUITY_PASS {first} sample-offset retrigger; active restore then automation'
    selected = [line for line in lines if line.startswith(('FOUNDRY_RUNTIME_CONTROLS_PASS', 'WORKSHOP_M5_CONTINUITY_PASS'))]
    if selected != [marker, continuity] * 2:
        raise ValueError('second-wave runtime controls receipt')


def verify_expressive_controls(lines, first):
    tuning = f'FOUNDRY_NOTE_TUNING_PASS {first} actual cents/offset/held-note/saturation/state'
    pressure = f'FOUNDRY_POLY_PRESSURE_PASS {first} actual offset/ramp/identity/state'
    selected = [line for line in lines if line.startswith(('FOUNDRY_NOTE_TUNING_PASS', 'FOUNDRY_POLY_PRESSURE_PASS'))]
    if selected != [tuning, pressure] * 2:
        raise ValueError('second-wave expressive controls receipt')
