"""Synthetic adversarial tests for the gate, never application-host evidence."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import time
import unittest
from unittest import mock
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from acquire import verify_metadata
from common import (QualificationError, bounded_process, hash_tree, load_json,
                    load_sdk_json, safe_extract, sha256, validate_manifest,
                    verify_payload, write_json)
from run import isolated_environment, read_wave, validate_report, write_junit
import run as host_run


class GateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifest = load_json(ROOT / "fixtures/instruments/golden-receipt-windows-48k-256.json")

    def tearDown(self):
        self.temp.cleanup()

    def assertRefused(self, operation, *args, **kwargs):
        with self.assertRaises((QualificationError, ValueError, OSError)):
            operation(*args, **kwargs)

    def test_strict_json_rejects_duplicate_overflow_nonfinite(self):
        path = self.root / "case.json"
        for text in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1e9999}', '{"a":1,}'):
            with self.subTest(text=text):
                path.write_text(text)
                self.assertRefused(load_json, path)

    def test_sdk_trailing_comma_extension_does_not_rewrite_strings(self):
        path = self.root / "moduleinfo.json"
        path.write_text('{"name":"literal ,] and ,} with \\\" quotes", "Classes":[{"CID":"X",},],}')
        data, removed = load_sdk_json(path)
        self.assertEqual(data["name"], 'literal ,] and ,} with " quotes')
        self.assertEqual(data["Classes"], [{"CID": "X"}])
        self.assertEqual(removed, 3)
        for text in ('{"a":1,"a":2,}', '{"a":1,// comment\n}', '{"a":,}', '{,"a":1}'):
            path.write_text(text)
            self.assertRefused(load_sdk_json, path)

    def make_zip(self, entries, name="payload.zip"):
        path = self.root / name
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for key, data in entries:
                archive.writestr(key, data)
        return path

    def test_archive_traversal_platform_aliases_and_device_names(self):
        attacks = ("../escape", "/absolute", "C:/absolute", "a\\..\\escape", "a/../../escape",
                   "a//file", "a/./file", "CON.txt", "sub/nul", "trailing. ", "a\x01b")
        for index, path in enumerate(attacks):
            with self.subTest(path=path):
                archive = self.make_zip([(path, b"test")], f"bad{index}.zip")
                self.assertRefused(safe_extract, archive, self.root / f"extracted{index}")
                self.assertFalse((self.root / f"extracted{index}").exists())

    def test_archive_symlinks_case_collisions_and_prefix_collisions(self):
        symlink = zipfile.ZipInfo("target")
        symlink.create_system = 3
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        for index, entries in enumerate([[(symlink, b"outside")], [("A.txt", b"a"), ("a.txt", b"b")],
                                         [("node", b"file"), ("node/child", b"child")], [("dup", b"a"), ("dup", b"b")]]):
            with self.subTest(index=index):
                archive = self.make_zip(entries, f"bad{index}.zip")
                self.assertRefused(safe_extract, archive, self.root / f"out{index}")

    def test_archive_expansion_limits_and_existing_root(self):
        archive = self.make_zip([("large", b"0" * 10000)])
        self.assertRefused(safe_extract, archive, self.root / "file-limit", max_file_bytes=99)
        self.assertRefused(safe_extract, archive, self.root / "total-limit", max_bytes=99)
        self.assertRefused(safe_extract, archive, self.root / "ratio-limit", max_ratio=2)
        self.assertRefused(safe_extract, archive, self.root)

    def test_positive_archive_and_exact_payload_tampering(self):
        archive = self.make_zip([("bundle/Contents/module", b"authentic bytes"), ("bundle/license", b"notice")])
        extracted = safe_extract(archive, self.root / "out")
        bundle = extracted / "bundle"
        hashes = hash_tree(bundle)
        self.assertEqual(verify_payload(bundle, hashes), hashes)
        (bundle / "license").write_bytes(b"changed")
        self.assertRefused(verify_payload, bundle, hashes)
        (bundle / "license").write_bytes(b"notice")
        (bundle / "extra").write_bytes(b"unreviewed")
        self.assertRefused(verify_payload, bundle, hashes)
        (bundle / "extra").unlink()
        (bundle / "license").unlink()
        self.assertRefused(verify_payload, bundle, hashes)

    def metadata(self):
        m = self.manifest
        return {"artifact": {"id": m["artifact"]["id"], "name": m["artifact"]["name"], "expired": False,
                             "digest": "sha256:" + m["artifact"]["sha256"],
                             "workflow_run": {"id": m["artifact"]["run_id"], "head_sha": m["source"]["sha"]}},
                "run": {"id": m["artifact"]["run_id"], "head_sha": m["source"]["sha"], "status": "completed", "conclusion": "success",
                        "repository": {"full_name": m["source"]["repository"]}},
                "commit": {"sha": m["source"]["sha"], "tree": {"sha": m["source"]["tree"]}}}

    def test_producer_identity_rejects_stale_failed_expired_substituted(self):
        self.assertEqual(verify_metadata(self.manifest, self.metadata())["producer_conclusion"], "success")
        changes = [("artifact", "id", 1), ("artifact", "name", "other"), ("artifact", "expired", True),
                   ("artifact", "digest", "sha256:" + "0" * 64), ("run", "head_sha", "0" * 40),
                   ("run", "conclusion", "failure"), ("run", "status", "in_progress")]
        for object_name, key, value in changes:
            data = self.metadata()
            data[object_name][key] = value
            self.assertRefused(verify_metadata, self.manifest, data)
        data = self.metadata()
        data["commit"]["tree"]["sha"] = "0" * 40
        self.assertRefused(verify_metadata, self.manifest, data)

    def test_case_contract_rejects_unpinned_and_invalid_stimuli(self):
        validate_manifest(self.manifest)
        mutations = [("source", "sha", "main"), ("artifact", "sha256", ""), ("plugin", "class_id", "123"),
                     ("expected", "audio_abs_tolerance", -1), ("input_signal", "amplitude", float("nan"))]
        for object_name, key, value in mutations:
            case = copy.deepcopy(self.manifest)
            case[object_name][key] = value
            self.assertRefused(validate_manifest, case)
        for frame in (-1, self.manifest["frame_count"]):
            case = copy.deepcopy(self.manifest)
            case["stimuli"][0]["frame"] = frame
            self.assertRefused(validate_manifest, case)
        case = copy.deepcopy(self.manifest)
        case["stimuli"] = [{"frame": 256, "type": "parameter", "id": "204", "value": .25}]
        validate_manifest(case)
        case["stimuli"][0]["frame"] = 257
        self.assertRefused(validate_manifest, case)

    def synthetic_report(self):
        case = copy.deepcopy(self.manifest)
        case["case_id"] = "SYNTHETIC-unit-test-only"
        case["invocation_id"] = "fresh-invocation"
        case["module_path"] = str(self.root / "actual.vst3")
        case["native_session_path"] = str(self.root / "session.els")
        Path(case["module_path"]).mkdir(exist_ok=True)
        Path(case["native_session_path"]).write_bytes(b"SYNTHETIC native-session placeholder for verifier unit test")
        wav = self.root / "audio.wav"
        with wave.open(str(wav), "wb") as output:
            output.setnchannels(2)
            output.setsampwidth(2)
            output.setframerate(48000)
            output.writeframes(b"".join(struct.pack("<hh", value, value) for value in
                                         (int(1000 * math.sin(i * .1)) for i in range(case["frame_count"])) ))
        measured, _ = read_wave(wav)
        configured = {p["id"]: p["value"] for p in case["parameters"]}
        report = {"schema_version": 1, "case_id": case["case_id"], "invocation_id": case["invocation_id"],
                  "host": "element", "phase": "save", "status": "PASS", "loaded_module_path": case["module_path"],
                  "plugin": {**case["plugin"], "parameters": [{**p, "value": configured[p["id"]]} for p in case["plugin"]["parameters"]]},
                  "native_session_path": case["native_session_path"], "topology": {"synthetic_only": True},
                  "audio": {**measured, "wav_path": str(wav), "native_process_calls": case["frame_count"] // case["block_size"],
                            "native_processed_frames": case["frame_count"]},
                  "checks": {name: {"status": "PASS", "detail": "SYNTHETIC checker test"} for name in
                             ("discovery", "identity", "processing", "parameters", "state", "topology", "editor")}}
        final_values = {**configured, **{event["id"]: event["value"] for event in case["stimuli"] if event["type"] == "parameter"}}
        report["parameter_observation_phase"] = "before_render"
        report["post_render_plugin"] = {"parameters": [{**p, "value": final_values[p["id"]]} for p in case["plugin"]["parameters"]]}
        return case, report

    def test_report_rejects_scan_only_stale_path_nonce_class_and_parameter(self):
        case, report = self.synthetic_report()
        checked, _ = validate_report(report, case, "element", "save", self.root)
        self.assertEqual(checked["status"], "PASS")
        mutations = [("invocation_id", "stale"), ("loaded_module_path", str(self.root / "different.vst3")),
                     ("topology", None), ("native_session_path", str(self.root / "absent.els"))]
        for key, value in mutations:
            bad = copy.deepcopy(report)
            bad[key] = value
            self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        for key in ("processing", "state", "topology"):
            bad = copy.deepcopy(report)
            bad["checks"][key]["status"] = "SKIP"
            self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        for key in ("class_id", "controller_id", "name"):
            bad = copy.deepcopy(report)
            bad["plugin"][key] = "substitute"
            self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        bad = copy.deepcopy(report)
        bad["plugin"]["parameters"][0]["id"] = "999"
        self.assertRefused(validate_report, bad, case, "element", "save", self.root)

    def test_malformed_json_shapes_produce_contract_failures(self):
        for malformed in ([], None, "not an object"):
            with self.assertRaises(QualificationError):
                validate_manifest(malformed)
        for key in ("source", "artifact", "plugin", "channels", "expected", "input_signal", "payload"):
            case = copy.deepcopy(self.manifest)
            case[key] = []
            with self.subTest(manifest_field=key), self.assertRaises(QualificationError):
                validate_manifest(case)
        for key in ("stimuli", "negative_controls", "parameters"):
            case = copy.deepcopy(self.manifest)
            case[key] = [[]]
            with self.subTest(manifest_array=key), self.assertRaises(QualificationError):
                validate_manifest(case)
        case, report = self.synthetic_report()
        for malformed in ([], None, "not an object"):
            with self.assertRaises(QualificationError):
                validate_report(malformed, case, "element", "save", self.root)
        for key in ("checks", "plugin", "audio", "post_render_plugin", "loaded_module_path", "native_session_path", "status"):
            bad = copy.deepcopy(report)
            bad[key] = []
            with self.subTest(report_field=key), self.assertRaises(QualificationError):
                validate_report(bad, case, "element", "save", self.root)
        bad = copy.deepcopy(report)
        bad["plugin"]["parameters"] = [[]]
        with self.assertRaises(QualificationError):
            validate_report(bad, case, "element", "save", self.root)

    def test_runtime_path_may_name_only_bundle_or_exact_declared_binary(self):
        case, report = self.synthetic_report()
        binary = Path(case["module_path"]) / case["module_binary"]
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"SYNTHETIC binary-path observation only")
        report["loaded_module_path"] = str(binary)
        checked, _ = validate_report(report, case, "element", "save", self.root)
        self.assertEqual(checked["loaded_path_kind"], "declared_binary")
        self.assertEqual(checked["loaded_module_path"], str(binary))
        for wrong in (binary.with_name("substitute.vst3"), binary.parent, Path(str(binary) + ".old")):
            report["loaded_module_path"] = str(wrong)
            with self.subTest(path=wrong), self.assertRaises(QualificationError):
                validate_report(report, case, "element", "save", self.root)

    def synthetic_active_setup(self, phase):
        case, report = self.synthetic_report()
        case["state_setup"] = "one_silent_processing_block"
        case["state_setup_rationale"] = "Synthetic checker test only; no native host is qualified."
        report["phase"] = phase
        wav = self.root / "synthetic-setup.wav"
        with wave.open(str(wav), "wb") as output:
            output.setnchannels(2)
            output.setsampwidth(2)
            output.setframerate(48000)
            output.writeframes(b"\0" * (case["block_size"] * 4))
        measured, _ = read_wave(wav)
        report["state_setup"] = {
            "mode": case["state_setup"],
            "timing": "before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification",
            "native_process_calls_before": 0, "native_process_calls_after": 1,
            "parameters_before": copy.deepcopy(report["plugin"]["parameters"]),
            "input_peak": 0, "midi_event_count": 0, "stimulus_parameter_event_count": 0,
            "audio": {**measured, "wav_path": str(wav), "native_process_calls": 1,
                      "native_processed_frames": case["block_size"]},
            "order": (["initial_parameters_verified", "silent_native_callback", "native_session_saved", "primary_render"]
                      if phase == "save" else ["native_session_loaded", "restored_parameters_verified", "silent_native_callback", "primary_render"])}
        return case, report

    def test_active_state_setup_is_separate_measured_block(self):
        for phase in ("save", "restore"):
            case, report = self.synthetic_active_setup(phase)
            validate_manifest(case)
            checked, _ = validate_report(report, case, "element", phase, self.root)
            self.assertEqual(checked["state_setup"]["measured_audio"]["frames"], 256)
            self.assertEqual(checked["measured_audio"]["frames"], 96000)

    def test_setup_cannot_mask_pre_callback_restore_failure_or_wrong_order(self):
        case, report = self.synthetic_active_setup("restore")
        mutations = (("native_process_calls_before", 1), ("native_process_calls_after", 2),
                     ("midi_event_count", 1), ("stimulus_parameter_event_count", 1), ("input_peak", .1),
                     ("timing", "before_native_save"),
                     ("order", ["native_session_loaded", "silent_native_callback", "restored_parameters_verified", "primary_render"]),
                     ("order", ["native_session_loaded", "parameters_reapplied", "restored_parameters_verified", "silent_native_callback", "primary_render"]))
        for field, value in mutations:
            bad = copy.deepcopy(report)
            bad["state_setup"][field] = value
            with self.subTest(field=field), self.assertRaises(QualificationError):
                validate_report(bad, case, "element", "restore", self.root)
        bad = copy.deepcopy(report)
        bad["state_setup"]["parameters_before"][-1]["value"] = .1
        self.assertRefused(validate_report, bad, case, "element", "restore", self.root)
        bad = copy.deepcopy(report)
        bad["state_setup"]["audio"]["native_processed_frames"] = 512
        self.assertRefused(validate_report, bad, case, "element", "restore", self.root)

    def test_setup_cannot_reuse_main_audio_or_enter_a_stopped_fixture(self):
        case, report = self.synthetic_active_setup("save")
        bad = copy.deepcopy(report)
        bad["state_setup"]["audio"]["wav_path"] = bad["audio"]["wav_path"]
        self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        del case["state_setup"]
        self.assertRefused(validate_report, report, case, "element", "save", self.root)

    def test_setup_audio_must_belong_to_its_fresh_process_phase(self):
        case, report = self.synthetic_active_setup("restore")
        phase = self.root / "restore"
        phase.mkdir()
        primary = phase / "audio.wav"
        primary.write_bytes(Path(report["audio"]["wav_path"]).read_bytes())
        report["audio"]["wav_path"] = str(primary)
        with self.assertRaisesRegex(QualificationError, "setup specimen is reused or outside its phase"):
            validate_report(report, case, "element", "restore", phase)

    def test_fresh_restore_cannot_read_save_settings_or_reuse_save_audio(self):
        """Synthetic process fixture attacks the real orchestration boundary.

        It is deliberately not application-host evidence. Acquisition/build
        provenance have separate adversarial tests; this fixture reaches the
        fresh-process state comparison with a reused, otherwise valid WAV.
        """
        _, template = self.synthetic_report()
        manifest = copy.deepcopy(self.manifest)
        manifest["case_id"] = "SYNTHETIC-isolation-and-wave-substitution"
        manifest["platform"] = "windows-x64" if sys.platform == "win32" else "linux-x86_64"
        specimen = Path(template["audio"]["wav_path"]).read_bytes()
        output = self.root / "qualification"
        seen_roots = []
        save_wave = output / "save" / "audio.wav"

        def simulated_process(command, *, cwd, log_path, timeout, env):
            case = load_json(command[command.index("--mhac-case") + 1])
            phase = command[command.index("--mhac-phase") + 1]
            sentinel = Path(env["HOME"]) / "plugin-settings-sentinel"
            self.assertFalse(sentinel.exists(), "restore inherited save's plugin settings")
            sentinel.write_text("synthetic settings that cannot restore native state")
            seen_roots.append(env["MHAC_QUALIFICATION_ROOT"])
            if phase == "save":
                Path(case["native_session_path"]).write_bytes(b"SYNTHETIC native state")
                save_wave.write_bytes(specimen)
            report = copy.deepcopy(template)
            report.update(case_id=case["case_id"], invocation_id=case["invocation_id"], phase=phase,
                          loaded_module_path=case["module_path"], native_session_path=case["native_session_path"])
            report["audio"]["wav_path"] = str(save_wave)
            write_json(command[command.index("--mhac-output") + 1], report)
            return {"returncode": 0, "timed_out": False, "pid": len(seen_roots), "elapsed_seconds": 0}

        with mock.patch.object(host_run, "verify_host_receipt", return_value=Path(sys.executable)), \
             mock.patch.object(host_run, "acquire", return_value={"module_path": template["loaded_module_path"]}), \
             mock.patch.object(host_run, "verify_payload"), \
             mock.patch.object(host_run, "bounded_process", side_effect=simulated_process):
            receipt = {"element_trace_profile": "editor",
                       "editor_trace_source": {"spec_sha256": sha256(ROOT / "adapters" / "element" / "editor_trace_spec.json")}}
            result = host_run.run_case(manifest, "element", receipt, output)
        self.assertEqual(len(seen_roots), 2)
        self.assertNotEqual(seen_roots[0], seen_roots[1])
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("audio specimen escapes output directory", result["reason"])
        self.assertEqual(load_json(output / "result.json")["status"], "FAIL")
        self.assertIn('failures="1"', (output / "junit.xml").read_text())

    def test_report_metrics_are_recomputed_from_actual_audio(self):
        case, report = self.synthetic_report()
        bad = copy.deepcopy(report)
        bad["audio"]["rms"] = .9
        self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        with wave.open(report["audio"]["wav_path"], "wb") as output:
            output.setnchannels(2); output.setsampwidth(2); output.setframerate(48000)
            output.writeframes(b"\0" * (case["frame_count"] * 4))
        bad["audio"]["rms"] = bad["audio"]["peak"] = 0
        self.assertRefused(validate_report, bad, case, "element", "save", self.root)

    def test_initial_blocked_report_cannot_conceal_native_crash(self):
        """Reproduce the observed Bespoke Windows 0xC0000005 classification bug."""
        _, template = self.synthetic_report()
        manifest = copy.deepcopy(self.manifest)
        manifest["case_id"] = "SYNTHETIC-initial-blocked-then-crash"
        manifest["platform"] = "windows-x64" if sys.platform == "win32" else "linux-x86_64"
        for index, returncode in enumerate((3221225477, -11, 7, 2)):
            def simulated_process(command, *, cwd, log_path, timeout, env):
                case = load_json(command[command.index("--mhac-case") + 1])
                report = {"schema_version": 1, "case_id": case["case_id"],
                          "invocation_id": case["invocation_id"], "host": "bespoke",
                          "phase": "save", "status": "BLOCKED", "detail": "SYNTHETIC startup not completed",
                          "checks": {name: {"status": "BLOCKED", "detail": "not yet executed"}
                                     for name in host_run.REQUIRED_CHECKS + ("editor",)}}
                write_json(command[command.index("--mhac-output") + 1], report)
                native_data = Path(env["BESPOKE_DATA_DIR"])
                native_data.mkdir(parents=True, exist_ok=True)
                (native_data / "crash_2026-11-29_16-44.txt").write_text("SYNTHETIC crash diagnostic")
                return {"returncode": returncode, "timed_out": False, "pid": 123, "elapsed_seconds": .5}

            output = self.root / f"crash-{index}"
            with self.subTest(returncode=returncode), \
                 mock.patch.object(host_run, "verify_host_receipt", return_value=Path(sys.executable)), \
                 mock.patch.object(host_run, "acquire", return_value={"module_path": template["loaded_module_path"]}), \
                 mock.patch.object(host_run, "verify_payload"), \
                 mock.patch.object(host_run, "bounded_process", side_effect=simulated_process):
                result = host_run.run_case(manifest, "bespoke", {"element_trace_profile": "none"}, output)
            expected = "BLOCKED" if returncode == 2 else "FAIL"
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["phases"]["save"]["status"], expected)
            self.assertEqual(result["phases"]["save"]["process"]["returncode"], returncode)
            retained = result["phases"]["save"]["process"]["native_crash_diagnostics"]
            self.assertEqual(retained["files"][0]["status"], "RETAINED")
            self.assertTrue(Path(retained["files"][0]["path"]).resolve().is_relative_to((output / "save" / "native-crash").resolve()))
            if expected == "FAIL":
                self.assertIn("abnormal or contradictory exit", result["reason"])
                self.assertEqual(result["phases"]["save"]["adapter_report_status"], "BLOCKED")
                self.assertIn('failures="1"', (output / "junit.xml").read_text())

    def test_editor_optional_status_is_preserved_and_required_editor_blocks(self):
        case, report = self.synthetic_report()
        report["checks"]["editor"] = {"status": "BLOCKED", "detail": "No custom editor"}
        checked, _ = validate_report(report, case, "element", "save", self.root)
        self.assertEqual(checked["checks"]["editor"], "BLOCKED")
        case["required_checks"].append("editor")
        self.assertRefused(validate_report, report, case, "element", "save", self.root)

    def test_native_callback_count_and_active_automation_must_be_witnessed(self):
        case, report = self.synthetic_report()
        for key, value in (("native_process_calls", 0), ("native_processed_frames", 0)):
            bad = copy.deepcopy(report)
            bad["audio"][key] = value
            self.assertRefused(validate_report, bad, case, "element", "save", self.root)
        bad = copy.deepcopy(report)
        bad["post_render_plugin"]["parameters"][-1]["value"] = .1
        self.assertRefused(validate_report, bad, case, "element", "save", self.root)

    def test_hashing_rejects_special_files(self):
        self.assertRefused(sha256, Path(os.devnull))

    def test_wave_nonfinite_and_truncated_data_fail(self):
        path = self.root / "nonfinite.wav"
        fmt = struct.pack("<HHIIHH", 3, 1, 48000, 192000, 4, 32)
        payload = struct.pack("<f", float("nan"))
        body = b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(payload)) + payload
        path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
        self.assertRefused(read_wave, path)
        path.write_bytes(path.read_bytes()[:-1])
        self.assertRefused(read_wave, path)

    def test_runtime_environment_does_not_expose_tokens_or_user_settings(self):
        os.environ["GH_TOKEN"] = "synthetic-sentinel"
        try:
            environment = isolated_environment(self.root / "settings")
        finally:
            del os.environ["GH_TOKEN"]
        self.assertNotIn("GH_TOKEN", environment)
        self.assertTrue(Path(environment["HOME"]).resolve().is_relative_to(self.root.resolve()))
        self.assertTrue(Path(environment["APPDATA"]).resolve().is_relative_to(self.root.resolve()))
        self.assertRefused(isolated_environment, self.root / "evil", {"GH_TOKEN": "sentinel"})

    def test_bounded_process_timeout_and_crash_have_adverse_receipts(self):
        result = bounded_process([sys.executable, "-c", "import time; time.sleep(30)"], cwd=self.root,
                                 log_path=self.root / "hang.log", timeout=.15)
        self.assertTrue(result["timed_out"])
        self.assertNotEqual(result["returncode"], 0)
        self.assertLess(result["elapsed_seconds"], 5)
        crash = bounded_process([sys.executable, "-c", "import os; os._exit(7)"], cwd=self.root,
                                log_path=self.root / "crash.log", timeout=5)
        self.assertFalse(crash["timed_out"])
        self.assertEqual(crash["returncode"], 7)

    def test_successful_parent_cannot_leave_background_child(self):
        marker = self.root / "escaped-child.txt"
        child = f"import time,pathlib; time.sleep(1); pathlib.Path({str(marker)!r}).write_text('escaped')"
        parent = "import subprocess,sys; subprocess.Popen([sys.executable, '-c', " + repr(child) + "]); print('parent exit')"
        result = bounded_process([sys.executable, "-c", parent], cwd=self.root,
                                 log_path=self.root / "children.log", timeout=5)
        self.assertEqual(result["returncode"], 0)
        time.sleep(1.25)
        self.assertFalse(marker.exists(), "background child survived process containment")

    def test_junit_cannot_hide_aggregate_failure(self):
        path = self.root / "junit.xml"
        write_junit(path, {"host": "synthetic", "case_id": "test", "status": "FAIL", "reason": "state differs",
                           "phases": {"save": {"status": "PASS"}, "restore": {"status": "PASS"}}})
        self.assertIn('failures="1"', path.read_text())
        self.assertIn("state differs", path.read_text())


if __name__ == "__main__":
    unittest.main()
