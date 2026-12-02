"""Exact #843 M5 Linux Element standard preset import witness (not editor acceptance)."""
import hashlib
import struct
from pathlib import Path

CASE = 'm5-polyphoneme-linux-element-hinge-hocket-preset'
CID = '83E0A7C1F9B54D62A149EC7D40A3D8B6'
ELF = 'fdab3cd68a5a7719ee4fff28e7989adda36fcb5d970406ed191b8364b005e919'
PIN = {'path': 'Presets/polyphoneme/hinge-hocket.vstpreset',
       'sha256': 'a7344d37eff577baae7bd4c7dc7989b478597fa670e81498deea8d118b485f04',
       'component_sha256': 'be9ad75195fba481e2ca4c8fbcc8d7c01537ffbff79f0acc7b912b01e55875de'}


def need(ok, message):
    if not ok:
        raise ValueError('authored preset: ' + message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and 56 <= path.stat().st_size <= 1024*1024,
         'missing or unbounded specimen: ' + path.name)
    return path.read_bytes()


def component(data):
    need(len(data) >= 56 and data[:8] == b'VST3\x01\x00\x00\x00' and data[8:40] == CID.encode(), 'VST3 header/CID')
    offset = struct.unpack_from('<Q', data, 40)[0]
    need(48 <= offset <= len(data)-8 and data[offset:offset+4] == b'List', 'list extent')
    count = struct.unpack_from('<I', data, offset+4)[0]
    need(1 <= count <= 16 and offset+8+20*count == len(data), 'list count')
    chunks, spans = {}, []
    for i in range(count):
        kind, start, length = struct.unpack_from('<4sQQ', data, offset+8+20*i)
        need(kind not in chunks and 48 <= start <= offset and length <= offset-start, 'chunk extent/duplicate')
        chunks[kind] = data[start:start+length]
        spans.append((start, start+length))
    spans.sort()
    need(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), 'overlapping chunks')
    c = chunks.get(b'Comp', b'')
    need(len(c) >= 49 and c[:4] == b'FV01' and c[40:44] == b'PP01' and
         struct.unpack_from('<I', c, 4)[0] == len(c)-8, 'component wire')
    return c


def semantic(c):
    # The authored edit generation is a lifetime counter, not the authored score.
    return c[:44] + c[48:]


def requested(case, host):
    if case.get('case_id') != CASE:
        need('authored_preset' not in case and 'authored_preset_path' not in case, 'unexpected preset field')
        return False
    a = case['artifact']
    need(host == 'element' and case['platform'] == 'linux-x86_64' and case.get('authored_preset') == PIN and
         'authored_preset_path' not in case and case['plugin']['class_id'] == CID and
         case['payload'].get(case['module_binary']) == ELF and
         case['source']['sha'] == '778439ddcfbf705eace8576f409e25dadacf6c41' and
         case['source']['tree'] == 'b4766f333aaff29142416993b5bd894c4e8a8554' and
         a['id'] == 15367853489 and a['run_id'] == 46398346821 and
         a['sha256'] == 'fe90f7ea9bb000df050aa2bba0f67fdea21531a4bd55a844b830a55f3ad9afac' and
         a['inner_archive']['sha256'] == '605abb850c9a66114f8c4539abccdce65caed9e40d59d36b984a861095b48662' and
         case['parameters'] == [{'id': str(2300+i), 'value': v} for i,v in enumerate((0.75,0,0,0))] and
         case['state_setup'] == 'one_silent_processing_block_with_native_initial_midi' and
         case['exercise_editor'] is False and 'editor' not in case['required_checks'], 'unapproved fixture or pins')
    return True


def source_component(path):
    raw = read(path)
    need(digest(raw) == PIN['sha256'], 'input preset hash')
    comp = component(raw)
    need(digest(comp) == PIN['component_sha256'], 'input component hash')
    return comp


def verify_phase(case, phase, directory, path, report):
    directory = Path(directory)
    need(case['case_id'] == CASE and phase in ('save','restore') and directory.name == phase and
         report.get('case_id') == CASE and report.get('invocation_id') == case['invocation_id'] and
         report.get('phase') == phase and report.get('host') == 'element' and report.get('status') == 'PASS' and
         report.get('completion_state') == 'COMPLETE', 'phase/report binding')
    witness = report['preset_import']
    need(witness.get('attempted') is (phase == 'save') and witness.get('pre_callback_count') == 0 and
         witness.get('post_callback_count') == 0, 'import phase/callback ordering')
    expected = source_component(path)
    names = ('preset-default.vstpreset','preset-imported.vstpreset','preset-before-session.vstpreset') if phase == 'save' else ('preset-restored.vstpreset',)
    raw = {name: read(directory / name) for name in names}
    c = {name: component(data) for name,data in raw.items()}
    if phase == 'save':
        need(witness.get('api_success') is True, 'native setPreset did not succeed')
        need(semantic(c[names[0]]) != semantic(expected), 'default already equals target')
        needed = names[1:]
    else:
        need('api_success' not in witness and not (directory / 'preset-imported.vstpreset').exists(), 'restore re-imported preset')
        needed = names
    need(all(semantic(c[name]) == semantic(expected) for name in needed), 'actual score or parameters differ from source component')
    return {'status':'PASS', 'phase':phase, 'invocation_id':case['invocation_id'], 'input_sha256':PIN['sha256'],
            'specimens':{name:digest(data) for name,data in raw.items()},
            'generations':{name:struct.unpack_from('<I',c[name],44)[0] for name in names},
            'scope':'standard VST3 preset import and native session continuity; not editor or stopped-save acceptance'}
