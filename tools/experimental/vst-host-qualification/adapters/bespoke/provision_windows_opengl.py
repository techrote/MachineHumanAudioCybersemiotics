#!/usr/bin/env python3
"""Build pinned Mesa WGL softpipe beside an isolated Bespoke executable.

This source-build dependency is opt-in, Windows x64 only, and does not install
system DLLs, change registry entries, or authorize binary redistribution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
LOCK_PATH = HERE / 'windows-opengl-lock.json'
LOCK = json.loads(LOCK_PATH.read_text(encoding='utf-8'))
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{x}' for x in range(1, 10)), *(f'LPT{x}' for x in range(1, 10))}
SYSTEM_DLLS = {'kernel32.dll', 'user32.dll', 'gdi32.dll', 'ws2_32.dll', 'advapi32.dll',
               'shell32.dll', 'ole32.dll', 'oleaut32.dll', 'version.dll', 'winmm.dll',
               'bcrypt.dll', 'dbghelp.dll', 'msimg32.dll', 'comdlg32.dll', 'ntdll.dll',
               'ucrtbase.dll', 'msvcrt.dll', 'secur32.dll', 'rpcrt4.dll'}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n', encoding='utf-8')


def safe_name(name):
    if not name or '\\' in name or '\x00' in name or name.startswith('/'):
        raise ValueError(f'unsafe archive path: {name!r}')
    parts = name.rstrip('/').split('/')
    if any(not p or p in {'.', '..'} or ':' in p or p[-1:] in {'.', ' '}
           or any(ord(c) < 32 for c in p) or p.split('.')[0].upper() in RESERVED for p in parts):
        raise ValueError(f'unsafe Windows archive path: {name!r}')
    return PurePosixPath(*parts)


def regular(path):
    info = Path(path).lstat()
    return stat.S_ISREG(info.st_mode) and not (getattr(info, 'st_file_attributes', 0) & 0x400)


def resolve_msvc_tools(search_path):
    """Bind MSVC companion programs to the selected compiler's own directory.

    Git for Windows also ships a link.exe.  Its earlier PATH entry must never
    select the GNU file-link utility as Meson's native Microsoft linker.
    """
    selected = shutil.which('cl.exe', path=search_path)
    if not selected or not regular(selected):
        raise ValueError('required MSVC compiler unavailable: cl.exe')
    compiler = Path(selected).resolve()
    result = {}
    for name in ['cl.exe', 'link.exe', 'lib.exe', 'dumpbin.exe', 'ml64.exe']:
        candidate = compiler.parent / name
        if not candidate.is_file() or not regular(candidate):
            raise ValueError(f'required MSVC companion unavailable beside cl.exe: {name}')
        result[name] = {'path': str(candidate.resolve()), 'sha256': digest(candidate)}
    return result


def validate_compilers(configured, tools, search_path):
    """Check every actual C, C++ and MASM compiler against recorded tools."""
    expected = {'c': ('msvc', 'cl.exe'), 'cpp': ('msvc', 'cl.exe'),
                'masm': ('ml', 'ml64.exe')}
    if not isinstance(configured, dict) or set(configured) != {'host', 'build'}:
        raise ValueError('unexpected Mesa compiler machine inventory')
    for machine in configured.values():
        if not isinstance(machine, dict) or set(machine) != set(expected):
            raise ValueError('unexpected Mesa compiler language inventory')
        for language, (compiler_id, executable) in expected.items():
            compiler = machine[language]
            if not isinstance(compiler, dict) or compiler.get('id') != compiler_id or compiler.get('linker_id') != 'link':
                raise ValueError('Mesa selected an unexpected compiler/linker')
            for key, name in [('exelist', executable), ('linker_exelist', 'link.exe')]:
                invocation = compiler.get(key)
                if not isinstance(invocation, list) or len(invocation) != 1 or not isinstance(invocation[0], str):
                    raise ValueError('unexpected compiler/linker launcher arguments')
                selected = shutil.which(invocation[0], path=search_path)
                if (not selected or not regular(selected) or
                        Path(selected).resolve() != Path(tools[name]['path']) or
                        digest(selected) != tools[name]['sha256']):
                    raise ValueError('configured Mesa compiler/linker differs from the hashed tool')


def tree_payload(root):
    payload = {}
    total = 0
    for path in sorted(Path(root).rglob('*')):
        info = path.lstat()
        if path.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError(f'source/tool tree contains a link or reparse point: {path}')
        if path.is_dir():
            continue
        if not regular(path):
            raise ValueError(f'source/tool tree contains a special file: {path}')
        total += info.st_size
        if len(payload) >= 30000 or total > 1024 * 1024 * 1024:
            raise ValueError('source/tool tree exceeds bound')
        payload[path.relative_to(root).as_posix()] = digest(path)
    return payload


def extract_mesa(archive, root, omitted):
    """Extract regular source only; account for every exact pinned unused link."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    seen, found_links, payload = set(), {}, {}
    total = 0
    with tarfile.open(archive, 'r:xz') as bundle:
        for count, member in enumerate(bundle, 1):
            if count > 30000:
                raise ValueError('tar entry bound exceeded')
            name = safe_name(member.name)
            if name.parts[0] != LOCK['source']['prefix']:
                raise ValueError('tar has an unexpected source prefix')
            relative = PurePosixPath(*name.parts[1:])
            if str(relative) == '.':
                if not member.isdir():
                    raise ValueError('tar root is not a directory')
                continue
            key = relative.as_posix()
            if key.casefold() in seen:
                raise ValueError(f'duplicate/case-colliding tar path: {key}')
            seen.add(key.casefold())
            target = root / key
            if member.issym():
                if omitted.get(key) != member.linkname:
                    raise ValueError(f'unexpected source symlink: {key}')
                found_links[key] = member.linkname
                continue
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile() or member.size > 64 * 1024 * 1024:
                raise ValueError(f'unsafe tar member: {key}')
            total += member.size
            if total > 512 * 1024 * 1024:
                raise ValueError('tar expanded-size bound exceeded')
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.extractfile(member) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            if target.stat().st_size != member.size:
                raise ValueError('short tar payload')
            payload[key] = digest(target)
    if found_links != omitted:
        raise ValueError('pinned source symlink inventory differs')
    return payload


def extract_generators(archive, root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    seen, total = set(), 0
    with zipfile.ZipFile(archive) as bundle:
        for count, member in enumerate(bundle.infolist(), 1):
            if count > 4096:
                raise ValueError('generator ZIP entry bound exceeded')
            name = safe_name(member.filename)
            key = name.as_posix().casefold()
            if key in seen:
                raise ValueError('duplicate/case-colliding generator ZIP path')
            seen.add(key)
            mode = stat.S_IFMT(member.external_attr >> 16)
            if mode not in {0, stat.S_IFREG, stat.S_IFDIR} or member.flag_bits & 1:
                raise ValueError('generator ZIP link/special/encrypted member')
            target = root / name
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            total += member.file_size
            if member.file_size > 16 * 1024 * 1024 or total > 64 * 1024 * 1024:
                raise ValueError('generator ZIP expanded-size bound exceeded')
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(member) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            if target.stat().st_size != member.file_size:
                raise ValueError('short generator ZIP payload')
    return tree_payload(root)


def download(spec, root):
    target = Path(root) / spec['filename']
    if target.exists():
        if not regular(target) or target.stat().st_size != spec['size'] or digest(target) != spec['sha256']:
            raise ValueError(f'archive cache differs from lock: {target.name}')
        return target
    started = time.monotonic()
    received = 0
    h = hashlib.sha256()
    request = urllib.request.Request(spec['url'], headers={'User-Agent': 'MHAC-independent-host-qualification/1'})
    with urllib.request.urlopen(request, timeout=30) as response, target.open('xb') as output:
        if not response.geturl().startswith('https://'):
            raise ValueError('dependency download redirected away from HTTPS')
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            received += len(block)
            if received > spec['size'] or time.monotonic() - started > 180:
                raise ValueError('dependency download exceeded size/time bound')
            h.update(block)
            output.write(block)
    if received != spec['size'] or h.hexdigest() != spec['sha256']:
        raise ValueError(f'dependency archive integrity mismatch: {target.name}')
    return target


def run(command, env, commands, timeout=180, capture=False, cwd=None):
    command = [str(v) for v in command]
    print(json.dumps({'graphics_build_command': command, 'timeout_seconds': timeout}), flush=True)
    started = time.monotonic()
    process = subprocess.Popen(command, env=env, cwd=cwd, stdout=subprocess.PIPE if capture else None,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], timeout=20, check=False)
        process.kill()
        process.wait(timeout=20)
        raise RuntimeError(f'bounded graphics dependency command timed out: {command[0]}')
    commands.append({'command': command, 'returncode': process.returncode,
                     'elapsed_seconds': time.monotonic() - started})
    if process.returncode != 0:
        if output:
            print(output[-16000:], flush=True)
        raise RuntimeError(f'graphics dependency command failed ({process.returncode}): {command[0]}')
    if output and len(output) > 16 * 1024 * 1024:
        raise ValueError('graphics introspection output exceeds bound')
    return output


def pe_amd64_dll(path):
    with Path(path).open('rb') as stream:
        header = stream.read(1024 * 1024)
    if len(header) < 64 or header[:2] != b'MZ':
        raise ValueError('graphics output is not PE')
    offset = struct.unpack_from('<I', header, 0x3c)[0]
    if offset + 24 > len(header) or header[offset:offset + 4] != b'PE\0\0':
        raise ValueError('graphics output has invalid PE header')
    if struct.unpack_from('<H', header, offset + 4)[0] != 0x8664 or not struct.unpack_from('<H', header, offset + 22)[0] & 0x2000:
        raise ValueError('graphics output is not an AMD64 DLL')


def install_runtime_library(compiled, target):
    expected = digest(compiled)
    # lexists also sees dangling links. Existing matching regular files need no
    # write; exclusive creation prevents following a link introduced afterward.
    if os.path.lexists(target):
        if not regular(target) or digest(target) != expected:
            raise ValueError(f'refusing to replace an unrelated adjacent graphics DLL: {target.name}')
        return expected
    with Path(compiled).open('rb') as source, Path(target).open('xb') as output:
        shutil.copyfileobj(source, output, 1024 * 1024)
    if digest(target) != expected:
        raise ValueError('adjacent graphics DLL copy differs')
    return expected


def provision(work_parent, destination, output, jobs):
    if os.name != 'nt' or sys.version_info[:3] != (3, 12, 10) or struct.calcsize('P') != 8:
        raise ValueError('locked software OpenGL build requires Windows x64 CPython 3.12.10')
    if not 1 <= jobs <= 8:
        raise ValueError('graphics jobs must be 1..8')
    work_parent, destination = Path(work_parent).resolve(), Path(destination).resolve()
    if not destination.is_dir() or not (destination / 'BespokeSynth.exe').is_file():
        raise ValueError('graphics destination must be the isolated native Bespoke output directory')
    work_parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='mesa-', dir=work_parent))
    receipt = {'schema_version': 1, 'status': 'FAIL', 'name': LOCK['name'], 'version': LOCK['version'],
               'lock_sha256': digest(LOCK_PATH), 'source_sha256': LOCK['source']['sha256'], 'source': LOCK['source'],
               'generator': LOCK['generator'], 'python_wheels': LOCK['python_wheels'],
               'meson_options': LOCK['meson_options'], 'work_root': str(work), 'commands': [],
               'runtime_environment': {'GALLIUM_DRIVER': 'softpipe'},
               'binary_redistribution': 'not-authorized', 'actions_cache_publication_allowed': False}
    try:
        archives = work / 'archives'
        archives.mkdir()
        source_archive = download(LOCK['source'], archives)
        generator_archive = download(LOCK['generator'], archives)
        for spec in LOCK['python_wheels']:
            download(spec, archives)
        source, generators = work / 'source', work / 'generators'
        source_payload = extract_mesa(source_archive, source, LOCK['omitted_source_symlinks'])
        generator_payload = extract_generators(generator_archive, generators)
        source_manifest = work / 'source-files.json'
        write_json(source_manifest, {'root': str(source), 'payload': source_payload,
                                    'omitted_source_symlinks': LOCK['omitted_source_symlinks']})
        receipt['source_manifest'] = {'path': str(source_manifest), 'sha256': digest(source_manifest),
                                      'file_count': len(source_payload)}
        receipt['source_archive_path'] = str(source_archive)
        receipt['generator_payload'] = generator_payload
        receipt['license_files'] = {p: h for p, h in source_payload.items()
                                    if p.startswith('licenses/') or p == 'docs/license.rst'}
        receipt['generator_notice_files'] = {p: h for p, h in generator_payload.items()
                                             if p.startswith('data/skeletons/') or p in {'FlexLexer.h', 'data/README.md'}}
        tool_env = work / 'python'
        python = tool_env / 'Scripts' / 'python.exe'
        env = os.environ.copy()
        for key in ['PYTHONPATH', 'PYTHONHOME', 'CC', 'CXX', 'CFLAGS', 'CXXFLAGS', 'LDFLAGS',
                    'PKG_CONFIG_PATH', 'PKG_CONFIG_LIBDIR', 'CMAKE_PREFIX_PATH', 'CL', '_CL_',
                    'LINK', '_LINK_', 'M4', 'BISON', 'FLEX', 'BISON_LOCALEDIR']:
            env.pop(key, None)
        env.update({'PYTHONNOUSERSITE': '1', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1',
                    'VIRTUAL_ENV': str(tool_env), 'CC': 'cl', 'CXX': 'cl',
                    'MESA_GIT_SHA1_OVERRIDE': '', 'BISON_PKGDATADIR': str(generators / 'data'),
                    'PATH': str(tool_env / 'Scripts') + os.pathsep + str(generators) + os.pathsep + env.get('PATH', '')})
        receipt['source_version_stamp_policy'] = {'MESA_GIT_SHA1_OVERRIDE': '', 'expected_generated_macro': '#define MESA_GIT_SHA1 ""'}
        run([sys.executable, '-m', 'venv', tool_env], env, receipt['commands'])
        requirements = work / 'requirements.txt'
        requirements.write_text(''.join(f"{x['name']}=={x['version']} --hash=sha256:{x['sha256']}\n" for x in LOCK['python_wheels']), encoding='utf-8')
        run([python, '-m', 'pip', '--isolated', 'install', '--no-index', '--no-deps', '--no-compile',
             '--require-hashes', '--find-links', archives, '-r', requirements], env, receipt['commands'])
        tools = resolve_msvc_tools(env['PATH'])
        msvc_bin = str(Path(tools['cl.exe']['path']).parent)
        env['PATH'] = msvc_bin + os.pathsep + env['PATH']
        receipt['msvc_tool_selection'] = {
            'policy': 'cl.exe, link.exe, lib.exe, dumpbin.exe and ml64.exe from one observed MSVC directory',
            'directory': msvc_bin, 'path_prepend': True}
        # Pinned Meson 1.9.1 hardcodes ['ml64'] for x86_64 MASM; it does not
        # consult a native-file assembler override. Resolve its observed exelist
        # through this compiler-directory-first PATH, then verify path and hash.
        receipt['masm_selection_policy'] = {
            'meson_detection': '1.9.1 detect_masm_compiler hardcodes ml64 for x86_64',
            'selection': 'compiler-directory-first PATH plus observed exelist path/hash verification',
            'native_file_override_claimed': False}
        for name in ['rc.exe', 'ninja.exe', 'win_flex.exe', 'win_bison.exe']:
            path = shutil.which(name, path=env['PATH'])
            if not path or not regular(path):
                raise ValueError(f'required compiler/generator tool unavailable: {name}')
            tools[name] = {'path': str(Path(path).resolve()), 'sha256': digest(path)}
        for name in ['ninja.exe', 'win_flex.exe', 'win_bison.exe']:
            tools[name]['version'] = run([tools[name]['path'], '--version'], env, receipt['commands'], capture=True).strip()
        env['NINJA'] = tools['ninja.exe']['path']
        receipt['tools'] = tools
        receipt['python_version'] = run([python, '--version'], env, receipt['commands'], capture=True).strip()
        receipt['python_packages'] = json.loads(run([python, '-m', 'pip', 'list', '--format=json', '--disable-pip-version-check'], env, receipt['commands'], capture=True))
        environment_by_uppercase = {key.upper(): value for key, value in env.items()}
        receipt['msvc_environment'] = {k: environment_by_uppercase.get(k.upper(), '') for k in ['VCToolsVersion', 'WindowsSDKVersion', 'WindowsSdkDir', 'VCToolsInstallDir', 'INCLUDE', 'LIB', 'LIBPATH', 'CL', '_CL_', 'LINK', '_LINK_']}
        native = work / 'native.ini'
        bindings = {'c': tools['cl.exe']['path'], 'cpp': tools['cl.exe']['path'],
                    'c_ld': tools['link.exe']['path'], 'cpp_ld': tools['link.exe']['path'],
                    'ar': tools['lib.exe']['path'], 'windres': tools['rc.exe']['path']}
        # Override all names probed by this exact Mesa source, with the same
        # verified interpreter; its actual --version remains 3.12.10.
        bindings.update({name: str(python) for name in
                         ['python', 'python3', 'python3.10', 'python3.11', 'python3.12', 'python3.13', 'python3.14', 'python3.15', 'python3.16']})
        bindings = {name: path.replace('\\', '/') for name, path in bindings.items()}
        if any("'" in path for path in bindings.values()):
            raise ValueError('native-file path contains a quote')
        native.write_text('[binaries]\n' + ''.join(f"{name} = '{path}'\n" for name, path in bindings.items()), encoding='utf-8')
        receipt['native_binary_bindings'] = bindings
        build = work / 'build'
        meson = [python, '-m', 'mesonbuild.mesonmain']
        run([*meson, 'setup', build, source, '--native-file', native, *LOCK['meson_options']], env, receipt['commands'], timeout=300)
        configured = json.loads(run([*meson, 'introspect', '--buildoptions', build], env, receipt['commands'], capture=True))
        values = {x['name']: x['value'] for x in configured}
        for option in LOCK['meson_options']:
            if not option.startswith('-D'):
                continue
            key, expected = option[2:].split('=', 1)
            actual = values.get(key)
            expected_value = json.loads(expected) if expected in {'true', 'false', '[]'} else ([expected] if key in {'platforms', 'gallium-drivers'} else expected)
            if actual != expected_value:
                raise ValueError(f'configured Mesa option differs: {key}={actual!r}')
        if values.get('wrap_mode') != 'nodownload' or values.get('buildtype') != 'release':
            raise ValueError('Mesa wrap/build policy differs')
        receipt['configured_options'] = values
        receipt['configured_compilers'] = json.loads(run([*meson, 'introspect', '--compilers', build], env, receipt['commands'], capture=True))
        validate_compilers(receipt['configured_compilers'], tools, env['PATH'])
        receipt['configured_dependencies'] = json.loads(run([*meson, 'introspect', '--dependencies', build], env, receipt['commands'], capture=True))
        # Windows SDK synchronization.lib supplies API-set imports; it does not
        # correspond to a standalone synchronization.dll.
        permitted_dependencies = {x.removesuffix('.dll') for x in SYSTEM_DLLS} | {'synchronization'}
        for dependency in receipt['configured_dependencies']:
            if dependency.get('type') == 'internal':
                continue
            if dependency.get('name', '').lower().removesuffix('.lib') not in permitted_dependencies:
                raise ValueError(f'unexpected configured Mesa dependency: {dependency.get("name")}')
        run([tools['ninja.exe']['path'], '-C', build, '-j', jobs,
             'src/gallium/targets/libgl-gdi/opengl32.dll', 'src/gallium/targets/wgl/libgallium_wgl.dll'],
            env, receipt['commands'], timeout=1800)
        if tree_payload(source) != source_payload or tree_payload(generators) != generator_payload:
            raise ValueError('pinned Mesa source/generator tree changed during compilation')
        stamp = build / 'src' / 'git_sha1.h'
        if not regular(stamp) or stamp.read_text().strip() != '#define MESA_GIT_SHA1 ""':
            raise ValueError('Mesa source version stamp differs from the release-archive policy')
        runtime, imports = [], {}
        for name, relative in [('opengl32.dll', 'src/gallium/targets/libgl-gdi/opengl32.dll'),
                               ('libgallium_wgl.dll', 'src/gallium/targets/wgl/libgallium_wgl.dll')]:
            compiled = build / relative
            if not regular(compiled):
                raise ValueError(f'graphics output is not a regular file: {name}')
            pe_amd64_dll(compiled)
            imports[name] = run([tools['dumpbin.exe']['path'], '/dependents', compiled], env, receipt['commands'], capture=True)
            dependency_names = {x.casefold() for x in re.findall(r'^\s+([^\s]+\.dll)\s*$', imports[name], re.MULTILINE | re.IGNORECASE)}
            if not dependency_names:
                raise ValueError('could not observe graphics DLL imports')
            for dependency in dependency_names:
                if dependency not in SYSTEM_DLLS | set(LOCK['runtime_dlls']) and not re.fullmatch(r'(?:api|ext)-ms-win-[a-z0-9-]+\.dll', dependency):
                    raise ValueError(f'unrecorded non-system graphics DLL dependency: {dependency}')
            if name == 'opengl32.dll' and 'libgallium_wgl.dll' not in dependency_names:
                raise ValueError('Mesa OpenGL dispatch DLL does not import the locked WGL driver')
            target = destination / name
            installed_hash = install_runtime_library(compiled, target)
            runtime.append({'path': str(target), 'sha256': installed_hash, 'role': 'windows-software-opengl'})
        receipt.update({'status': 'PASS', 'runtime_libraries': runtime, 'pe_imports': imports})
        write_json(output, receipt)
        return receipt
    except Exception as error:
        receipt['error'] = str(error)
        write_json(output, receipt)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--destination', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    provision(args.work, args.destination, args.output, args.jobs)
