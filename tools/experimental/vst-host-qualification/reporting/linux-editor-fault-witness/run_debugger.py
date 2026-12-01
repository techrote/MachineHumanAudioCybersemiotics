"""One diagnostic Bespoke save under GDB; never an application PASS."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE = ROOT / 'fixtures/instruments/polyphoneme-default-score-linux-native-initial-midi.json'
FIXTURE_BLOB = '06cb87ce96885fb72db69dab36871980877940c7'
MODULE_SHA = '51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033'
PREFIX = 'MHAC_EDITOR_FAULT_JSON '


DEBUGGER_CONFLICT_KEYS = ('LD_LIBRARY_PATH', 'PYTHONHOME', 'PYTHONPATH')
PREFLIGHT_MARKER = 'MHAC_GDB_PYTHON_READY'


def debugger_environment(inferior_env):
    """Keep host runtime paths out of GDB's embedded system Python."""
    env = dict(inferior_env)
    commands = []
    for key in DEBUGGER_CONFLICT_KEYS:
        if key not in env:
            continue
        value = env.pop(key)
        if not isinstance(value, str) or value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError('unsafe GDB inferior environment value: ' + key)
        commands.extend(['-ex', 'set environment ' + key + ' = ' + value])
    return env, commands


def preflight_command(gdb):
    return [str(gdb), '--nx', '--nh', '--batch',
            '-iex', 'set auto-load off', '-iex', 'set debuginfod enabled off',
            '-ex', "python import hashlib, json, os, pathlib, struct, math; hashlib.sha256(b'').digest(); hashlib.blake2b(b'').digest(); hashlib.blake2s(b'').digest(); print('MHAC_GDB_PYTHON_READY')"]


def verify_preflight(log, process):
    if process['timed_out'] or process['returncode'] != 0:
        raise ValueError('GDB embedded Python preflight failed')
    with Path(log).open('rb') as f:
        raw = f.read(65537)
    if len(raw) > 65536 or raw.decode('utf-8', errors='replace').splitlines() != [PREFLIGHT_MARKER]:
        raise ValueError('GDB embedded Python preflight output invalid')


def debugger_command(gdb, executable, case, report, helper, inferior_commands=()):
    helper = str(helper)
    trace = str(HERE / 'runloop_trace.py')
    return [str(gdb), '--nx', '--nh', '--batch',
            '-iex', 'set auto-load off', '-iex', 'set debuginfod enabled off',
            '-ex', 'set startup-with-shell off', '-ex', 'set disable-randomization off',
            '-ex', 'handle SIGSEGV stop print nopass', *inferior_commands,
            '-ex', f'python exec(compile(open({trace!r}, "rb").read(), {trace!r}, "exec"), {{"__name__": "__main__"}})',
            '-ex', 'run',
            '-ex', f'python exec(compile(open({helper!r}, "rb").read(), {helper!r}, "exec"))',
            '-ex', 'thread apply all backtrace 12', '--args', str(executable),
            '--mhac-case', str(case), '--mhac-output', str(report), '--mhac-phase', 'save']


def observe(log, process, module):
    from linux_editor_fault import classify
    if process['timed_out'] or process['returncode'] != 0:
        raise ValueError('debugger timeout or abnormal exit; see raw log')
    with Path(log).open('rb') as f:
        raw = f.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('debugger log exceeds observation bound')
    lines = [line[len(PREFIX):] for line in raw.decode('utf-8', errors='replace').splitlines()
             if line.startswith(PREFIX)]
    if len(lines) != 1:
        raise ValueError('expected exactly one debugger observation')
    item = json.loads(lines[0])
    if (not isinstance(item, dict) or item.get('qualification_status_unchanged') is not True
            or item.get('schema_version') != 1):
        raise ValueError('invalid diagnostic observation')
    if (item.get('status') != 'MATCHED_NULL_DEREFERENCE' or classify(item) != item['status']
            or Path(item.get('mapping', {}).get('path', '')).resolve() != Path(module).resolve()):
        raise ValueError('fault not matched to exact acquired module')
    return item


def main():
    sys.path.insert(0, str(ROOT / 'orchestration'))
    from acquire import acquire
    from common import bounded_process, load_json, require, sha256, validate_manifest, verify_payload, write_json
    from diagnostics import collect_bespoke_crash_text
    from run import isolated_environment, verify_host_receipt
    from runtime_libraries import apply_runtime_environment
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host-receipt', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    result = {'schema_version': 1, 'status': 'UNCONFIRMED', 'scope': 'debugger-only',
              'native_qualification': 'NOT-RUN', 'runloop_trace_status': 'UNCONFIRMED',
              'historical_native_failure': 'retained',
              'historical_artifact_id': 15328317411, 'promotion_authorized': False}
    try:
        require(sys.platform == 'linux' and os.environ.get('DISPLAY'), 'Linux graphical session required')
        gdb = shutil.which('gdb')
        require(gdb is not None, 'GDB unavailable')
        data = FIXTURE.read_bytes()
        require(hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == FIXTURE_BLOB,
                'historical fixture changed')
        manifest = load_json(FIXTURE)
        validate_manifest(manifest)
        receipt = load_json(args.host_receipt)
        executable = verify_host_receipt(receipt, 'bespoke')
        result['host_receipt_sha256'] = sha256(args.host_receipt)
        acquisition = acquire(manifest, output / 'input')
        result['acquisition'] = acquisition
        require(acquisition['module_binary_sha256'] == MODULE_SHA, 'historical module changed')
        case = dict(manifest, invocation_id=str(uuid.uuid4()), module_path=acquisition['module_path'],
                    native_session_path=str(output / 'audition.bsk'))
        result['invocation_id'] = case['invocation_id']
        case_path, report_path, log = output / 'case.json', output / 'adapter.json', output / 'debugger.log'
        write_json(case_path, case)
        env = isolated_environment(output / 'isolated', receipt.get('environment'))
        env['BESPOKE_DATA_DIR'] = str(output / 'isolated/bespoke')
        apply_runtime_environment(env, receipt)
        debugger_env, inferior_commands = debugger_environment(env)
        cwd = receipt.get('working_directory', str(executable.parent))
        preflight_log = output / 'debugger-preflight.log'
        result['debugger_preflight'] = bounded_process(preflight_command(gdb), cwd=cwd,
                                                       log_path=preflight_log, timeout=15, env=debugger_env)
        verify_preflight(preflight_log, result['debugger_preflight'])
        command = debugger_command(gdb, executable, case_path, report_path, HERE / 'linux_editor_fault.py', inferior_commands)
        result['process'] = bounded_process(command, cwd=receipt.get('working_directory', str(executable.parent)),
                                            log_path=log, timeout=120, env=debugger_env)
        result['native_crash_diagnostics'] = collect_bespoke_crash_text(env, output)
        verify_payload(acquisition['module_path'], manifest['payload'])
        if report_path.is_file():
            result['adapter_report_sha256'] = sha256(report_path)
        result['observation'] = observe(log, result['process'], acquisition['module_binary'])
        result['status'] = 'MATCHED_NULL_DEREFERENCE'
        from runloop_trace import verify_trace
        with log.open('rb') as f:
            raw = f.read(8 * 1024 * 1024 + 1)
        require(len(raw) <= 8 * 1024 * 1024, 'trace log too large')
        trace = verify_trace(raw.decode('utf-8', errors='replace'))
        require(trace[0].get('base') == result['observation']['pc'] - result['observation']['elf_vaddr'],
                'probe base does not match native fault mapping')
        result['runloop_trace'] = trace
        result['runloop_trace_status'] = 'MATCHED_PRE_INIT_EMPTY_FACTORY_SLOT'
    except Exception as exc:
        result['reason'] = str(exc)
    write_json(output / 'debugger-receipt.json', result)
    print(json.dumps({'status': result['status'], 'reason': result.get('reason'), 'native_qualification': 'NOT-RUN'}))
    return 0 if (result['status'] == 'MATCHED_NULL_DEREFERENCE' and
                 result['runloop_trace_status'] == 'MATCHED_PRE_INIT_EMPTY_FACTORY_SLOT') else 1


if __name__ == '__main__':
    raise SystemExit(main())
