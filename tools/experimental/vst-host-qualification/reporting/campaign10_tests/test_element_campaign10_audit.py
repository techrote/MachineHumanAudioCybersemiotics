"""Synthetic adversarial boundaries for the separate campaign-010 Element reader.

These data-only tests do not supply native application or graphical evidence.
"""
import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit_element_campaign10 as audit

PLATFORM = "linux-x86_64"
OLD, NEW = audit.EXPECTED_POLY[PLATFORM]
ROOT_TEXT = "_NET_SUPPORTING_WM_CHECK(WINDOW): window id # 0x40000b\n_OPENBOX_PID(CARDINAL) = 321\n"
CHILD_TEXT = '_NET_SUPPORTING_WM_CHECK(WINDOW): window id # 0x40000b\n_NET_WM_NAME(UTF8_STRING) = "Openbox"\n'
ATOM_TEXT = "240\tWM_PROTOCOLS\n241\tWM_DELETE_WINDOW\n242\tWM_TAKE_FOCUS\n"


def archive_reader(mapping):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for key, value in mapping.items():
            archive.writestr(key, value)
    stream.seek(0)
    archive = zipfile.ZipFile(stream)
    return archive, audit.frozen.Members(archive, "")


def setup_fixture(case=NEW):
    payload = b"\0" * (256 * 2 * 4)
    wav = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(payload), b"WAVE",
                      b"fmt ", 16, 3, 2, 48000, 384000, 8, 32, b"data", len(payload)) + payload
    values = {item["id"]: item["value"] for item in case["parameters"]}
    setup = {
        "mode": case["state_setup"], "timing": "before_native_save",
        "order": list(audit.frozen.ORDERS["save"]),
        "native_process_calls_before": 0, "native_process_calls_after": 1,
        "parameters_before": [{**item, "value": values[item["id"]]} for item in case["plugin"]["parameters"]],
        "input_peak": 0, "midi_event_count": 0, "stimulus_parameter_event_count": 0,
        "audio": {"frames": 256, "channels": 2, "sample_rate": 48000.0, "finite": True,
                  "rms": 0, "peak": 0, "input_peak": 0, "native_process_calls": 1,
                  "native_processed_frames": 256, "native_input_midi_events": 0,
                  "wav_path": "/case/save/state-setup/render.wav"},
    }
    if case["state_setup"] == audit.NATIVE_INITIAL_SETUP:
        setup.update(native_input_midi_total_count=0, native_input_midi_messages=[], native_input_midi_overflow=False)
    return setup, {"campaign/case/save/state-setup/render.wav": wav}


def cleanup_fixture():
    return {
        "subreaper": {"enabled": True, "previously_enabled": False, "scope": "this process's descendants only"},
        "descendant_cleanup": {"status": "PASS", "elapsed_seconds": .02, "observed": [], "remaining_pids": []},
    }


def graphical_fixture():
    directory = "startup-display"
    root = audit.ppath("/tmp/work/host-evidence/" + directory, PLATFORM)
    tools = {name: {"path": "/usr/bin/" + name, "sha256": "a" * 64}
             for name in ("openbox", "xprop", "xlsatoms")}
    root_command = [tools["xprop"]["path"], "-root", "_NET_SUPPORTING_WM_CHECK", "_OPENBOX_PID"]
    child_command = [tools["xprop"]["path"], "-id", "0x40000b", "_NET_SUPPORTING_WM_CHECK", "_NET_WM_NAME"]
    atoms_command = [tools["xlsatoms"]["path"], "-name", "WM_PROTOCOLS",
                     "-name", "WM_DELETE_WINDOW", "-name", "WM_TAKE_FOCUS"]
    texts = ["Openbox synthetic-test\n", "no existing WM\n", ROOT_TEXT, CHILD_TEXT, ATOM_TEXT,
             ROOT_TEXT, CHILD_TEXT, ATOM_TEXT]
    commands = [[tools["openbox"]["path"], "--version"], root_command,
                root_command, child_command, atoms_command, root_command, child_command, atoms_command]
    files, probes = {}, []
    for index, (command, text) in enumerate(zip(commands, texts)):
        name, data = "probe-%03d.log" % index, text.encode()
        files[directory + "/" + name] = data
        probes.append({"command": command, "pid": 500 + index, "returncode": 0, "timed_out": False,
                       "elapsed_seconds": .001, "log": str(root / name), "byte_size": len(data),
                       "sha256": audit.digest(data)})
    argv = ["python", "tools/experimental/vst-host-qualification/orchestration/startup_probe.py",
            "--host", "element", "--host-receipt", "host-evidence/host-build.json",
            "--output", "host-evidence/startup", "--timeout", "90"]
    observed = {"manager_pid": 321, "support_window": "0x40000b", "manager_name": "Openbox",
                "existing_atoms": {"WM_PROTOCOLS": 240, "WM_DELETE_WINDOW": 241, "WM_TAKE_FOCUS": 242},
                "root_child_self_reference": True, "live_executable": "/usr/bin/openbox"}
    report = {
        "schema_version": 1, "status": "PASS", "environment_status": "PASS", "qualification_credit": False,
        "promotion_authorized": False, "elapsed_seconds": 1.0, "tools": tools,
        "config": {"path": str(root / "openbox-rc.xml"), "sha256": audit.digest(audit.EXPECTED_OPENBOX_CONFIG)},
        "window_manager": {"pid": 321, "log": str(root / "window-manager.log"), "byte_size": 0,
                           "sha256": audit.digest(b""), "command": [
                               "/usr/bin/openbox", "--sm-disable", "--config-file", str(root / "openbox-rc.xml")]},
        "cleanup": {"status": "PASS", "pid": 321, "returncode": -15,
                    "forced_kill": False, "scope": "owned manager process group"},
        **cleanup_fixture(),
        "wrapped_environment_policy": "inherited unchanged",
        "window_manager_environment_policy": "explicit sanitized allowlist; separate HOME/XDG/TMP",
        "manager_environment_keys": ["PATH", "DISPLAY", "XAUTHORITY", "LANG", "LC_ALL", "HOME", "XDG_CONFIG_HOME",
                                     "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "TMPDIR"],
        "display": ":99", "wrapped_command": argv,
        "command": {"command": argv, "returncode": 0, "timed_out": False, "pid": 800,
                    "elapsed_seconds": .1, "log": str(root / "command.log")},
        "probes": probes, "openbox_version": "Openbox synthetic-test",
        "readiness": {"before_command": observed, "after_command": copy.deepcopy(observed)},
    }
    files[directory + "/openbox-rc.xml"] = audit.EXPECTED_OPENBOX_CONFIG
    files[directory + "/window-manager.log"] = b""
    files[directory + "/command.log"] = b"Synthetic startup fixture; no real native process executed.\n"
    return report, files


class ElementCampaign10Boundaries(unittest.TestCase):
    def test_exact_new_fixtures_and_immutable_helpers(self):
        receipts = audit.prior_source_receipts()
        self.assertEqual(receipts["campaign009"]["git_blob"], audit.PRIOR_AUDITOR_BLOB)
        root = Path(__file__).resolve().parents[2]
        for platform, short in (("linux-x86_64", "linux"), ("windows-x64", "windows")):
            path = root / "fixtures/instruments" / ("polyphoneme-default-score-" + short + "-native-initial-midi.json")
            actual = json.loads(path.read_text(encoding="utf-8"))
            old, new = audit.EXPECTED_POLY[platform]
            self.assertTrue(audit.strict_json_equal(actual, new))
            self.assertEqual(old, audit.prior.EXPECTED_POLY[platform])
            self.assertEqual(old["state_setup"], audit.ORIGINAL_SETUP)
            self.assertNotIn("state_setup_midi_by_host", old)
            self.assertNotEqual(audit.HOST_EXPECTATIONS[platform]["adapter_source_sha256"],
                                audit.prior.HOST_EXPECTATIONS[platform]["adapter_source_sha256"])

    def test_runtime_fixture_refuses_boolean_or_undeclared_policy_substitution(self):
        audit.verify_runtime_fixture(copy.deepcopy(NEW), NEW)
        for change in (
            lambda value: value["input_signal"].update(amplitude=False),
            lambda value: value["state_setup_midi_by_host"]["bespoke"][0].update(sample_offset=False),
            lambda value: value.update(state_setup=audit.ORIGINAL_SETUP),
            lambda value: value.update(case_id=OLD["case_id"]),
        ):
            value = copy.deepcopy(NEW)
            change(value)
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.verify_runtime_fixture(value, NEW)

    def test_additive_empty_setup_uses_actual_typed_counts_and_pre_callback_parameters(self):
        setup, files = setup_fixture()
        archive, reader = archive_reader(files)
        with archive:
            result = audit.poly_setup(reader, "campaign/case", audit.ppath("/case", PLATFORM), "save",
                                      {"state_setup": setup}, NEW, "save", PLATFORM)
            self.assertEqual(result["native_input_midi_messages"], [])
            self.assertEqual(result["native_input_midi_total_count"], 0)
            self.assertFalse(result["native_input_midi_overflow"])
            self.assertEqual(result["independently_measured_audio"]["frames"], 256)
            for change in (
                lambda value: value.update(native_input_midi_total_count=False),
                lambda value: value.update(native_input_midi_total_count=1),
                lambda value: value.update(native_input_midi_overflow=0),
                lambda value: value.update(native_input_midi_messages=[{"sample_offset": 0, "bytes": [208, 63]}]),
                lambda value: value.update(native_process_calls_before=1),
                lambda value: value["parameters_before"][0].update(value=.2),
                lambda value: value["audio"].update(wav_path="/case/restore/state-setup/render.wav"),
            ):
                value = copy.deepcopy(setup)
                change(value)
                with self.assertRaises((audit.frozen.EvidenceError, ValueError)):
                    audit.poly_setup(reader, "campaign/case", audit.ppath("/case", PLATFORM), "save",
                                     {"state_setup": value}, NEW, "save", PLATFORM)

    def test_original_strict_zero_scenario_is_not_reinterpreted(self):
        setup, files = setup_fixture(OLD)
        archive, reader = archive_reader(files)
        with archive:
            result = audit.poly_setup(reader, "campaign/case", audit.ppath("/case", PLATFORM), "save",
                                      {"state_setup": setup}, OLD, "save", PLATFORM)
            self.assertEqual(result["mode"], audit.ORIGINAL_SETUP)
            self.assertNotIn("native_input_midi_total_count", result)
            for key, value in (("native_input_midi_total_count", 0),
                               ("native_input_midi_messages", []), ("native_input_midi_overflow", False)):
                changed = copy.deepcopy(setup)
                changed[key] = value
                with self.assertRaises(audit.frozen.EvidenceError):
                    audit.poly_setup(reader, "campaign/case", audit.ppath("/case", PLATFORM), "save",
                                     {"state_setup": changed}, OLD, "save", PLATFORM)

    def test_pending_checkpoint_cannot_receive_completion_credit(self):
        pending = {"status": "FAIL", "completion_state": audit.PENDING, "error": audit.PENDING_ERROR}
        self.assertEqual(audit.completion_kind(pending), audit.PENDING)
        self.assertEqual(audit.completion_kind({"status": "PASS", "completion_state": "COMPLETE"}), "COMPLETE")
        self.assertEqual(audit.completion_kind({"status": "FAIL", "error": "earlier refusal"}), "EARLY_REFUSAL")
        for report in (
            {**pending, "status": "PASS"}, {**pending, "error": "hidden incomplete stage"},
            {"status": "PASS"}, {"status": "FAIL", "completion_state": "COMPLETE"},
            {"status": "PASS", "completion_state": "COMPLETE", "error": ""},
        ):
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.completion_kind(report)

    def test_raw_graphical_properties_require_live_manager_self_reference_and_atoms(self):
        value = audit.parse_manager_observation(ROOT_TEXT, CHILD_TEXT, ATOM_TEXT, 321)
        self.assertEqual(value["support_window"], "0x40000b")
        for root, child, atoms, pid in (
            (ROOT_TEXT, CHILD_TEXT, ATOM_TEXT, 322),
            (ROOT_TEXT, CHILD_TEXT.replace("0x40000b", "0x40000c"), ATOM_TEXT, 321),
            (ROOT_TEXT, CHILD_TEXT, ATOM_TEXT.replace("240", "0"), 321),
            (ROOT_TEXT, CHILD_TEXT, ATOM_TEXT.replace("241", "240"), 321),
            (ROOT_TEXT, CHILD_TEXT, ATOM_TEXT, True),
        ):
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.parse_manager_observation(root, child, atoms, pid)

    def test_descendant_receipt_never_accepts_foreign_signal_or_unreaped_children(self):
        audit.check_descendant_cleanup(cleanup_fixture())
        good = cleanup_fixture()
        good["descendant_cleanup"]["observed"] = [{"pid": 321, "reaped": True,
                                                   "signal_sent": "SIGKILL", "wait_status": 9}]
        audit.check_descendant_cleanup(good)
        for change in (
            lambda value: value["subreaper"].update(enabled=False),
            lambda value: value["descendant_cleanup"].update(remaining_pids=[321]),
            lambda value: value["descendant_cleanup"]["observed"][0].update(reaped=False),
            lambda value: value["descendant_cleanup"]["observed"][0].update(not_waitable_skipped=True),
            lambda value: value["descendant_cleanup"]["observed"][0].update(pid=True),
        ):
            value = copy.deepcopy(good)
            change(value)
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.check_descendant_cleanup(value)

    def test_full_graphical_receipt_is_bound_to_actual_probe_and_config_bytes(self):
        report, files = graphical_fixture()
        for mutation in (None, "probe", "readiness", "config", "token", "child", "returncode"):
            changed, mapping = copy.deepcopy(report), dict(files)
            if mutation == "probe":
                mapping["startup-display/probe-004.log"] = ATOM_TEXT.replace("240", "0").encode()
            elif mutation == "readiness":
                changed["readiness"]["after_command"]["manager_pid"] = 999
            elif mutation == "config":
                mapping["startup-display/openbox-rc.xml"] = b"<unreviewed/>"
            elif mutation == "token":
                changed["manager_environment_keys"].append("GH_TOKEN")
            elif mutation == "child":
                changed["descendant_cleanup"]["remaining_pids"] = [999]
            elif mutation == "returncode":
                changed["probes"][0]["returncode"] = False
            mapping["startup-display/graphical-session.json"] = json.dumps(changed).encode()
            archive, reader = archive_reader(mapping)
            with archive:
                if mutation is None:
                    value = audit.audit_graphical_session(reader, "startup", "PASS")
                    self.assertEqual(value["status"], "PASS")
                    self.assertEqual(value["probe_count"], 8)
                    self.assertFalse(value["custom_editor_attachment_credit"])
                else:
                    with self.subTest(mutation=mutation), self.assertRaises(audit.frozen.EvidenceError):
                        audit.audit_graphical_session(reader, "startup", "PASS")

    def test_native_export_is_exact_bounded_opt_in_and_requires_complete_case(self):
        data, member = b"Synthetic exact native export boundary bytes", "campaign/example/audition.els"
        item = {
            "case_id": "example", "audit_consistency_status": "PASS", "functional_observations_complete": True,
            "reported_status": "PASS", "native_saved_state": {
                "member": member, "immutability_corroborated_by_both_phase_receipts": True,
                "sha256": audit.digest(data)},
        }
        archive, reader = archive_reader({member: data})
        with archive:
            exported = audit.native_project_export(reader, item)
            self.assertEqual(base64.b64decode("".join(exported["chunks"])), data)
            self.assertEqual(exported["git_blob"], hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())
            for change in (
                lambda value: value.update(functional_observations_complete=False),
                lambda value: value.update(reported_status="FAIL"),
                lambda value: value["native_saved_state"].update(member="campaign/other/audition.els"),
                lambda value: value["native_saved_state"].update(sha256="0" * 64),
            ):
                changed = copy.deepcopy(item)
                change(changed)
                with self.assertRaises(audit.frozen.EvidenceError):
                    audit.native_project_export(reader, changed)
        oversized = b"x" * (64 * 1024 + 1)
        item["native_saved_state"]["sha256"] = audit.digest(oversized)
        archive, reader = archive_reader({member: oversized})
        with archive, self.assertRaises(audit.frozen.EvidenceError):
            audit.native_project_export(reader, item)

    def test_unbound_head_does_not_read_or_qualify_any_archive_member(self):
        archive, reader = archive_reader({})
        with archive:
            value = audit.audit_element_campaign10(archive, platform=PLATFORM,
                                                    infrastructure_sha=audit.prior.TARGET_INFRASTRUCTURE_SHA)
        self.assertEqual(value["audit_consistency_status"], "FAIL")
        self.assertEqual(value["inputs"], {})
        self.assertFalse(value["qualification_credit"])
        self.assertFalse(value["promotion_authorized"])

    def test_old_adapter_source_or_wrong_infrastructure_tree_cannot_substitute(self):
        for changed_field in ("adapter_files", "infrastructure_tree"):
            pin = copy.deepcopy(audit.HOST_EXPECTATIONS[PLATFORM])
            host = {**pin, "status": "PASS", "host": "element", "platform": PLATFORM,
                    "stock_application_built": False, "executable_sha256": "1" * 64}
            infrastructure = {"infrastructure_sha": audit.TARGET_INFRASTRUCTURE_SHA,
                              "infrastructure_tree": audit.TARGET_INFRASTRUCTURE_TREE, "status": "PASS"}
            if changed_field == "adapter_files":
                host["adapter_files"] = audit.prior.HOST_EXPECTATIONS[PLATFORM]["adapter_files"]
            else:
                infrastructure["infrastructure_tree"] = "0" * 40
            files = {
                "infrastructure.json": json.dumps(infrastructure).encode(),
                "host-build.json": json.dumps(host).encode(),
            }
            archive, reader = archive_reader(files)
            with archive:
                value = audit.audit_element_campaign10(archive, platform=PLATFORM,
                                                        infrastructure_sha=audit.TARGET_INFRASTRUCTURE_SHA)
            self.assertEqual(value["audit_consistency_status"], "FAIL")
            self.assertTrue(any(changed_field in failure for failure in value["failures"]))
            self.assertEqual(value["additive_default_score_cases"], {})


if __name__ == "__main__":
    unittest.main()
