"""Read-only GDB probes for the exact frozen Linux POLYPHONEME ELF."""
import hashlib
import json
import os
from pathlib import Path

SHA = '51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033'
PROBES = ((0x28aa81, '4883780800', 'config_wrapper'),
          (0x28aa88, 'e8e3320000', 'before_init'),
          (0x28ddf9, '488b28', 'factory_slot'),
          (0x28ddfc, '4885ed', 'loaded_pointer'),
          (0x28aa8d, 'e85e02feff', 'after_init'))
PREFIX = 'MHAC_RUNLOOP_TRACE '


def checked_base(data, maps, path):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError('unexpected ELF hash')
    for offset, code, _ in PROBES:
        if data[offset:offset+len(bytes.fromhex(code))].hex() != code:
            raise ValueError('probe bytes differ')
    bases = []
    for line in maps.splitlines():
        parts = line.split(None, 5)
        if len(parts) != 6 or parts[5] != str(path) or 'x' not in parts[1]:
            continue
        lo, hi = (int(x, 16) for x in parts[0].split('-'))
        base = lo - int(parts[2], 16)  # exact ELF RX PT_LOAD vaddr == file offset
        if all(lo <= base+o and base+o+len(bytes.fromhex(c)) <= hi for o,c,_ in PROBES):
            bases.append(base)
    if len(bases) != 1:
        raise ValueError('no unique executable probe mapping')
    return bases[0]


def verify_trace(log):
    rows = [json.loads(line[len(PREFIX):]) for line in log.splitlines() if line.startswith(PREFIX)]
    names = [r.get('event') for r in rows]
    if names != ['armed', 'config_wrapper', 'before_init', 'factory_slot', 'loaded_pointer']:
        raise ValueError('incomplete or unexpected run-loop probe sequence: '+str(names))
    if any(r.get('schema_version') != 1 for r in rows):
        raise ValueError('trace schema mismatch')
    if rows[0].get('sha256') != SHA or any(rows[i].get('offset') != PROBES[i-1][0] for i in range(1,5)):
        raise ValueError('trace identity mismatch')
    if len({r.get('thread') for r in rows[1:]}) != 1 or not rows[1].get('thread'):
        raise ValueError('trace thread mismatch')
    if not rows[1].get('wrapper') or rows[1]['wrapper'] != rows[2].get('wrapper'):
        raise ValueError('wrapper not observed before init')
    if not rows[3].get('slot') or rows[3].get('value') != 0 or rows[4].get('value') != 0:
        raise ValueError('factory slot/null register not observed')
    return rows


def install(gdb):
    armed = []
    def emit(event, **fields):
        print(PREFIX+json.dumps(dict(schema_version=1,event=event,**fields),sort_keys=True), flush=True)
    def reg(name):
        return int(gdb.parse_and_eval('$'+name)) & ((1<<64)-1)
    def ptr(address):
        return int.from_bytes(bytes(gdb.selected_inferior().read_memory(address,8)), 'little')
    class Probe(gdb.Breakpoint):
        def __init__(self, addr, offset, name):
            super().__init__('*'+hex(addr), internal=True)
            self.offset, self.name = offset, name
        def stop(self):
            try:
                fields = dict(offset=self.offset, thread=gdb.selected_thread().global_num)
                if self.name in ('config_wrapper','before_init'):
                    fields['wrapper'] = ptr(reg('rax')+8)
                elif self.name == 'factory_slot':
                    fields.update(slot=reg('rax'), value=ptr(reg('rax')))
                elif self.name == 'loaded_pointer':
                    fields['value'] = reg('rbp')
                emit(self.name, **fields)
            except Exception as exc:
                emit('error', reason=str(exc))
            return False
    def on_objfile(event):
        path = Path(event.new_objfile.filename or '')
        if path.name != 'MHACPolyphoneme.so' or armed:
            return
        try:
            path = path.resolve(strict=True)
            with path.open('rb') as f:
                data = f.read(64*1024*1024+1)
            if len(data)>64*1024*1024:
                raise ValueError('ELF too large')
            inferior = gdb.selected_inferior()
            with (Path('/proc')/str(inferior.pid)/'maps').open() as f:
                maps = f.read(1024*1024+1)
            if len(maps)>1024*1024:
                raise ValueError('maps too large')
            base = checked_base(data,maps,path)
            for offset, code, name in PROBES:
                if bytes(inferior.read_memory(base+offset,len(bytes.fromhex(code)))).hex()!=code:
                    raise ValueError('live instruction mismatch')
            for offset, _, name in PROBES:
                armed.append(Probe(base+offset,offset,name))
            emit('armed',sha256=SHA,base=base)
        except Exception as exc:
            emit('error',reason=str(exc))
    gdb.events.new_objfile.connect(on_objfile)


if __name__ == '__main__':
    import gdb
    install(gdb)
