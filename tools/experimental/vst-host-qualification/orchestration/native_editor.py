"""Fail-closed adjudication of the pinned M5 Element native-input phase."""
import hashlib
import re
import struct
from pathlib import Path

CASE = 'm5-polyphoneme-linux-x86_64-element-native-input-48k-256'
ELF = 'fdab3cd68a5a7719ee4fff28e7989adda36fcb5d970406ed191b8364b005e919'
UI = '4340f45236d0d0013daf16338116f7979f4acf60dd7cedaf16efcdef98e40f91'
CID = '83E0A7C1F9B54D62A149EC7D40A3D8B6'


def need(ok, message):
    if not ok:
        raise ValueError('native editor: ' + message)


def verify_native_editor(report, case, phase, directory):
    """Read phase-local bytes, never trust the adapter's OBSERVED flag alone."""
    directory = Path(directory)
    need(case.get('case_id') == CASE and case.get('platform') == 'linux-x86_64' and
         case.get('exercise_editor') is True and 'editor' in case['required_checks'] and
         case['payload'].get(case['module_binary']) == ELF and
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
    live, seen, stack, calls, clicks = {}, {}, [], [], []
    view = loop = None
    attached = removed = geometry = False
    log = read('process.log', 4*1024*1024).decode('utf-8', errors='replace')
    for line in log.splitlines():
        m = re.fullmatch(r'\[(mhac-vst3-editor|mhac-vst3-dispatch|mhac-native-input)\] (.*)', line)
        if not m:
            continue
        group, message = m.groups()
        op, _, rest = message.partition(' ')
        fields = dict(re.findall(r'(\w+)=([^ ]+)', rest))
        if group == 'mhac-native-input':
            need(attached and not removed, 'input outside attached lifetime')
            if op == 'XTEST':
                need(geometry and fields.get('child') == str(witness['native_child']) and fields.get('released') == '1', 'wrong click target/release')
                clicks.append(fields.get('local'))
            else:
                fields = dict(re.findall(r'(\w+)=([^ ]+)', message))
                need(not geometry and fields.get('peer') == str(witness['native_peer']) and
                     fields.get('child') == str(witness['native_child']) and
                     fields.get('geometry') == f"{witness['root_x']},{witness['root_y']},1040,745", 'native geometry mismatch')
                geometry = True
            continue
        if op == 'attach.enter':
            continue
        name, sep, edge = op.partition('.')
        need(sep and edge in ('before','after'), 'unexpected trace event')
        if group == 'mhac-vst3-dispatch':
            h = fields.get('handler')
            need(attached and not removed and h in live and live[h][0] == name and
                 (name != 'event' or fields.get('fd') == live[h][1]), 'dispatch outside registered lifetime')
            if edge == 'before':
                stack.append((group,name,fields))
            else:
                need(bool(stack) and stack.pop() == (group,name,fields), 'unpaired dispatch')
                seen[h] += 1
            continue
        if edge == 'before':
            stack.append((group,name,fields))
            continue
        need(bool(stack), 'unpaired interface return')
        g,n,f = stack.pop()
        need((g,n)==(group,name) and f.get('this') == fields.get('this') and fields.get('result') == '0', 'failed/mismatched interface return')
        calls.append(name)
        this = f.get('this')
        if name == 'setFrame':
            view = this
        elif name == 'query':
            need(this == view and f.get('iid') == fields.get('iid') == '18c3536697764f1a9c5b83857a871389' and
                 fields.get('output_observed') == '1' and fields.get('out','').startswith('0x') and int(fields['out'],16) != 0, 'run-loop query')
        elif name.startswith('register'):
            loop = this if loop is None else loop
            h = f.get('handler')
            need(this == loop and h and h not in seen and not attached, 'duplicate/late registration')
            live[h] = ('event',f.get('fd')) if name == 'registerEventHandler' else ('timer',f.get('milliseconds'))
            seen[h] = 0
        elif name == 'attached':
            need(this == view and int(f.get('parent','0'),16) != 0 and len(live)==4, 'attachment parent/registration')
            need(sorted(v for kind,v in live.values() if kind == 'timer') == ['16','300','33'] and
                 len([v for kind,v in live.values() if kind == 'event' and v is not None and v.isdigit()]) == 1, 'wrong timer/event registration')
            attached = True
        elif name.startswith('unregister'):
            h = f.get('handler')
            need(this == loop and h in live and seen[h] > 0 and live[h][0] == ('event' if name=='unregisterEventHandler' else 'timer'), 'unregister mismatch or no dispatch')
            del live[h]
        elif name == 'removed':
            need(this == view and attached and not live and clicks == ['392,709','477,129'], 'incomplete removal or input')
            removed = True
        elif name == 'clearFrame':
            need(this == view and removed, 'premature frame clear')
        else:
            need(False, 'unexpected interface call')
    need(calls == ['setFrame','query','registerEventHandler','registerTimer','registerTimer','registerTimer','attached',
                   'unregisterTimer','unregisterTimer','unregisterTimer','unregisterEventHandler','removed','clearFrame'] and
         not stack and not live and removed and all(seen.values()), 'incomplete lifecycle')
    return {'status':'PASS','case_id':CASE,'invocation_id':case['invocation_id'],'phase':phase,
            'generations':generations,'interface_calls':calls,'dispatch_counts':seen,'sha256':digests,
            'scope':'Instrumented Element native POLYPHONEME attachment, interaction and teardown only'}
