"""#831 / #843 score-only host intake. No native qualification or preset import."""
import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

PINS = {
    'windows-x64': (15369197038, '4f39527e691f73a0758ef068c426cf502327cf36f4349621eb381680dd4bf26c', 'e657a3dec31076bc938330a74d48b80de4056a0d6a1ebf1717f5da5e946cdd2d'),
    'linux-x86_64': (15367853489, 'fe90f7ea9bb000df050aa2bba0f67fdea21531a4bd55a844b830a55f3ad9afac', '605abb850c9a66114f8c4539abccdce65caed9e40d59d36b984a861095b48662'),
}
TRACKS = ('logos', 'articulum', 'polyphoneme', 'semantic-voices')
EDITIONS = ('Original', 'Performance')
FRAMES = 1536000
BLOCK = 256


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def translate(raw):
    require(len(raw) <= 65536, 'CSV exceeds bound')
    rows = csv.reader(io.StringIO(raw.decode('ascii'), newline=''))
    require(next(rows, None) == ['frame', 'on', 'channel', 'pitch', 'velocity', 'id'], 'CSV header')
    active, used, keys, events, source_ids = {}, set(), set(), [], []
    previous = -1
    for row in rows:
        require(len(events) < 4096 and len(row) == 6 and all(x.isascii() and x.isdecimal() and len(x) <= 10 for x in row), 'CSV row')
        frame, on, channel, pitch, velocity, note_id = map(int, row)
        require(previous <= frame < FRAMES and on in (0, 1) and 0 <= channel < 16 and 0 <= pitch < 128 and 0 < note_id < 2**31, 'event bounds/order')
        previous = frame
        key = (channel, pitch)
        if on:
            require(1 <= velocity <= 127 and note_id not in used and key not in keys, 'ambiguous/duplicate note on')
            active[note_id] = (key, frame)
            used.add(note_id)
            keys.add(key)
        else:
            require(velocity == 0 and note_id in active and active[note_id][0] == key and active[note_id][1] < frame, 'unmatched note off')
            del active[note_id]
            keys.remove(key)
        events.append(dict(frame=frame, type='note_on' if on else 'note_off', channel=channel + 1, note=pitch, velocity=velocity/127))
        source_ids.append(note_id)
    require(events and not active, 'empty score or hanging note')
    channels = sorted({e['channel'] for e in events})
    return {'stimuli': events, 'source_note_ids_not_transmitted_by_v1': source_ids,
            'channels': channels, 'non_block_aligned_events': sum(e['frame'] % BLOCK != 0 for e in events),
            'element': 'REPRESENTABLE_NOT_RUN',
            'bespoke': 'REPRESENTABLE_NOT_RUN' if channels == [1] else 'BLOCKED_CHANNEL_1_ONLY'}


def intake(path, platform):
    artifact, outer_sha, inner_sha = PINS[platform]
    require(path.stat().st_size <= 256*1024**2, 'outer archive exceeds bound')
    outer = path.read_bytes()
    require(sha(outer) == outer_sha, 'outer identity mismatch')
    name = 'MHAC-TTS-FOUR-M5-' + platform + '.zip'
    with zipfile.ZipFile(io.BytesIO(outer)) as z:
        require(z.namelist().count(name) == 1 and z.getinfo(name).file_size <= 256*1024**2, 'inner archive bounds/identity')
        inner = z.read(name)
    require(sha(inner) == inner_sha, 'inner identity mismatch')
    with zipfile.ZipFile(io.BytesIO(inner)) as z:
        def member(name, limit):
            require(z.namelist().count(name) == 1 and z.getinfo(name).file_size <= limit, 'member bounds/identity: '+name)
            return z.read(name)
        manifest = json.loads(member('COLLECTION-MANIFEST.json', 1024**2))
        def checked(name, limit=65536):
            data = member(name, limit)
            require(manifest[name] == {'bytes':len(data), 'sha256':sha(data)}, 'manifest mismatch: '+name)
            return data
        cases = {}
        for edition in EDITIONS:
            root = 'Composition/'+edition+'/'
            require(checked(root+'session-frames.txt').strip() == str(FRAMES).encode(), 'frame count mismatch')
            for track in TRACKS:
                member_name = root+track+'.csv'
                raw = checked(member_name)
                cases[edition+'/'+track] = {'source_path':member_name, 'source_sha256':sha(raw), **translate(raw)}
        return {'artifact_id':artifact, 'outer_sha256':outer_sha, 'inner_sha256':inner_sha, 'cases':cases}


def main():
    require(len(sys.argv)==4, 'usage: score_bridge.py WINDOWS.zip LINUX.zip NEW_RECEIPT.json')
    win, lin = (intake(Path(p), platform) for p, platform in zip(sys.argv[1:3], PINS))
    require(win['cases'] == lin['cases'], 'platform score divergence')
    result = {'source_sha':'778439ddcfbf705eace8576f409e25dadacf6c41', 'run_id':46398346821,
              'host_contract_sha':'eede8729672257721f853ef5367372ec1e6e0cbe',
              'sample_rate':48000, 'block_size':BLOCK, 'frame_count':FRAMES,
              'qualification':'NOT_RUN', 'preset_import':'BLOCKED_NOT_IMPLEMENTED_IN_V1',
              'source_note_identity':'CSV note IDs validated but v1 does not transmit VST3 note IDs',
              'inputs':{k:{a:b for a,b in v.items() if a!='cases'} for k,v in zip(PINS,(win,lin))}, 'cases':win['cases']}
    with Path(sys.argv[3]).open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')


if __name__ == '__main__':
    main()
