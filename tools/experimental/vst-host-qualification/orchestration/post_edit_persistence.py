"""Verify a native Element post-edit save and independent fresh-process restoration."""
import hashlib
import struct
from pathlib import Path

CID = b'83E0A7C1F9B54D62A149EC7D40A3D8B6'


def need(ok, message):
    if not ok:
        raise ValueError('post-edit persistence: ' + message)


def read(path, limit=1024*1024):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit,
         'missing/linked/oversized ' + path.name)
    return path.read_bytes()


def component(data):
    need(len(data) >= 56 and data[:8] == b'VST3\x01\x00\x00\x00' and data[8:40] == CID, 'preset header/CID')
    end = struct.unpack_from('<Q', data, 40)[0]
    need(48 <= end <= len(data)-8 and data[end:end+4] == b'List', 'preset list')
    count = struct.unpack_from('<I', data, end+4)[0]
    need(1 <= count <= 16 and end+8+20*count == len(data), 'preset list extent')
    chunks, ranges = {}, []
    for i in range(count):
        kind, start, size = struct.unpack_from('<4sQQ', data, end+8+20*i)
        need(kind not in chunks and 48 <= start <= end and size <= end-start, 'chunk extent/duplicate')
        if size:
            need(all(start+size <= a or start >= b for a,b in ranges), 'overlapping chunks')
            ranges.append((start,start+size))
        chunks[kind] = data[start:start+size]
    comp = chunks.get(b'Comp', b'')
    need(len(comp) >= 49 and comp[:4] == b'FV01' and comp[40:44] == b'PP01' and
         struct.unpack_from('<I', comp, 4)[0] == len(comp)-8, 'component framing')
    return comp


def verify_persistence(save_dir, restore_dir, capture, restoration, session_before, session_after):
    """Only called after native baseline, edit/undo, and third-process core checks pass."""
    need(isinstance(capture, dict) and capture.get('callbacks_before') == 376 and
         capture.get('callbacks_after') == 376 and capture.get('status') == 'OBSERVED', 'capture callback/status')
    need(isinstance(restoration, dict) and restoration.get('callbacks_before') == 0 and
         restoration.get('callbacks_ready') == 0 and restoration.get('callbacks_after_setup') == 1 and
         restoration.get('status') == 'OBSERVED', 'restore callback/status')
    need(len(session_before) == 64 and session_before == session_after, 'edited session bytes changed')
    save_dir, restore_dir = Path(save_dir), Path(restore_dir)
    paths = [save_dir/'native-before.vstpreset', save_dir/'native-edited.vstpreset',
             save_dir/'post-edit-saved.vstpreset', restore_dir/'restored-before.vstpreset',
             restore_dir/'restored-ready.vstpreset', restore_dir/'restored-after-setup.vstpreset']
    data = [read(path) for path in paths]
    before, edited, *observed = map(component, data)
    strip = lambda c: c[:44]+c[48:]
    gen = lambda c: struct.unpack_from('<I', c, 44)[0]
    need(gen(edited) == gen(before)+1 and strip(edited) != strip(before) and edited[8:40] == before[8:40],
         'source edit not exactly one authored generation with unrelated parameters unchanged')
    need(all(c == edited for c in observed), 'saved/restored component differs from actual edited state')
    return {'status': 'PASS', 'generation': gen(edited), 'session_sha256': session_before,
            'component_sha256': hashlib.sha256(edited).hexdigest(),
            'specimens_sha256': {p.name: hashlib.sha256(d).hexdigest() for p,d in zip(paths,data)},
            'scope': 'Instrumented Windows Element native edited .els, fresh component bytes before callbacks and after one declared setup callback; not stock/physical qualification or transient DSP continuation'}
