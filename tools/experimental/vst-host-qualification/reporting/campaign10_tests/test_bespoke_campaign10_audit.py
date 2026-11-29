"""Synthetic boundary regressions for the separate campaign-010 reader.

These exercise data parsing/acceptance only and supply no native host evidence.
"""
import copy
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit_bespoke_campaign10 as audit

CASE = audit.NEW_CASES["windows-x64"]
STOPPED = audit.frozen.EXPECTED_CASES["golden-receipt-windows-48k-256"]


def capture(events):
    return {"native_input_midi_messages": copy.deepcopy(events),
            "native_input_midi_total_count": len(events),
            "native_input_midi_captured_count": len(events),
            "native_input_midi_capture_capacity": 256,
            "native_input_midi_byte_capacity": 16,
            "native_input_midi_overflow": False}


def setup(case=CASE):
    events = audit.SOURCE_SEQUENCE if case.get("state_setup") == audit.MODE else []
    return {**capture(events), "midi_event_count": len(events),
            "native_input_midi_events_before": 0, "native_input_midi_events_after": len(events)}


def primary(case=CASE):
    events = audit.expected_primary_midi(case)
    count = 17 if case.get("state_setup") == audit.MODE else 0
    calls = 1 if case.get("state_setup") else 0
    return {"audio": {**capture(events), "native_input_midi_events_before": count,
                      "native_input_midi_events_after": count + len(events)},
            "pre_primary_native_process_calls": calls,
            "pre_primary_native_processed_frames": calls * case["block_size"],
            "pre_primary_native_input_midi_events": count}


def host(platform):
    pin = copy.deepcopy(audit.HOST_BY_PLATFORM[platform])
    value = {key: pin[key] for key in ("source_sha", "source_tree", "dependencies",
                                      "adapter_files", "adapter_source_sha256")}
    value.update({"status": "PASS", "host": "bespoke", "platform": platform,
                  "qualification_kind": "instrumented-application",
                  "host_binary_delivery_artifact_published": False,
                  "actions_cache_publication_allowed": False,
                  "executable_sha256": "1" * 64,
                  "runtime_resources": [{"payload": {"synthetic-resource": "2" * 64}}]})
    value["source_checkout_verification"] = {
        "host": {"sha": pin["source_sha"], "tree": pin["source_tree"],
                 "tracked_diff_sha256": pin["normalized_patch_sha256"],
                 "untracked_payload": {"Source/" + name: pin["adapter_files"][name]
                                       for name in ("MHACQualification.h", "MHACQualification.cpp")}},
        "dependencies": {name: {"sha": dep["sha"], "tree": dep["tree"],
                               "tracked_diff_sha256": pin["empty_diff_sha256"],
                               "untracked_payload": {}} for name, dep in pin["dependencies"].items()}}
    return value


class BespokeCampaign10Boundaries(unittest.TestCase):
    def test_exact_published_additive_fixtures_and_original_modes(self):
        root = Path(__file__).resolve().parents[2]
        for platform, short in (("linux-x86_64", "linux"), ("windows-x64", "windows")):
            path = root / "fixtures/instruments" / ("polyphoneme-default-score-" + short + "-native-initial-midi.json")
            self.assertEqual(json.loads(path.read_text()), audit.NEW_CASES[platform])
            old = audit.poly.EXPECTED_POLY[platform]
            self.assertEqual(old["state_setup"], "one_silent_processing_block")
            self.assertNotIn("state_setup_midi_by_host", old)

    def test_frozen_campaign9_helpers_and_global_maps_are_unchanged(self):
        helpers = audit.helper_sources()
        self.assertEqual(helpers["audit_bespoke_campaign9"]["git_blob"], audit.PREVIOUS_HELPER)
        self.assertEqual(audit.previous.TARGET, "1bb01ff70aad3fd08aaebcd3379be2529982da35")
        for platform in ("linux-x86_64", "windows-x64"):
            self.assertNotEqual(audit.HOST_BY_PLATFORM[platform]["adapter_source_sha256"],
                                audit.previous.HOST_BY_PLATFORM[platform]["adapter_source_sha256"])
            self.assertIsNot(audit.HOST_BY_PLATFORM[platform], audit.previous.HOST_BY_PLATFORM[platform])

    def test_exact_observed_initial_bytes_and_cumulative_counts(self):
        observed = audit.setup_midi(setup(), CASE)
        self.assertEqual(observed["messages"], [{"sample_offset": 0, "bytes": [208, 63]}] * 17)
        self.assertTrue(observed["exact_declared_sequence_observed"])
        self.assertEqual(observed["total_count"], 17)

    def test_setup_refuses_wrong_bytes_offsets_partial_capture_and_fake_counts(self):
        for mutate in (
            lambda x: x["native_input_midi_messages"][0].update(bytes=[208, 62]),
            lambda x: x["native_input_midi_messages"][-1].update(sample_offset=1),
            lambda x: x["native_input_midi_messages"].pop(),
            lambda x: x.update(native_input_midi_events_before=1),
            lambda x: x.update(native_input_midi_events_after=18),
            lambda x: x.update(midi_event_count=True),
            lambda x: x.update(native_input_midi_captured_count=16),
            lambda x: x.update(native_input_midi_total_count=16),
            lambda x: x.update(native_input_midi_overflow=True),
        ):
            value = setup()
            mutate(value)
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.setup_midi(value, CASE)

    def test_original_zero_mode_is_not_relaxed_by_well_formed_pressure_bytes(self):
        old = audit.poly.EXPECTED_POLY["windows-x64"]
        self.assertEqual(len(audit.input_midi(setup(), old, primary=False)), 17)
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.setup_midi(setup(), old)
        self.assertEqual(audit.setup_midi(setup(old), old)["total_count"], 0)

    def test_stopped_primary_inventory_separates_native_initialization_and_six_notes(self):
        result = audit.primary_midi(primary(STOPPED), STOPPED)
        self.assertEqual(result["total_count"], 23)
        self.assertEqual(result["native_initialization_in_primary_count"], 17)
        self.assertEqual(result["messages"][:17], [{"frame": 0, "sample_offset": 0, "bytes": [208, 63]}] * 17)
        self.assertEqual(len([event for event in STOPPED["stimuli"] if event["type"].startswith("note_")]), 6)
        self.assertTrue(result["exact_fixture_bytes_and_times_match"])
        effect = audit.frozen.EXPECTED_CASES["freeze-socket-windows-48k-256"]
        self.assertIn("primary_native_midi", audit.midi_routing({}, effect)["scope"])

    def test_declared_setup_keeps_primary_notes_separate_and_velocity_transformation_exact(self):
        result = audit.primary_midi(primary(), CASE)
        self.assertEqual(result["total_count"], 6)
        self.assertEqual(result["native_initialization_in_primary_count"], 0)
        self.assertEqual(result["messages"][0], {"frame": 512, "sample_offset": 0, "bytes": [144, 60, 95]})
        self.assertEqual(result["messages"][1]["bytes"], [144, 64, 64])
        self.assertEqual(result["messages"][4], {"frame": 40000, "sample_offset": 64, "bytes": [128, 64, 0]})
        self.assertTrue(result["exact_fixture_bytes_and_times_match"])

    def test_one_sample_native_scheduling_error_cannot_receive_exact_timing_credit(self):
        report = primary()
        event = report["audio"]["native_input_midi_messages"][4]
        event.update(frame=39999, sample_offset=63)
        result = audit.primary_midi(report, CASE)
        self.assertFalse(result["exact_fixture_bytes_and_times_match"])
        self.assertEqual(result["messages"][4]["frame"], 39999)
        self.assertEqual(result["expected_source_and_fixture_sequence"][4]["frame"], 40000)

    def test_primary_capture_refuses_unbounded_malformed_and_unordered_observations(self):
        for mutate in (
            lambda x: x["native_input_midi_messages"][0].update(frame=False),
            lambda x: x["native_input_midi_messages"][0].update(sample_offset=1),
            lambda x: x["native_input_midi_messages"][-1].update(frame=0, sample_offset=0),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[True]),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[256]),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[0] * 17),
            lambda x: x.update(native_input_midi_capture_capacity=257),
            lambda x: x.update(native_input_midi_overflow=0),
            lambda x: x.pop("native_input_midi_captured_count"),
        ):
            report = primary()
            mutate(report["audio"])
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.primary_midi(report, CASE)

    def test_primary_continuity_cannot_hide_extra_native_callbacks_or_counter_reset(self):
        for key, value in (("pre_primary_native_process_calls", 2),
                           ("pre_primary_native_processed_frames", 512),
                           ("pre_primary_native_input_midi_events", 0)):
            report = primary()
            report[key] = value
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.primary_midi(report, CASE)
        report = primary()
        report["audio"].update(native_input_midi_events_before=0, native_input_midi_events_after=6)
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.primary_midi(report, CASE)

    def test_declared_setup_keeps_parameters_before_callback_and_phase_confined_specimen(self):
        case = CASE
        root = audit.path("/tmp/controlled-case", "linux-x86_64")
        relative = "campaign/controlled-case/save/save-state-setup.wav"
        payload = b"\0" * (256 * 2 * 4)
        fmt = struct.pack("<HHIIHH", 3, 2, 48000, 48000 * 8, 8, 32)
        wave = b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(payload)) + payload
        data = b"RIFF" + struct.pack("<I", len(wave)) + wave
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(relative, data)
        stream.seek(0)
        values = {p["id"]: p["value"] for p in case["parameters"]}
        state = {**setup(), "mode": audit.MODE, "timing": "before_native_save",
                 "order": list(audit.frozen.ORDERS["save"]),
                 "native_process_calls_before": 0, "native_process_calls_after": 1,
                 "stimulus_parameter_event_count": 0, "input_peak": 0,
                 "parameters_before": [{**p, "value": values[p["id"]]} for p in case["plugin"]["parameters"]],
                 "audio": {"wav_path": str(root / "save/save-state-setup.wav"), "frames": 256,
                           "channels": 2, "sample_rate": 48000, "finite": True, "rms": 0, "peak": 0,
                           "native_process_calls": 1, "native_processed_frames": 256}}
        with zipfile.ZipFile(stream) as archive:
            reader = audit.frozen.Members(archive, prefix="")
            value = audit.state_setup(reader, "campaign/controlled-case", root, "save", "save",
                                      {"state_setup": state}, case, "linux-x86_64")
            self.assertEqual(value["actual_native_midi"]["total_count"], 17)
            for mutate, error in (
                (lambda x: x.update(native_process_calls_before=1), audit.frozen.EvidenceError),
                (lambda x: x["parameters_before"][0].update(value=.2), audit.frozen.EvidenceError),
                (lambda x: x.update(order=["silent_native_callback", "initial_parameters_verified",
                                          "native_session_saved", "primary_render"]), audit.frozen.EvidenceError),
                (lambda x: x["audio"].update(wav_path=str(root / "restore/restore-state-setup.wav")), ValueError),
            ):
                changed = copy.deepcopy(state)
                mutate(changed)
                with self.assertRaises(error):
                    audit.state_setup(reader, "campaign/controlled-case", root, "save", "save",
                                      {"state_setup": changed}, case, "linux-x86_64")


    def test_missing_native_evidence_cannot_become_observed_scope(self):
        empty = audit.phase_observed_coverage({})
        self.assertFalse(empty["primary_midi_inventory_decoded"])
        self.assertFalse(empty["pre_primary_native_counters_checked"])
        self.assertFalse(empty["setup_midi_inventory_decoded"])
        self.assertIsNone(empty["exact_primary_fixture_match"])
        case = audit.case_observed_coverage({"save": {"native_status": "NO_REPORT"}})
        self.assertEqual(case["positive_phases_with_decoded_primary_midi"], [])
        self.assertFalse(case["both_positive_phases_primary_midi_checked"])
        self.assertIsNone(case["both_positive_phases_match_exact_primary_fixture"])
        self.assertIn("checked when available", audit.DECLARED_SCOPE["primary_midi_inventory"])
        self.assertNotIn("complete_primary_midi_inventory_observed", audit.DECLARED_SCOPE)

    def test_partial_crashed_input_keeps_exact_timing_discrepancy_without_credit(self):
        report = primary()
        report["audio"]["native_input_midi_messages"][-1]["frame"] -= 1
        report["audio"]["native_input_midi_messages"][-1]["sample_offset"] -= 1
        output = {"native_status": "BLOCKED", "reported_status": "FAIL",
                  "functional_observations_complete": False}
        audit.retain_partial_primary_midi(output, report, CASE)
        decoded = output["partial_primary_native_midi"]
        self.assertEqual(decoded["messages"][-1]["frame"], 47999)
        self.assertEqual(decoded["expected_source_and_fixture_sequence"][-1]["frame"], 48000)
        self.assertFalse(decoded["exact_fixture_bytes_and_times_match"])
        self.assertFalse(decoded["qualification_credit"])
        self.assertTrue(output["additional_adverse_findings"])
        self.assertEqual(output["reported_status"], "FAIL")
        self.assertFalse(output["functional_observations_complete"])
        scope = audit.phase_observed_coverage(output)
        self.assertTrue(scope["primary_midi_inventory_decoded"])
        self.assertTrue(scope["pre_primary_native_counters_checked"])
        self.assertFalse(scope["exact_primary_fixture_match"])
        self.assertFalse(scope["completed_host_phase"])
        aggregate = audit.case_observed_coverage({"save": output})
        self.assertEqual(aggregate["positive_phases_with_decoded_primary_midi"], ["save"])
        self.assertFalse(aggregate["both_positive_phases_primary_midi_checked"])

    def test_complete_scope_requires_both_decoded_phases_and_refuses_bad_partial_counters(self):
        decoded = audit.primary_midi(primary(), CASE)
        value = {"primary_native_midi": decoded, "functional_observations_complete": True}
        scope = audit.case_observed_coverage({"save": value, "restore": copy.deepcopy(value)})
        self.assertTrue(scope["both_positive_phases_primary_midi_checked"])
        self.assertTrue(scope["both_positive_phases_match_exact_primary_fixture"])
        self.assertFalse(scope["qualification_credit"])
        report = primary()
        report["pre_primary_native_process_calls"] = 2
        partial = {"reported_status": "FAIL", "functional_observations_complete": False}
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.retain_partial_primary_midi(partial, report, CASE)
        self.assertNotIn("partial_primary_native_midi", partial)
        self.assertFalse(audit.phase_observed_coverage(partial)["primary_midi_inventory_decoded"])


    def test_new_platform_and_copied_source_hashes_do_not_accept_campaign9_substitution(self):
        for platform in ("linux-x86_64", "windows-x64"):
            value = host(platform)
            self.assertEqual(audit.host_receipt(value, platform)["adapter_source_sha256"],
                             audit.HOST_BY_PLATFORM[platform]["adapter_source_sha256"])
            for field in ("adapter_source_sha256", "adapter_files"):
                altered = copy.deepcopy(value)
                altered[field] = copy.deepcopy(audit.previous.HOST_BY_PLATFORM[platform][field])
                with self.assertRaises(audit.frozen.EvidenceError):
                    audit.host_receipt(altered, platform)
            value["source_checkout_verification"]["host"]["untracked_payload"]["Source/MHACQualification.cpp"] = "0" * 64
            with self.assertRaises(audit.frozen.EvidenceError):
                audit.host_receipt(value, platform)

    def test_unbound_source_never_grants_independent_or_functional_credit(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w"):
            pass
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            value = audit.audit_bespoke_campaign10(archive, platform="windows-x64",
                                                  infrastructure_sha=audit.previous.TARGET)
        self.assertEqual(value["audit_consistency_status"], "FAIL")
        self.assertFalse(value["qualification_credit"])
        self.assertFalse(value["functional_observations_complete"])


if __name__ == "__main__":
    unittest.main()
