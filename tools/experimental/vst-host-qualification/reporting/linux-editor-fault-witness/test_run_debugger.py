import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from run_debugger import debugger_command, observe, PREFIX, debugger_environment, preflight_command, verify_preflight, PREFLIGHT_MARKER


class TestRunner(unittest.TestCase):
    def test_argument_boundaries(self):
        cmd = debugger_command('/usr/bin/gdb', '/a b/host', '/a b/case.json', '/a b/report.json', '/a b/helper.py')
        self.assertEqual(cmd[-7:], ['/a b/host', '--mhac-case', '/a b/case.json', '--mhac-output', '/a b/report.json', '--mhac-phase', 'save'])
        self.assertLess(cmd.index('set auto-load off'), cmd.index('--args'))
        self.assertIn('set debuginfod enabled off', cmd)

    def test_debugger_environment_and_preflight(self):
        original = {'DISPLAY': ':1', 'LD_LIBRARY_PATH': '/host lib:/other', 'PYTHONHOME': '/host python', 'PYTHONPATH': ''}
        env, commands = debugger_environment(original)
        self.assertEqual(env, {'DISPLAY': ':1'})
        self.assertEqual(commands, ['-ex', 'set environment LD_LIBRARY_PATH = /host lib:/other',
                                    '-ex', 'set environment PYTHONHOME = /host python',
                                    '-ex', 'set environment PYTHONPATH = '])
        self.assertEqual(len(original), 4)
        cmd = debugger_command('/usr/bin/gdb', '/host', '/case', '/report', '/helper', commands)
        self.assertLess(cmd.index(commands[1]), cmd.index('run'))
        self.assertIn('thread apply all backtrace 12', cmd)
        self.assertNotIn('run', preflight_command('/usr/bin/gdb'))
        for value in ('a\nb', 'a\rb', ' a', 'a ', 'a\x00b', 'a\x7fb'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                debugger_environment({'LD_LIBRARY_PATH': value})
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'preflight.log'
            good = {'timed_out': False, 'returncode': 0}
            path.write_text(PREFLIGHT_MARKER + '\n')
            verify_preflight(path, good)
            for process in [dict(good, returncode=1), dict(good, timed_out=True)]:
                with self.assertRaises(ValueError):
                    verify_preflight(path, process)
            for output in ['', PREFLIGHT_MARKER + '\n' + PREFLIGHT_MARKER, 'error\n' + PREFLIGHT_MARKER, 'x'*65537]:
                path.write_text(output)
                with self.assertRaises(ValueError):
                    verify_preflight(path, good)

    def test_log_refusals(self):
        # Classifier is separately tested by the existing witness suite.
        stub = types.SimpleNamespace(classify=lambda o: o.get('status'))
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, {'linux_editor_fault': stub}):
            path = Path(d) / 'log'
            module = Path(d) / 'actual.so'
            good = {'schema_version': 1, 'qualification_status_unchanged': True,
                    'status': 'MATCHED_NULL_DEREFERENCE', 'mapping': {'path': str(module)}}
            line = PREFIX + json.dumps(good)
            process = {'timed_out': False, 'returncode': 0}
            path.write_text(line + '\n')
            self.assertEqual(observe(path, process, module), good)
            for bad in ['', line + '\n' + line, PREFIX + '{', PREFIX + json.dumps(dict(good, qualification_status_unchanged=False)),
                        PREFIX + json.dumps(dict(good, mapping={'path': str(module) + '.wrong'}))]:
                with self.subTest(bad=bad):
                    path.write_text(bad)
                    with self.assertRaises(ValueError):
                        observe(path, process, module)
            path.write_text(line)
            for bad_process in [dict(process, timed_out=True), dict(process, returncode=1)]:
                with self.assertRaises(ValueError):
                    observe(path, bad_process, module)


if __name__ == '__main__':
    unittest.main()
