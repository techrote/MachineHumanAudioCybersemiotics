"""Parser-boundary regressions for the separate Element campaign-009 auditor.

These are synthetic adversarial evidence checks, not plugin or host qualification.
The authentic campaign artifacts remain the runtime authority.
"""
import copy
import io
from pathlib import Path
import struct
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit_element_campaign9 as audit

CASE = audit.EXPECTED_POLY["linux-x86_64"]


def component_fixture():
    author = bytearray(b"PP01" + struct.pack("<I", 1) + b"\x08")
    for index in range(8):
        author.extend(audit.expected_phrase_bytes(index))
        author.extend(struct.pack("<5dBd", index - 3, -.85 + 1.7 * index / 7,
                                  .75, .7 + .1 * index, 1, index % 3, index * 900))
    payload = struct.pack("<4d", .6, 0, 0, 0) + author
    return b"FV01" + struct.pack("<I", len(payload)) + payload


class MemoryReader:
    def __init__(self, mapping):
        self.mapping = mapping

    def read(self, path, limit):
        data = self.mapping[path]
        if len(data) > limit:
            raise ValueError("test input exceeds requested bound")
        return data


class ElementCampaign9AuditTests(unittest.TestCase):
    def test_default_state_decoder_reports_source_score_and_parameters(self):
        result = audit.decode_poly_component(component_fixture(), CASE)
        self.assertEqual(result["decoded_parameter_values"], [.6, 0, 0, 0])
        self.assertEqual(result["authored_generation"], 1)
        self.assertEqual(len(result["default_lanes"]), 8)
        self.assertEqual(result["default_lanes"][0]["text"], "signal calls")
        self.assertEqual(result["default_lanes"][7]["delay_ms"], 6300)

    def test_valid_but_different_authored_pronunciation_or_patch_is_refused(self):
        for offset, replacement in ((40 + 9 + 276, b"\x01"),
                                    (40 + 9 + 852 + 16, struct.pack("<d", .5))):
            changed = bytearray(component_fixture())
            changed[offset:offset + len(replacement)] = replacement
            with self.subTest(offset=offset), self.assertRaises(audit.frozen.EvidenceError):
                audit.decode_poly_component(bytes(changed), CASE)

    def test_truncation_trailing_bytes_and_nonfinite_parameter_are_refused(self):
        original = component_fixture()
        nonfinite = bytearray(original)
        nonfinite[8:16] = struct.pack("<d", float("nan"))
        for changed in (original[:-1], original + b"\0", bytes(nonfinite)):
            with self.subTest(length=len(changed)), self.assertRaises(audit.frozen.EvidenceError):
                audit.decode_poly_component(changed, CASE)

    def test_phase_specimens_cannot_reuse_sibling_phase_files(self):
        variants = (
            ("linux-x86_64", "/case/audition.els", "/case/restore/render.wav", "/case/save/render.wav"),
            ("windows-x64", "D:\\case\\audition.els", "D:\\case\\restore\\render.wav", "D:\\case\\save\\render.wav"),
        )
        for platform, session, good, sibling in variants:
            root = audit.case_root({"native_session_path": session}, platform)
            self.assertEqual(audit.specimen_member("campaign/case", root, "restore", good, platform),
                             "campaign/case/restore/render.wav")
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                audit.specimen_member("campaign/case", root, "restore", sibling, platform)

    def test_relative_and_parent_paths_are_refused_on_both_platforms(self):
        for platform, path in (("linux-x86_64", "../save/render.wav"),
                               ("linux-x86_64", "/case/restore/../save/render.wav"),
                               ("windows-x64", "D:\\case\\restore\\..\\save\\render.wav"),
                               ("windows-x64", "case\\save\\render.wav")):
            with self.subTest(platform=platform, path=path), self.assertRaises(audit.frozen.EvidenceError):
                audit.ppath(path, platform)

    def test_visible_custom_wrapper_never_proves_native_attachment(self):
        report = {
            "editor_observation_phase": "after_core_state_and_audio_observations",
            "checks": {name: {"status": "BLOCKED"} for name in
                       ("editor", "custom_plugin_editor", "editor_control_interaction")},
            "editor": {"custom": True, "custom_editor_advertised": True, "wrapper_showing": True,
                       "kind": "advertised_custom_editor_wrapper",
                       "creation_path": "element::NodeEditorFactory::createAudioProcessorEditor",
                       "native_attachment": {"status": "BLOCKED"},
                       "screenshot": "/case/save/editor.png"},
        }
        image = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 320, 200)
        reader = MemoryReader({"campaign/case/save/editor.png": image})
        root = audit.ppath("/case", "linux-x86_64")
        result = audit.poly_editor(reader, "campaign/case", root, "save", report, "linux-x86_64")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertFalse(result["native_attachment_observed"])
        for name in ("editor", "custom_plugin_editor", "editor_control_interaction"):
            changed = copy.deepcopy(report)
            changed["checks"][name]["status"] = "PASS"
            with self.subTest(check=name), self.assertRaises(audit.frozen.EvidenceError):
                audit.poly_editor(reader, "campaign/case", root, "save", changed, "linux-x86_64")

    def test_boolean_native_counters_cannot_impersonate_integer_witnesses(self):
        payload = b"\0" * (256 * 2 * 4)
        wav = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(payload), b"WAVE",
                          b"fmt ", 16, 3, 2, 48000, 384000, 8, 32, b"data", len(payload)) + payload
        reader = MemoryReader({"campaign/case/save/state-setup/render.wav": wav})
        root = audit.ppath("/case", "linux-x86_64")
        audio = {"wav_path": "/case/save/state-setup/render.wav", "frames": 256,
                 "channels": 2, "sample_rate": 48000.0, "finite": True, "rms": 0, "peak": 0,
                 "input_peak": 0, "native_process_calls": 1, "native_processed_frames": 256,
                 "native_input_midi_events": 0}
        values = {p["id"]: p["value"] for p in CASE["parameters"]}
        parameters = [{**p, "value": values[p["id"]]} for p in CASE["plugin"]["parameters"]]
        setup = {"mode": "one_silent_processing_block", "order": audit.frozen.ORDERS["save"],
                 "timing": "before_native_save", "native_process_calls_before": 0,
                 "native_process_calls_after": 1, "parameters_before": parameters,
                 "input_peak": 0, "midi_event_count": 0, "stimulus_parameter_event_count": 0,
                 "audio": audio}
        audit.poly_setup(reader, "campaign/case", root, "save", {"state_setup": setup}, CASE,
                         "save", "linux-x86_64")
        for key, value in (("native_process_calls_before", False), ("native_process_calls_after", True),
                           ("midi_event_count", False), ("stimulus_parameter_event_count", False)):
            changed = copy.deepcopy(setup)
            changed[key] = value
            with self.subTest(setup_field=key), self.assertRaises(audit.frozen.EvidenceError):
                audit.poly_setup(reader, "campaign/case", root, "save", {"state_setup": changed},
                                 CASE, "save", "linux-x86_64")
        for key, value in (("native_process_calls", True), ("native_input_midi_events", False)):
            changed = copy.deepcopy(audio)
            changed[key] = value
            with self.subTest(audio_field=key), self.assertRaises(audit.frozen.EvidenceError):
                audit.poly_audio(reader, "campaign/case", root, "save", changed,
                                 "linux-x86_64", 256, 1, 0)

    def test_runtime_module_and_acquisition_paths_cannot_disagree(self):
        for platform in ("linux-x86_64", "windows-x64"):
            expected = audit.EXPECTED_POLY[platform]
            parent = "/campaign/" if platform == "linux-x86_64" else "D:\\campaign\\"
            root = audit.ppath(parent + expected["case_id"], platform)
            bundle = root / "input" / "distribution" / expected["bundle_path"]
            binary = bundle.joinpath(*expected["module_binary"].split("/"))
            case = {"native_session_path": str(root / "audition.els"), "module_path": str(bundle)}
            acquisition = {
                "case_id": expected["case_id"], "metadata_mode": "live-github-api",
                "disposition": expected["disposition"], "promotion_authorized": False,
                "identity": {"producer_status": "completed", "producer_conclusion": "success",
                             "github_digest": "sha256:" + expected["artifact"]["sha256"]},
                "module_path": str(bundle), "module_binary": str(binary),
                "outer_archive": {"path": str(root / "input" / "actions-artifact.zip")},
                "inner_archive": {"path": str(root / "input" / "outer" /
                                              expected["artifact"]["inner_archive"]["path"])},
                "moduleinfo": {"path": str(bundle / "Contents" / "Resources" / "moduleinfo.json"),
                               "sha256": expected["payload"]["Contents/Resources/moduleinfo.json"]},
            }
            result = {"acquisition": acquisition}
            observed = audit.bind_positive_acquisition(case, result, expected, platform)
            self.assertEqual(observed["module_path"], str(bundle))
            changed_case = dict(case, module_path=str(root / "stale.vst3"))
            with self.subTest(platform=platform, field="runtime"), self.assertRaises(audit.frozen.EvidenceError):
                audit.bind_positive_acquisition(changed_case, result, expected, platform)
            paths = (("module_path",), ("module_binary",), ("outer_archive", "path"),
                     ("inner_archive", "path"), ("moduleinfo", "path"))
            for keys in paths:
                changed = copy.deepcopy(result)
                target = changed["acquisition"]
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = str(root / "stale-input")
                with self.subTest(platform=platform, field=keys), self.assertRaises(audit.frozen.EvidenceError):
                    audit.bind_positive_acquisition(case, changed, expected, platform)
            for key, value in (("metadata_mode", "supplied-metadata"),
                               ("promotion_authorized", True)):
                changed = copy.deepcopy(result)
                changed["acquisition"][key] = value
                with self.subTest(platform=platform, field=key), self.assertRaises(audit.frozen.EvidenceError):
                    audit.bind_positive_acquisition(case, changed, expected, platform)
            for key, value in (("producer_status", "in_progress"),
                               ("producer_conclusion", "failure"),
                               ("github_digest", "sha256:" + "0" * 64)):
                changed = copy.deepcopy(result)
                changed["acquisition"]["identity"][key] = value
                with self.subTest(platform=platform, field=key), self.assertRaises(audit.frozen.EvidenceError):
                    audit.bind_positive_acquisition(case, changed, expected, platform)

    def test_unbound_target_cannot_claim_consistent_or_qualified_evidence(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w"):
            pass
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            result = audit.audit_element_campaign9(
                archive, platform="linux-x86_64", infrastructure_sha="0" * 40)
        self.assertEqual(result["audit_consistency_status"], "FAIL")
        self.assertFalse(result["qualification_credit"])
        self.assertFalse(result["promotion_authorized"])
        self.assertEqual(result["inputs"], {})


if __name__ == "__main__":
    unittest.main()
