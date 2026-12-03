"""Fail-closed adjudication of the pinned r14 Windows Element native-input phase."""
import hashlib
import re
import struct
from pathlib import Path
from win_trace import verify_trace

CASE = 'r14-polyphoneme-windows-x64-element-native-input-48k-256'
PE = 'b46b2d3b2f904043851bd1a83c341026491ff92d0f0017634c508b04d0445201'
UI = '93bc076b2a48738c275bae1384ef10779ce32243ae5bb844255d52db008fd6e1'
CID = '83E0A7C1F9B54D62A149EC7D40A3D8B6'


def need(ok, message):
    if not ok:
        raise ValueError('native editor: ' + message)


def verify_native_editor(report, case, phase, directory):
    """Read phase-local bytes, never trust the adapter's OBSERVED flag alone."""
    directory = Path(directory)
    need(case.get('case_id') == CASE and case.get('platform') == 'windows-x64' and
         case.get('exercise_editor') is True and 'editor' in case['required_checks'] and
         case['payload'].get(case['module_binary']) == PE and
         case['payload'].get('Contents/Resources/polyphoneme.uidesc') == UI and
         case['plugin']['class_id'] == CID, 'unexpected fixture/payload')
    need(phase in ('save', 'restore') and directory.name == phase and
         report.get('case_id') == CASE and report.get('invocation_id') == case['invocation_id'] and
         report.get('host') == 'element' and report.get('phase') == phase and
         report.get('status') == 'PASS' and report.get('completion_state') == 'COMPLETE' and
         report.get('editor_observation_phase') == 'after_core_state_and_audio_observations' and
         report['editor'].get('custom') is True and report['editor'].get('wrapper_showing') is True,
         'phase/report binding or native completion absent')
    witness = report['native_authored_input']
    need(witness.get('status') == 'OBSERVED', 'adapter did not complete actual interaction')
    digests = {}
    def read(name, maximum):
        p = directory / name
        need(p.is_file() and not p.is_symlink() and 0 < p.stat().st_size <= maximum, 'missing/invalid ' + name)
        data = p.read_bytes()
        digests[name] = hashlib.sha256(data).hexdigest()
        return data
    components, pixels, generations = [], [], []
    for tag in ('before', 'edited', 'undone'):
        data = read('native-' + tag + '.vstpreset', 1024*1024)
        need(len(data) >= 56 and data[:8] == b'VST3\x01\x00\x00\x00' and data[8:40] == CID.encode(), 'preset header')
        offset = struct.unpack_from('<Q', data, 40)[0]
        need(48 <= offset <= len(data)-8 and data[offset:offset+4] == b'List', 'preset list')
        count = struct.unpack_from('<I', data, offset+4)[0]
        need(1 <= count <= 16 and offset+8+20*count == len(data), 'preset list bounds')
        chunks = {}
        for i in range(count):
            kind, start, length = struct.unpack_from('<4sQQ', data, offset+8+20*i)
            need(kind not in chunks and 48 <= start <= offset and length <= offset-start, 'preset chunk extent/duplicate')
            chunks[kind] = data[start:start+length]
        comp = chunks.get(b'Comp', b'')
        need(len(comp) >= 49 and comp[:4] == b'FV01' and comp[40:44] == b'PP01' and
             struct.unpack_from('<I', comp, 4)[0] == len(comp)-8, 'component wire')
        generations.append(struct.unpack_from('<I', comp, 44)[0])
        components.append(comp)
        image = read('native-' + tag + '.ppm', 3*1040*745+128)
        header = b'P6\n1040 745\n255\n'
        need(image.startswith(header) and len(image) == len(header)+3*1040*745, 'native pixel format')
        rgb = image[len(header):]
        need(any(rgb[i:i+3] != rgb[:3] for i in range(3,len(rgb),3)), 'uniform native pixels')
        pixels.append(rgb)
    before, edited, undone = components
    strip = lambda c: c[:44]+c[48:]
    need(generations == [generations[0]+i for i in range(3)] and
         generations == [witness.get(t+'_generation') for t in ('before','edited','undone')], 'generation progression')
    need(strip(before) != strip(edited) and before[8:40] == edited[8:40] and strip(before) == strip(undone), 'edit/undo/parameter fidelity')
    need(pixels[0] != pixels[1] and pixels[1] != pixels[2], 'native pixels did not change')
    log = read('process.log', 4*1024*1024).decode('utf-8', errors='replace')
    calls = verify_trace(log, witness)
    return {'status':'PASS','case_id':CASE,'invocation_id':case['invocation_id'],'phase':phase,
            'generations':generations,'interface_calls':calls,'sha256':digests,
            'scope':'Instrumented Windows Element native POLYPHONEME attachment, native window-message interaction and teardown only; not physical input'}
