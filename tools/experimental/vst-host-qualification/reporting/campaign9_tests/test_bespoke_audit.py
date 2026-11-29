"""Synthetic parser/scope regressions; these do not qualify a host or plugin."""
import copy
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit_bespoke_campaign9 as audit

CASE = audit.frozen.EXPECTED_CASES["golden-receipt-windows-48k-256"]


def string(value):
    data = value.encode("utf-8")
    return struct.pack("<Q", len(data)) + data


def memory_block(data):
    alphabet = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
    value = int.from_bytes(data, "little")
    count = (len(data) * 8 + 5) // 6
    return str(len(data)) + "." + "".join(alphabet[(value >> (6 * index)) & 63] for index in range(count))


def juce_state(component):
    xml = ('<VST3PluginState><IComponent>' + memory_block(component) +
           '</IComponent></VST3PluginState>').encode("ascii")
    return b"VC2!" + struct.pack("<I", len(xml)) + xml + b"\0"


def slider(value, *, smoothing=False, lfo=False):
    return struct.pack("<i5f?2fi?", 6, value, 0, 1, 0, value, smoothing, 0, 1, 0, lfo)


def base(revision, controls=(), *, sized=False, targets=()):
    data = struct.pack("<ii?ff", revision, 4, False, 0, 0)
    if sized:
        data += struct.pack("<ff", 440, 80)
    data += struct.pack("<i", len(controls))
    for name, raw, state in controls:
        data += string(name) + struct.pack("<f", raw) + state + audit.CONTROL_SEPARATOR
    data += struct.pack("<ii", 0, len(targets))
    for cable in targets:
        data += struct.pack("<i", len(cable)) + b"".join(string(name) for name in cable)
    return data


def project(*, component=None, program=b"", bad_slider=False, extra_separator=False):
    if component is None:
        component = b"GR01" + struct.pack("<5I", *[round(value * 16777216) for value in (0, 0, .4, .5, .7)])
    state = juce_state(component)
    controls = [("paramid_" + parameter["id"], parameter["value"],
                 slider(.25 if bad_slider and parameter["id"] == "202" else parameter["value"]))
                for parameter in CASE["parameters"]]
    plugin = (struct.pack("<i?i", 5, True, len(state)) + state +
              struct.pack("<i", len(program)) + program + struct.pack("<i??ff", 0, False, False, 0, 0) +
              base(5, controls, targets=(("mhac_output",),)) + string(""))
    keyboard = struct.pack("<i", 3) + base(3, sized=True, targets=(("mhac_plugin",),)) + struct.pack("<ii", 2, 4)
    output = base(-1)
    layout = {"modules": [
        {"name": "mhac_keyboard", "type": "keyboarddisplay", "target": "mhac_plugin"},
        {"name": "mhac_output", "type": "output"},
        {"name": "mhac_plugin", "type": "plugin", "target": "mhac_output",
         "parameterversion": 1, "pluginId": "synthetic-parser-fixture"}], "ui_modules": []}
    head = string("bskfile") + struct.pack("<ii", 427, 0) + string(json.dumps(layout)) + struct.pack("<ii", 427, 3)
    # Binary order intentionally differs from JSON order.
    body = b"".join(string(name) + data + audit.MODULE_SEPARATOR for name, data in
                    (("mhac_plugin", plugin), ("mhac_keyboard", keyboard), ("mhac_output", output)))
    return head + body + (audit.MODULE_SEPARATOR if extra_separator else b"") + struct.pack("<ii", 427, 0)


class BespokeCampaign9AuditTests(unittest.TestCase):
    def test_native_slider_state_is_distinct_from_stopped_processor_defaults(self):
        result = audit.decode_bsk(project(), CASE)
        plugin = result["modules"]["mhac_plugin"]
        self.assertFalse(plugin["component"]["configured_values_match"])
        self.assertAlmostEqual(plugin["saved_parameter_sliders"]["202"]["value"], .5)
        self.assertEqual(plugin["program_state_size"], 0)
        self.assertEqual(set(result["modules"]), {"mhac_plugin", "mhac_keyboard", "mhac_output"})
        audit.layout_projection(result["layout"], CASE)
        legacy = copy.deepcopy(result["layout"])
        next(module for module in legacy["modules"] if module["name"] == "mhac_plugin")["type"] = "vstplugin"
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.layout_projection(legacy, CASE)

    def test_active_state_cannot_use_the_stopped_processor_defaults(self):
        case = copy.deepcopy(CASE)
        case["state_setup"] = "one_silent_processing_block"
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.decode_bsk(project(), case)

    def test_nonempty_vst3_program_state_is_refused(self):
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.decode_bsk(project(program=b"unexpected override"), CASE)

    def test_raw_slider_value_cannot_hide_different_restored_slider_state(self):
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.decode_bsk(project(bad_slider=True), CASE)

    def test_ambiguous_module_delimiter_and_trailing_bytes_are_refused(self):
        for data in (project(extra_separator=True), project() + b"\0", project()[:-1]):
            with self.subTest(length=len(data)), self.assertRaises(audit.frozen.EvidenceError):
                audit.decode_bsk(data, CASE)

    def test_unbounded_header_string_is_refused_before_allocation(self):
        with self.assertRaises(audit.frozen.EvidenceError):
            audit.decode_bsk(struct.pack("<Q", 2**63) + b"bskfile", CASE)

    def test_slider_lfo_smoothing_nonfinite_and_truncation_are_refused(self):
        for data in (slider(.5, lfo=True), slider(.5, smoothing=True),
                     slider(float("nan")), slider(.5)[:-1]):
            with self.subTest(length=len(data)), self.assertRaises(audit.frozen.EvidenceError):
                audit.parameter_slider(data)

    def test_juce_xml_envelope_requires_exact_length_terminator_and_component(self):
        good = juce_state(b"GR01")
        self.assertEqual(audit.component_from_juce(good), b"GR01")
        for bad in (good[:-1], good + b"\0", good[:-1] + b"x",
                    good.replace(b"IComponent", b"JComponent")):
            with self.subTest(length=len(bad)), self.assertRaises(audit.frozen.EvidenceError):
                audit.component_from_juce(bad)

    def test_phase_audio_cannot_reference_a_sibling_process(self):
        for platform, session, good, bad in (
            ("linux-x86_64", "/cases/golden-receipt-windows-48k-256/audition.bsk",
             "/cases/golden-receipt-windows-48k-256/restore/restore-audio.wav",
             "/cases/golden-receipt-windows-48k-256/save/save-audio.wav"),
            ("windows-x64", "D:\\cases\\golden-receipt-windows-48k-256\\audition.bsk",
             "D:\\cases\\golden-receipt-windows-48k-256\\restore\\restore-audio.wav",
             "D:\\cases\\golden-receipt-windows-48k-256\\save\\save-audio.wav")):
            case = {"case_id": CASE["case_id"], "native_session_path": session}
            root = audit.case_root(case, platform)
            self.assertTrue(audit.member_for("campaign/case", root, "restore", good, platform).endswith("restore/restore-audio.wav"))
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                audit.member_for("campaign/case", root, "restore", bad, platform)

    def test_custom_wrapper_never_proves_attachment_or_authored_control(self):
        case = dict(CASE, required_checks=[])
        report = {"checks": {"editor": {"status": "BLOCKED"}, "plugin_custom_editor": {"status": "BLOCKED"}},
                  "editor_witness": {"kind": "plugin-custom", "width": 320, "height": 200,
                                     "closed_through_native_window": True, "custom_wrapper_visible": True,
                                     "native_attachment_observed": False, "authored_control_interaction_observed": False,
                                     "observation_scope": "Bespoke VSTWindow and JUCE wrapper lifecycle only"}}
        self.assertEqual(audit.editor(report, case)["status"], "BLOCKED")
        for field in ("native_attachment_observed", "authored_control_interaction_observed"):
            changed = copy.deepcopy(report)
            changed["editor_witness"][field] = True
            with self.subTest(field=field), self.assertRaises(audit.frozen.EvidenceError):
                audit.editor(changed, case)

    def test_exact_platform_checkout_and_copy_bindings(self):
        for platform in ("linux-x86_64", "windows-x64"):
            pin = copy.deepcopy(audit.HOST_BY_PLATFORM[platform])
            receipt = {key: pin[key] for key in ("source_sha", "source_tree", "dependencies",
                                                "adapter_files", "adapter_source_sha256")}
            receipt.update({"status": "PASS", "host": "bespoke", "platform": platform,
                            "qualification_kind": "instrumented-application",
                            "host_binary_delivery_artifact_published": False,
                            "actions_cache_publication_allowed": False,
                            "executable_sha256": "1" * 64,
                            "runtime_resources": [{"payload": {"synthetic-resource": "2" * 64}}]})
            copies = {"Source/" + name: pin["adapter_files"][name]
                      for name in ("MHACQualification.h", "MHACQualification.cpp")}
            receipt["source_checkout_verification"] = {
                "host": {"sha": pin["source_sha"], "tree": pin["source_tree"],
                         "tracked_diff_sha256": pin["normalized_patch_sha256"],
                         "untracked_payload": copies},
                "dependencies": {name: {"sha": dep["sha"], "tree": dep["tree"],
                                       "tracked_diff_sha256": pin["empty_diff_sha256"],
                                       "untracked_payload": {}} for name, dep in pin["dependencies"].items()}}
            self.assertEqual(audit.host_receipt(receipt, platform)["adapter_source_sha256"],
                             pin["adapter_source_sha256"])
            other = "linux-x86_64" if platform == "windows-x64" else "windows-x64"
            for mutation in ("aggregate", "source", "copied_source"):
                altered = copy.deepcopy(receipt)
                if mutation == "aggregate":
                    altered["adapter_source_sha256"] = audit.HOST_BY_PLATFORM[other]["adapter_source_sha256"]
                elif mutation == "source":
                    altered["adapter_files"]["MHACQualification.cpp"] = audit.HOST_BY_PLATFORM[other]["adapter_files"]["MHACQualification.cpp"]
                else:
                    altered["source_checkout_verification"]["host"]["untracked_payload"]["Source/MHACQualification.cpp"] = audit.HOST_BY_PLATFORM[other]["adapter_files"]["MHACQualification.cpp"]
                with self.subTest(platform=platform, mutation=mutation), self.assertRaises(audit.frozen.EvidenceError):
                    audit.host_receipt(altered, platform)


    def test_unbound_campaign_cannot_receive_qualification_or_consistency(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w"):
            pass
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            result = audit.audit_bespoke_campaign9(archive, platform="linux-x86_64",
                                                  infrastructure_sha="0" * 40)
        self.assertEqual(result["audit_consistency_status"], "FAIL")
        self.assertFalse(result["qualification_credit"])
        self.assertFalse(result["functional_observations_complete"])


if __name__ == "__main__":
    unittest.main()
