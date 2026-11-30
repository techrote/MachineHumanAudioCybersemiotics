"""Offline, gain-only audition companion for a pinned MHAC cumulative ZIP.

No plug-in loading, installation, source qualification or listening verdict.
"""
import argparse
import array
import hashlib
import html
import io
import json
import pathlib
import re
import sys
import wave
import zipfile

ROOT = 'MHAC-VST3/'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def attenuate(raw):
    with wave.open(io.BytesIO(raw), 'rb') as reader:
        frames = reader.getnframes()
        require(reader.getparams()[:3] == (2, 2, 48000), 'expected stereo PCM16/48kHz')
        require(0 < frames <= 48000 * 120, 'invalid clip duration')
        pcm = reader.readframes(frames)
        require(len(pcm) == frames * 4, 'truncated PCM')
    values = array.array('h'); values.frombytes(pcm)
    if sys.byteorder != 'little':
        values.byteswap()
    before = max(map(abs, values))
    # Divide every sample by four, round toward zero; identical gain for all clips.
    for i, value in enumerate(values):
        values[i] = (abs(value) // 4) * (-1 if value < 0 else 1)
    after = max(map(abs, values))
    require(after <= 8192, 'preview ceiling')
    if sys.byteorder != 'little':
        values.byteswap()
    out = io.BytesIO()
    with wave.open(out, 'wb') as writer:
        writer.setparams((2, 2, 48000, frames, 'NONE', 'not compressed'))
        writer.writeframes(values.tobytes())
    return out.getvalue(), frames, before, after


def build(package, expected_sha, source, out):
    require(re.fullmatch(r'[0-9a-f]{64}', expected_sha), 'invalid archive digest')
    require(re.fullmatch(r'[0-9a-f]{40}', source), 'invalid source SHA')
    require(not out.exists(), 'output already exists')
    raw = package.read_bytes()
    require(digest(raw) == expected_sha, 'archive digest mismatch')
    clips, plugins = [], []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(n.casefold() for n in names)), 'duplicate archive path')
        catalogue = json.loads(z.read(ROOT + 'Catalogue/catalogue.json'))
        require(catalogue['source'] == source, 'catalogue source mismatch')
        bundles = set()
        for p in catalogue['plugins']:
            b = p['bundle']
            require(p['source'] == source and b not in bundles, 'plugin source/identity mismatch')
            bundles.add(b)
            plugins.append({'bundle': b, 'name': p['name'], 'kind': p['kind'], 'version': p['version']})
        selected = sorted(n for n in names if n.startswith((ROOT+'Audio/', ROOT+'Sessions/Stems/')) and n.endswith('.wav'))
        require(selected and len(selected) <= 512, 'audio population')
        require(sum(z.getinfo(n).file_size for n in selected) <= 256*1024*1024, 'audio size budget')
        for n in selected:
            parts = pathlib.PurePosixPath(n).parts
            require('..' not in parts and '\\' not in n, 'invalid audio member')
            if n.startswith(ROOT+'Audio/'):
                require(len(parts) >= 5 and parts[3] in bundles, 'unknown audio bundle')
                group = parts[3]
            else:
                require(len(parts) == 5, 'unknown session layout')
                group = 'Session: '+parts[3]
            original = z.read(n)
            preview, frames, before, after = attenuate(original)
            path = f'clips/{len(clips)+1:03d}.wav'
            clips.append(({'original': n, 'group': group, 'preview': path, 'frames': frames,
                           'original_sha256': digest(original), 'preview_sha256': digest(preview),
                           'original_peak_pcm16': before, 'preview_peak_pcm16': after}, preview))
    out.mkdir(parents=True, exist_ok=False)
    (out/'clips').mkdir()
    for row, preview in clips:
        (out/row['preview']).write_bytes(preview)
    receipt = {'source': source, 'archive_sha256': expected_sha, 'scope': 'offline derivative audition only; no native or listening qualification',
               'gain': 0.25, 'rounding': 'toward zero', 'plugins': plugins, 'clips': [r for r,_ in clips]}
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n', encoding='utf-8')
    esc = html.escape
    page = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>MHAC audition companion</title><style>body{font:16px system-ui;max-width:960px;margin:2rem auto;padding:0 1rem;color:#18222b;background:#fafafa}article{border-top:1px solid #ccc;padding:1rem 0}audio{display:block;width:min(100%,420px);margin:.5rem 0}small{overflow-wrap:anywhere}li{margin:.4rem 0}</style>',
            '<h1>MHAC offline audition</h1><p>All previews use identical quarter-amplitude gain (approximately −12 dB), not normalization. Start at low monitor volume. These are historical rendered files, not live plug-in tests. Original package and evidence remain unchanged.</p>',
            f'<p>Source: <code>{esc(source)}</code><br>Archive SHA-256: <small>{esc(expected_sha)}</small></p>',
            '<p>Open a single clip at a time. Compare dry/wet or named preset pairs without changing monitor gain. Record host, version, sample rate, buffer size, and any subjective comments separately. For live tests use a disposable session, not an existing project. Stopped-save compatibility and physical acceptance remain separate.</p><h2>Plugin inventory</h2><ul>']
    for p in plugins:
        count = sum(r['group']==p['bundle'] for r,_ in clips)
        page.append(f"<li>{esc(p['name'])} {esc(p['version'])} ({esc(p['kind'])}) — {count} standalone clips" + ('; use live audition or available session stems' if not count else '')+'</li>')
    page.append('</ul><h2>Audio comparisons</h2>')
    for group in sorted({r['group'] for r,_ in clips}):
        page.append(f'<article><h3>{esc(group)}</h3>')
        for r,_ in clips:
            if r['group'] != group:
                continue
            page.append(f"<div>{esc(r['original'][len(ROOT):])} ({r['frames']/48000:.2f} s)<audio controls preload=\"none\" src=\"{r['preview']}\"></audio></div>")
        page.append('</article>')
    page.append('<p><a href="receipt.json">Source and derivative hashes</a></p><script>document.addEventListener("play",e=>{if(e.target.tagName==="AUDIO")document.querySelectorAll("audio").forEach(a=>{if(a!==e.target)a.pause()})},true)</script></html>')
    (out/'index.html').write_text('\n'.join(page), encoding='utf-8')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=pathlib.Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--out', required=True, type=pathlib.Path)
    args = parser.parse_args()
    receipt = build(args.package, args.sha256, args.source, args.out)
    print(f"Prepared {len(receipt['clips'])} offline clips; no plug-in execution")


if __name__ == '__main__':
    main()
