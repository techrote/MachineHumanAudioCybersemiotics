"""Adversarial archive and PE-boundary checks; no Windows runtime is simulated."""
import copy
import importlib.util
import io
import lzma
import os
from pathlib import Path
import stat
import struct
import tarfile
import tempfile
import unittest
import zipfile

HELPER = Path(__file__).resolve().parents[1] / 'provision_windows_opengl.py'
SPEC = importlib.util.spec_from_file_location('mhac_windows_opengl_tested', HELPER)
PROVIDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROVIDER)


class ArchiveBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_zip_rejects_traversal_ads_device_and_case_collision(self):
        for index, names in enumerate([['../escape'], ['C:/escape'], ['a:stream'],
                                       ['a/NUL.txt'], ['a/trailing.'], ['a/trailing '],
                                       ['Case.txt', 'case.txt']]):
            archive = self.root / f'bad-{index}.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                for name in names:
                    bundle.writestr(name, b'payload')
            with self.assertRaises(ValueError):
                PROVIDER.extract_generators(archive, self.root / f'out-{index}')
        self.assertFalse((self.root.parent / 'escape').exists())

    def test_zip_rejects_symlink(self):
        archive = self.root / 'link.zip'
        member = zipfile.ZipInfo('link')
        member.create_system = 3
        member.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(archive, 'w') as bundle:
            bundle.writestr(member, '../outside')
        with self.assertRaises(ValueError):
            PROVIDER.extract_generators(archive, self.root / 'out')

    def tar(self, filename, members):
        archive = self.root / filename
        with tarfile.open(archive, 'w:xz') as bundle:
            for name, kind, link in members:
                info = tarfile.TarInfo(PROVIDER.LOCK['source']['prefix'] + '/' + name)
                info.type = kind
                info.linkname = link
                info.size = 0 if kind != tarfile.REGTYPE else 7
                bundle.addfile(info, io.BytesIO(b'payload') if info.size else None)
        return archive

    def test_tar_rejects_unexpected_links_and_case_collision(self):
        for index, members in enumerate([
            [('link', tarfile.SYMTYPE, '../escape')],
            [('link', tarfile.LNKTYPE, '../escape')],
            [('Case', tarfile.REGTYPE, ''), ('case', tarfile.REGTYPE, '')],
            [('../escape', tarfile.REGTYPE, '')],
        ]):
            archive = self.tar(f'bad-{index}.tar.xz', members)
            with self.assertRaises(ValueError):
                PROVIDER.extract_mesa(archive, self.root / f'out-{index}', {})

    def test_exact_unused_link_is_recorded_but_never_created_or_followed(self):
        archive = self.tar('unused.tar.xz', [('unused', tarfile.SYMTYPE, '../outside'),
                                           ('kept', tarfile.REGTYPE, '')])
        payload = PROVIDER.extract_mesa(archive, self.root / 'out', {'unused': '../outside'})
        self.assertEqual(set(payload), {'kept'})
        self.assertFalse((self.root / 'out/unused').exists())
        self.assertFalse((self.root / 'outside').exists())

    def test_tar_refuses_expansion_bound_before_reading_payload(self):
        member = tarfile.TarInfo(PROVIDER.LOCK['source']['prefix'] + '/oversize')
        member.size = 64 * 1024 * 1024 + 1
        archive = self.root / 'oversize.tar.xz'
        archive.write_bytes(lzma.compress(member.tobuf() + bytes(1024)))
        with self.assertRaisesRegex(ValueError, 'unsafe tar member'):
            PROVIDER.extract_mesa(archive, self.root / 'out', {})

    def test_pe_header_rejects_x86_and_non_dll(self):
        for machine, flags in [(0x14c, 0x2000), (0x8664, 0)]:
            data = bytearray(256)
            data[:2] = b'MZ'
            struct.pack_into('<I', data, 0x3c, 64)
            data[64:68] = b'PE\0\0'
            struct.pack_into('<H', data, 68, machine)
            struct.pack_into('<H', data, 86, flags)
            path = self.root / 'wrong.dll'
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'AMD64 DLL'):
                PROVIDER.pe_amd64_dll(path)

    def test_runtime_copy_refuses_a_dangling_destination_symlink(self):
        compiled = self.root / 'compiled.dll'
        compiled.write_bytes(b'compiled bytes')
        destination = self.root / 'opengl32.dll'
        outside = self.root / 'outside.dll'
        try:
            destination.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest('This process cannot create a filesystem symlink')
        with self.assertRaisesRegex(ValueError, 'refusing to replace'):
            PROVIDER.install_runtime_library(compiled, destination)
        self.assertFalse(outside.exists())


    def msvc_path_fixture(self, missing=None):
        git_bin, msvc_bin = self.root / 'git-bin', self.root / 'msvc-bin'
        git_bin.mkdir()
        msvc_bin.mkdir()
        shadow = git_bin / 'link.exe'
        shadow.write_bytes(b'GNU file-link utility')
        shadow.chmod(0o755)
        for name in ['cl.exe', 'link.exe', 'lib.exe', 'dumpbin.exe', 'ml64.exe']:
            if name != missing:
                tool = msvc_bin / name
                tool.write_bytes(('Microsoft fixture ' + name).encode('ascii'))
                tool.chmod(0o755)
        return git_bin, msvc_bin, os.pathsep.join(map(str, [git_bin, msvc_bin]))

    def test_msvc_linker_is_bound_beside_cl_despite_git_path_shadow(self):
        git_bin, msvc_bin, search_path = self.msvc_path_fixture()
        self.assertEqual(Path(PROVIDER.shutil.which('link.exe', path=search_path)),
                         git_bin / 'link.exe')
        tools = PROVIDER.resolve_msvc_tools(search_path)
        self.assertEqual(set(tools), {'cl.exe', 'link.exe', 'lib.exe', 'dumpbin.exe', 'ml64.exe'})
        for name, item in tools.items():
            self.assertEqual(Path(item['path']), (msvc_bin / name).resolve())
            self.assertEqual(item['sha256'], PROVIDER.digest(msvc_bin / name))
        self.assertNotEqual(tools['link.exe']['sha256'], PROVIDER.digest(git_bin / 'link.exe'))

    def test_missing_msvc_linker_refuses_git_path_fallback(self):
        _, _, search_path = self.msvc_path_fixture(missing='link.exe')
        with self.assertRaisesRegex(ValueError, 'MSVC companion unavailable beside cl.exe: link.exe'):
            PROVIDER.resolve_msvc_tools(search_path)


    def compiler_inventory_fixture(self):
        git_bin, _, search_path = self.msvc_path_fixture()
        tools = PROVIDER.resolve_msvc_tools(search_path)
        machine = {}
        for language, compiler_id, executable in [('c', 'msvc', 'cl.exe'),
                                                   ('cpp', 'msvc', 'cl.exe'),
                                                   ('masm', 'ml', 'ml64.exe')]:
            machine[language] = {'id': compiler_id, 'linker_id': 'link',
                                 'exelist': [tools[executable]['path']],
                                 'linker_exelist': [tools['link.exe']['path']]}
        return git_bin, tools, search_path, {'host': machine, 'build': copy.deepcopy(machine)}

    def test_exact_c_cpp_masm_inventory_is_validated_without_extra_languages(self):
        _, tools, search_path, configured = self.compiler_inventory_fixture()
        PROVIDER.validate_compilers(configured, tools, search_path)
        for mutation in ('missing-masm', 'extra-language', 'wrong-masm-id'):
            changed = copy.deepcopy(configured)
            if mutation == 'missing-masm':
                changed['host'].pop('masm')
            elif mutation == 'extra-language':
                changed['host']['rust'] = changed['host']['cpp']
            else:
                changed['host']['masm']['id'] = 'msvc'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                PROVIDER.validate_compilers(changed, tools, search_path)

    def test_masm_cannot_select_a_path_shadow_or_changed_tool_bytes(self):
        git_bin, tools, search_path, configured = self.compiler_inventory_fixture()
        shadow = git_bin / 'ml64.exe'
        shadow.write_bytes(b'unrelated assembler')
        shadow.chmod(0o755)
        changed = copy.deepcopy(configured)
        changed['host']['masm']['exelist'] = [str(shadow)]
        with self.assertRaisesRegex(ValueError, 'differs from the hashed tool'):
            PROVIDER.validate_compilers(changed, tools, search_path)
        Path(tools['ml64.exe']['path']).write_bytes(b'changed after tool receipt')
        with self.assertRaisesRegex(ValueError, 'differs from the hashed tool'):
            PROVIDER.validate_compilers(configured, tools, search_path)


if __name__ == '__main__':
    unittest.main()
