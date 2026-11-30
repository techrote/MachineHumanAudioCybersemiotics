import ctypes
import pathlib
import struct
import subprocess
import tempfile
import unittest
from linux_editor_fault import *

class Tests(unittest.TestCase):
    def test_mapping_aslr_and_nonzero_offset(self):
        loc = mapped_location('70000000-70001000 r-xp 00002000 08:01 42 /tmp/a b.so', 0x700000ab)
        self.assertEqual(loc, {'path':'/tmp/a b.so','file_offset':0x20ab,'device':'08:01','inode':42})
    def test_mapping_negatives(self):
        for line in ('7000-8000 rw-p 00000000 08:01 42 /tmp/a.so',
                     '7000-8000 r-xp 00000000 08:01 42 /tmp/a.so (deleted)',
                     '7000-8000 r-xp 00000000 00:00 0 [anon]',
                     '7000-8000 r-xp 00000000 08:01 42 /tmp/a.so\n7000-8000 r-xp 00000000 08:01 42 /tmp/b.so'):
            with self.subTest(line=line), self.assertRaises(ValueError): mapped_location(line, 0x7001)
    def elf(self):
        b = bytearray(512); b[:7] = b'\x7fELF\x02\x01\x01'; struct.pack_into('<HH',b,16,3,62)
        struct.pack_into('<Q',b,32,64); struct.pack_into('<HH',b,54,56,1)
        struct.pack_into('<IIQQQQQQ',b,64,1,5,256,0x3000,0,128,128,4096)
        return b
    def test_elf_nonidentical_vaddr_file_offset(self):
        self.assertEqual(elf_vaddr(self.elf(), 260), 0x3004)
    def test_elf_invalid(self):
        for offset in (0, 381, 512):
            with self.subTest(offset=offset), self.assertRaises(ValueError): elf_vaddr(self.elf(),offset)
        b=self.elf();struct.pack_into('<H',b,18,183)
        with self.assertRaises(ValueError): elf_vaddr(b,260)
        b=self.elf();struct.pack_into('<H',b,56,65535)
        with self.assertRaises(ValueError): elf_vaddr(b,260)
    def test_live_native_elf_mapping(self):
        # Real locally built ELF fixture, not an MHAC module or application.
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'fixture with spaces.so'
            subprocess.run(['gcc','-shared','-fPIC','-x','c','-','-o',str(path)], input=b'int witness(void){return 42;}', check=True)
            lib = ctypes.CDLL(str(path))
            self.assertEqual(lib.witness(),42)
            pc = ctypes.cast(lib.witness,ctypes.c_void_p).value
            loc = mapped_location(pathlib.Path('/proc/self/maps').read_text(),pc)
            self.assertEqual(loc['path'],str(path))
            symbol = next(line for line in subprocess.check_output(['nm','-D',str(path)],text=True).splitlines() if line.endswith(' T witness'))
            self.assertEqual(elf_vaddr(path.read_bytes(),loc['file_offset']),int(symbol.split()[0],16))
    def test_classifier_all_fields_required(self):
        observation=dict(module_sha256=MODULE_SHA,elf_vaddr=EXPECTED_PC,memory_instruction=EXPECTED_INSN,file_instruction=EXPECTED_INSN,signal=11,fault_address=0,rbp=0)
        self.assertEqual(classify(observation),'MATCHED_NULL_DEREFERENCE')
        self.assertEqual(classify(dict(observation, rbp=False)), 'UNCONFIRMED')
        for key in observation:
            with self.subTest(key=key):
                self.assertEqual(classify({k:v for k,v in observation.items() if k!=key}),'UNCONFIRMED')
                self.assertEqual(classify(dict(observation,**{key:None})),'UNCONFIRMED')

if __name__=='__main__': unittest.main()
