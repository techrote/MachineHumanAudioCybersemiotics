"""Fail-closed Windows IPlugView trace subgate; not an application qualification by itself."""
import re


def need(ok, message):
    if not ok:
        raise ValueError('native editor: ' + message)


def verify_trace(log, witness):
    stack, calls, clicks = [], [], []
    view = parent = None
    attached = removed = geometry = False
    def pointer(s):
        try:
            n = int(s, 16)
        except (ValueError, TypeError):
            raise ValueError('native editor: malformed pointer')
        need(n > 0, 'null pointer')
        return n
    for line in log.splitlines():
        m = re.fullmatch(r'\[(mhac-vst3-editor|mhac-vst3-dispatch|mhac-native-input)\] (.*)', line)
        if not m:
            continue
        group, message = m.groups()
        op, _, rest = message.partition(' ')
        fields = dict(re.findall(r'(\w+)=([^ ]+)', rest))
        if group == 'mhac-native-input':
            need(attached and not removed, 'native input outside attached lifetime')
            if op == 'WINMSG':
                need(geometry and fields.get('child') == str(witness['native_child']) and fields.get('released') == '1',
                     'wrong native message target/release')
                clicks.append(fields.get('local'))
            else:
                fields = dict(re.findall(r'(\w+)=([^ ]+)', message))
                need(not geometry and fields.get('peer') == str(witness['native_peer']) and
                     fields.get('child') == str(witness['native_child']) and
                     fields.get('geometry') == f"{witness['root_x']},{witness['root_y']},1040,745", 'native geometry mismatch')
                ancestors = [int(x) for x in fields.get('ancestors','').split(',')]
                need(2 <= len(ancestors) <= 32 and len(ancestors)==len(set(ancestors)) and all(n > 0 for n in ancestors) and
                     ancestors[0] == witness['native_child'] and ancestors[-1] == witness['native_peer'] and
                     parent in ancestors[1:], 'attached HWND not an ancestor of actual child')
                geometry = True
            continue
        need(group == 'mhac-vst3-editor', 'unexpected Linux dispatch on Windows')
        if op == 'attach.enter':
            need(not removed and pointer(fields.get('this')) == view, 'attachment attempt outside view')
            continue
        name, sep, edge = op.partition('.')
        need(sep and edge in ('before','after') and name in ('setFrame','query','attached','removed','clearFrame'),
             'unexpected lifecycle event')
        this = pointer(fields.get('this'))
        if edge == 'before':
            if name == 'setFrame':
                need(view is None, 'duplicate setFrame')
                view = this
            need(this == view and 'clearFrame' not in calls, 'wrong or expired view')
            stack.append((name,fields))
            continue
        need(bool(stack), 'unpaired interface return')
        n, f = stack.pop()
        need(n == name and pointer(f.get('this')) == this == view, 'mismatched interface return')
        if name == 'query':
            need(f.get('iid') == fields.get('iid') and re.fullmatch(r'[0-9a-f]{32}',fields.get('iid','')),
                 'malformed/mismatched interface query')
            result = int(fields.get('result',''))
            if result == 0:
                need(fields.get('output_observed') == '1' and pointer(fields.get('out')) > 0,'successful null interface')
            else:
                need(fields.get('output_observed') == '0','failed query claimed output')
            continue
        need(fields.get('result') == '0', 'failed lifecycle interface')
        calls.append(name)
        if name == 'attached':
            need(calls == ['setFrame','attached'] and not attached, 'unexpected attachment order')
            parent = pointer(f.get('parent'))
            attached = True
        elif name == 'removed':
            need(attached and not removed and geometry and clicks == ['392,709','477,129'], 'incomplete native interaction/removal')
            removed = True
        elif name == 'clearFrame':
            need(removed, 'premature frame clear')
    need(calls == ['setFrame','attached','removed','clearFrame'] and not stack and removed, 'incomplete native lifecycle')
    return calls
