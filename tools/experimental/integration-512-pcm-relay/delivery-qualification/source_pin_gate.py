"""Check all 59 pinned source placements, not just top-level entry points.
The manifest digest is frozen to the previously delivered source-only handoff.
This is an integrity gate, not a signature or proof of reviewer independence.
"""
import hashlib
import re
from collections import Counter
from pathlib import Path

MANIFEST_SHA256 = '9af06ab265137b8ad05101717c68698aed17a7551e9c49671680475ba1d273a7'
COUNTS = {'Integration v79': 49, 'Interaction 072': 10}
FOLDERS = {'integration-512-pcm-relay', 'interaction-456-situated-relay'}


def verify_sources(manifest, integration, interaction):
    raw = Path(manifest).read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError('source pin manifest digest mismatch')
    labs = {'Integration v79': Path(integration), 'Interaction 072': Path(interaction)}
    result = {}
    counts = Counter()
    for line in raw.decode('utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        lab, revision, folder, name, expected = line.split('\t')
        key = f'{lab}/{name}'
        if (lab not in labs or folder not in FOLDERS or key in result
                or not re.fullmatch(r'[A-Za-z0-9_-]+\.(cjs|html)', name)
                or not all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (revision, expected))):
            raise ValueError(f'invalid source pin: {line}')
        file = labs[lab] / name
        if not file.is_file():
            raise ValueError(f'missing pinned source: {key}')
        data = file.read_bytes()
        actual = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
        if actual != expected:
            raise ValueError(f'pin mismatch: {key}; expected {expected}; actual {actual}')
        result[key] = {'revision': revision, 'git_blob': actual,
                       'sha256': hashlib.sha256(data).hexdigest()}
        counts[lab] += 1
    if dict(counts) != COUNTS:
        raise ValueError(f'incomplete source placements: {dict(counts)}')
    return {'manifest_sha256': MANIFEST_SHA256, 'counts': dict(counts), 'files': result}
