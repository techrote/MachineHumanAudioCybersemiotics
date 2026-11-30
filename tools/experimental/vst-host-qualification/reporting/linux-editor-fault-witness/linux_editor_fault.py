"""GDB-only Linux/x86-64 editor fault observation; no qualification credit."""
import hashlib
import json
import os
from pathlib import Path
import struct

MODULE_SHA = '51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033'
BUILD_ID = '31681760d4e8efba42a45d20e81e33b7e27fbbf2'
EXPECTED_PC = 0x28de12
EXPECTED_INSN = '488b4500'
MAX_ELF = 64 * 1024 * 1024


def mapped_location(maps, pc):
    matches = []
    for line in maps.splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6:
            continue
        span, perm, offset, dev, inode, path = fields
        lo, hi = (int(x, 16) for x in span.split('-'))
        if lo <= pc < hi:
            matches.append((lo, perm, int(offset, 16), dev, int(inode), path))
    if len(matches) != 1:
        raise ValueError('PC must map to exactly one file')
    lo, perm, offset, dev, inode, path = matches[0]
    if 'x' not in perm or not path.startswith('/') or path.endswith(' (deleted)') or not inode:
        raise ValueError('PC not in a live executable file mapping')
    return {'path': path, 'file_offset': offset + pc - lo, 'device': dev, 'inode': inode}


def elf_vaddr(data, offset):
    if len(data) < 64 or data[:7] != b'\x7fELF\x02\x01\x01':
        raise ValueError('not ELF64 little endian')
    if struct.unpack_from('<HH', data, 16) != (3, 62):
        raise ValueError('not x86-64 ET_DYN')
    phoff = struct.unpack_from('<Q', data, 32)[0]
    entsize, count = struct.unpack_from('<HH', data, 54)
    if entsize != 56 or not 0 < count <= 256 or phoff + entsize * count > len(data):
        raise ValueError('invalid program-header bounds')
    hits = []
    for i in range(count):
        typ, flags, start, vaddr, _, filesz, memsz, _ = struct.unpack_from('<IIQQQQQQ', data, phoff + i * entsize)
        if typ == 1 and flags & 1 and start <= offset and offset + 4 <= start + filesz:
            if filesz > memsz or start + filesz > len(data):
                raise ValueError('invalid executable segment bounds')
            hits.append(vaddr + offset - start)
    if len(hits) != 1:
        raise ValueError('PC does not identify one executable PT_LOAD segment')
    return hits[0]


def classify(o):
    expected = (all(type(o.get(k)) is int for k in ('elf_vaddr', 'signal', 'fault_address', 'rbp'))
                and o.get('module_sha256') == MODULE_SHA and o.get('elf_vaddr') == EXPECTED_PC
                and o.get('memory_instruction') == EXPECTED_INSN and o.get('file_instruction') == EXPECTED_INSN
                and o.get('signal') == 11 and o.get('fault_address') == 0 and o.get('rbp') == 0)
    return 'MATCHED_NULL_DEREFERENCE' if expected else 'UNCONFIRMED'


def capture(gdb):
    o = {'schema_version': 1, 'scope': 'native debugger fault diagnostic only',
         'qualification_status_unchanged': True, 'expected_module_sha256': MODULE_SHA,
         'expected_build_id_from_prior_static_audit': BUILD_ID, 'status': 'UNCONFIRMED'}
    try:
        inferior = gdb.selected_inferior()
        if inferior.pid <= 0 or gdb.selected_thread() is None:
            raise ValueError('no stopped inferior')
        reg = lambda name: int(gdb.parse_and_eval('$' + name)) & ((1 << 64) - 1)
        o.update(pc=reg('rip'), rbp=reg('rbp'), rax=reg('rax'), pid=inferior.pid,
                 signal=int(gdb.parse_and_eval('$_siginfo.si_signo')),
                 fault_address=int(gdb.parse_and_eval('$_siginfo._sifields._sigfault.si_addr')) & ((1 << 64) - 1))
        maps = Path('/proc') / str(inferior.pid) / 'maps'
        with maps.open() as f:
            raw = f.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('maps exceeds bound')
        loc = mapped_location(raw, o['pc'])
        o['mapping'] = loc
        with open(loc['path'], 'rb') as f:
            st = os.fstat(f.fileno())
            dev = tuple(int(x, 16) for x in loc['device'].split(':'))
            if (os.major(st.st_dev), os.minor(st.st_dev)) != dev or st.st_ino != loc['inode']:
                raise ValueError('mapped file identity changed')
            if not 0 < st.st_size <= MAX_ELF:
                raise ValueError('mapped file exceeds bound')
            data = f.read(MAX_ELF + 1)
            after = os.fstat(f.fileno())
            if len(data) != st.st_size or (after.st_size, after.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
                raise ValueError('mapped file changed during read')
        o['module_sha256'] = hashlib.sha256(data).hexdigest()
        off = loc['file_offset']
        o['elf_vaddr'] = elf_vaddr(data, off)
        o['file_instruction'] = data[off:off + 4].hex()
        o['memory_instruction'] = bytes(inferior.read_memory(o['pc'], 4)).hex()
        o['status'] = classify(o)
    except Exception as exc:
        o['reason'] = str(exc)
    print('MHAC_EDITOR_FAULT_JSON ' + json.dumps(o, sort_keys=True))
    return o


try:
    import gdb
except ImportError:
    gdb = None
if gdb is not None:
    capture(gdb)
