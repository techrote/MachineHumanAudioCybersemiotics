"""Synthetic package-data boundaries; no archive payload is executed."""
import hashlib
import importlib.util
import io
from pathlib import Path
import stat
import struct
import sys
import time
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
SPEC=importlib.util.spec_from_file_location("inspect_distribution",ROOT/"inspect_distribution.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

def zipped(entries):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_STORED) as archive:
        for name,data in entries:
            archive.writestr(name,data)
    return buffer.getvalue()

def elf():
    data=bytearray(1024)
    ident=b"\x7fELF\x02\x01\x01"+b"\0"*9
    struct.pack_into("<16sHHIQQQIHHHHHH",data,0,ident,3,62,1,0,64,0,0,64,56,2,0,0,0)
    struct.pack_into("<IIQQQQQQ",data,64,1,4,0,0x400000,0x400000,1024,1024,4096)
    struct.pack_into("<IIQQQQQQ",data,120,2,4,256,0x400100,0x400100,64,64,8)
    for i,item in enumerate([(1,0),(5,0x400200),(10,13),(0,0)]):
        struct.pack_into("<qQ",data,256+i*16,*item)
    data[512:525]=b"libsample.so\0"
    return data

def pe():
    data=bytearray(1024)
    data[:2]=b"MZ"
    struct.pack_into("<I",data,60,128)
    data[128:132]=b"PE\0\0"
    struct.pack_into("<HH",data,132,0x8664,1)
    struct.pack_into("<HH",data,148,240,0x2000)
    struct.pack_into("<H",data,152,0x20b)
    struct.pack_into("<I",data,152+108,16)
    struct.pack_into("<II",data,152+120,4096,40)
    struct.pack_into("<8sIIIIIIHHI",data,392,b".rdata\0\0",256,4096,256,512,0,0,0,0,0x40000040)
    struct.pack_into("<IIIII",data,512,0,0,0,4144,0)
    data[560:573]=b"KERNEL32.dll\0"
    return data

class DistributionBoundaryTests(unittest.TestCase):
    def setUp(self):
        MODULE.evidence.END=time.monotonic()+30

    def test_paths_and_case_aliases_are_refused(self):
        for name in ("../escape","a\\b","C:payload","CON.txt","x?.txt","x."):
            with self.subTest(name=name),zipfile.ZipFile(io.BytesIO(zipped([(name,b"x")]))) as archive:
                with self.assertRaises(ValueError):
                    MODULE.inventory(archive)
        with zipfile.ZipFile(io.BytesIO(zipped([("A",b"x"),("a",b"x")]))) as archive:
            with self.assertRaisesRegex(ValueError,"case-aliased"):
                MODULE.inventory(archive)

    def test_link_and_nonzero_directory_crc_are_refused(self):
        entry=zipfile.ZipInfo("link")
        entry.create_system=3
        entry.external_attr=(stat.S_IFLNK|0o777)<<16
        with zipfile.ZipFile(io.BytesIO(zipped([(entry,b"target")]))) as archive:
            with self.assertRaisesRegex(ValueError,"link/special"):
                MODULE.inventory(archive)
        with zipfile.ZipFile(io.BytesIO(zipped([("directory/",b"")]))) as archive:
            archive.getinfo("directory/").CRC=1
            with self.assertRaisesRegex(ValueError,"directory payload/CRC"):
                MODULE.inventory(archive)

    def test_file_directory_prefix_collisions_are_refused_in_both_orders(self):
        for entries in ([("a",b"x"),("a/b",b"y")],[("a/b",b"y"),("a",b"x")]):
            with zipfile.ZipFile(io.BytesIO(zipped(entries))) as archive:
                with self.assertRaisesRegex(ValueError,"prefix collision"):
                    MODULE.inventory(archive)

    def test_crc_is_checked_for_every_regular_payload(self):
        data=bytearray(zipped([("item",b"unique-payload")]))
        offset=data.index(b"unique-payload")
        data[offset]^=1
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            with self.assertRaises(zipfile.BadZipFile):
                MODULE.inventory(archive)

    def test_declared_archive_bounds_refuse_before_reading_payload(self):
        with zipfile.ZipFile(io.BytesIO(zipped([("item",b"x")]))) as archive:
            archive.getinfo("item").file_size=MODULE.MAX_MEMBER+1
            with self.assertRaisesRegex(ValueError,"member-size"):
                MODULE.inventory(archive)
        with zipfile.ZipFile(io.BytesIO(zipped([("item",b"x")]))) as archive:
            archive.getinfo("item").file_size=1001
            archive.getinfo("item").compress_size=1
            with self.assertRaisesRegex(ValueError,"expansion"):
                MODULE.inventory(archive)
        with zipfile.ZipFile(io.BytesIO(zipped([("a",b"x"),("b",b"x")]))) as archive:
            with self.assertRaisesRegex(ValueError,"entry-count"):
                MODULE.inventory(archive,max_entries=1)

    def test_manifest_requires_exact_complete_hash_map(self):
        digest=hashlib.sha256(b"x").hexdigest()
        index={"manifest.json":{"sha256":"0"*64},"a":{"sha256":digest}}
        MODULE.compare_manifest(index,{"a":digest},1)
        for manifest in ({},{"b":digest},{"a":"0"*64},{"a":digest,"b":digest}):
            with self.subTest(manifest=manifest),self.assertRaises(ValueError):
                MODULE.compare_manifest(index,manifest,1)

    def test_elf_direct_dependencies_are_read_without_loading(self):
        result=MODULE.elf_identity(bytes(elf()))
        self.assertEqual(result["machine"],"x86_64")
        self.assertEqual(result["needed_libraries"],["libsample.so"])

    def test_elf_unmapped_strings_and_repeated_path_tags_are_refused(self):
        data=elf()
        struct.pack_into("<Q",data,256+16+8,0x900000)
        with self.assertRaisesRegex(ValueError,"mapping"):
            MODULE.elf_identity(bytes(data))
        data=elf()
        struct.pack_into("<Q",data,120+32,96)
        for i,item in enumerate([(1,0),(5,0x400200),(10,13),(15,0),(15,0),(0,0)]):
            struct.pack_into("<qQ",data,256+i*16,*item)
        with self.assertRaisesRegex(ValueError,"path count"):
            MODULE.elf_identity(bytes(data))

    def test_pe_imports_are_read_without_loading(self):
        result=MODULE.pe_identity(bytes(pe()))
        self.assertEqual(result["machine"],"AMD64")
        self.assertEqual(result["imported_libraries"],["KERNEL32.dll"])

    def test_pe_wrong_machine_non_dll_and_truncation_are_refused(self):
        for kind in ("machine","not-dll","truncated"):
            data=pe()
            if kind=="machine":
                struct.pack_into("<H",data,132,0x14c)
            elif kind=="not-dll":
                struct.pack_into("<H",data,150,0)
            else:
                data=data[:400]
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                MODULE.pe_identity(bytes(data))

    def test_pe_import_name_cannot_cross_its_raw_section(self):
        data=pe()
        struct.pack_into("<I",data,512+12,4350)
        data[766:779]=b"KERNEL32.dll\0"
        with self.assertRaisesRegex(ValueError,"raw section"):
            MODULE.pe_identity(bytes(data))

if __name__=="__main__":
    unittest.main()
