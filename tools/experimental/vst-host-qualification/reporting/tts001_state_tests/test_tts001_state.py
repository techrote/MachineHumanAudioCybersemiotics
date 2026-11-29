"""Adversarial data-reader tests; synthetic bytes are not native host evidence."""
import copy
import math
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tts001_state as state

PHONES = [13, 1, 22, 3, 14, 2, 0, 18, 4, 3, 19, 2]
DURATIONS = [85, 130, 75, 110, 80, 120, 80, 80, 130, 110, 85, 120]
# Independent literal source-default articulation rows for "machine voice".
FRAMES = [
    [200/1700, 600/650, .45, .03, .92, 1, 0, .72, .62],
    [400/1700, 150/650, .2, .02, 0, 1, 0, 0, .62],
    [.72, 550/650, .2, .95, 0, .1, .82, .42, .62],
    [1500/1700, 600/650, .2, .01, 0, 1, 0, 0, .62],
    [700/1700, 550/650, .2, .04, .88, 1, 0, .65, .62],
    [1100/1700, 380/650, .2, .02, 0, 1, 0, 0, .62],
    [700/1700, 400/650, .2, 0, 0, 0, 0, 0, 0],
    [600/1700, 550/650, .18, .5, 0, .6, .72, 0, .62],
    [100/1700, 400/650, .82, .02, 0, 1, 0, 0, .62],
    [1500/1700, 600/650, .2, .01, 0, 1, 0, 0, .62],
    [.88, 1, .2, 1, 0, 0, 1, 0, .62],
    [1100/1700, 380/650, .2, .02, 0, 1, 0, 0, .62],
]


def fixture(logos=True):
    first = 2100 if logos else 2200
    values = [.5, .25, 0, .5, .65, 0, .5] if logos else [.5, .5, .25, .08, .05, .5, .5]
    return {
        "source": {"repository": "techrote/MachineHumanAudioCybersemiotics",
                   "sha": "672c3384f9c0162eb4fb83f7ec4685e7aee2ab23",
                   "tree": "5371c70eed80e2a6d1813942f6a928597cefb132"},
        "plugin": {"name": "MHAC LOGOS" if logos else "MHAC ARTICULUM",
                   "class_id": "E3B14C6F32DA44F1A221D9836F4AC587" if logos else "5F86D4A1C7284A91B8C12F7DE09A6354",
                   "controller_id": "8D4750C2B91E4F36A3F7C0125EDE2B9A" if logos else "D21A8E9063CF4B109A287E5B4471C2DF",
                   "type": "instrument",
                   "parameters": [{"id": str(first+i), "name": "independently checked by caller"} for i in range(7)]},
        "parameters": [{"id": str(first+i), "value": value} for i, value in enumerate(values)],
        "expected": {"parameter_tolerance": 1e-6},
        "state_setup": "one_silent_processing_block_with_native_initial_midi",
    }


def phrase(generation=1, wire=True):
    header = struct.pack("<IHHHBB" if wire else "<IHHBBH", generation, 12, 13, 0, 0, 0)
    body = (header + b"machine voice" + bytes(243) + bytes(PHONES + [0]*84) +
            struct.pack("<96H", *(DURATIONS + [100]*84)) + bytes(96 + 192))
    return b"PH02"+struct.pack("<I", 2)+body if wire else body


def components(logos=True):
    case = fixture(logos)
    patch = struct.pack("<7f", *(p["value"] for p in case["parameters"]))
    if logos:
        return b"LG02"+patch+phrase(2, False), b"LGC2"+bytes(4)+phrase()*4, case
    plan = b"AP01"+struct.pack("<IIHBB", 1, 1, 12, 0, 0)
    for i in range(96):
        values = FRAMES[i] if i < 12 else [.5, .5, .2, .05, 0, 1, 0, 0, .75]
        plan += struct.pack("<9fhH", *values, 0, DURATIONS[i] if i < 12 else 100)
    return b"AR03"+patch+bytes(4)+phrase()+plan, None, case


def changed(data, offset, payload):
    return data[:offset]+payload+data[offset+len(payload):]


class TTS001StateBoundaries(unittest.TestCase):
    def test_published_four_fixtures_pass_current_contract_and_source_profile(self):
        root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(root / "orchestration"))
        import common
        names = [
            "logos-default-phrase-linux-native-initial-midi.json",
            "logos-default-phrase-windows-native-initial-midi.json",
            "articulum-manual-tract-linux-native-initial-midi.json",
            "articulum-manual-tract-windows-native-initial-midi.json",
        ]
        observed = set()
        for name in names:
            case = common.load_json(root / "fixtures" / "instruments" / name)
            common.validate_manifest(case)
            kind, ids, values, tolerance = state.fixture_profile(case)
            observed.add((kind, case["platform"]))
            self.assertEqual(len(ids), 7)
            self.assertEqual(tolerance, 1e-6)
        self.assertEqual(observed, {
            ("MHAC LOGOS", "linux-x86_64"), ("MHAC LOGOS", "windows-x64"),
            ("MHAC ARTICULUM", "linux-x86_64"), ("MHAC ARTICULUM", "windows-x64"),
        })

    def test_logos_component_and_controller_are_independent_exact_sections(self):
        component, controller, case = components()
        result = state.decode_tts_state(component, controller, case)
        self.assertEqual((len(component), len(controller)), (876, 3416))
        self.assertEqual(result["component"]["authored_phrase"]["generation"], 2)
        self.assertEqual(result["controller"]["valid_slots"], [False]*4)
        self.assertEqual([p["generation"] for p in result["controller"]["serialized_default_slots"]], [1]*4)
        self.assertNotEqual(result["component"]["sha256"], result["controller"]["sha256"])
        self.assertFalse(result["qualification_credit"])

    def test_articulum_manual_mode_retains_but_does_not_execute_automatic_plan(self):
        component, controller, case = components(False)
        result = state.decode_tts_state(component, controller, case)
        self.assertEqual(len(component), 4744)
        self.assertFalse(result["component"]["automatic_articulation"])
        plan = result["component"]["inactive_articulation_plan"]
        self.assertEqual(plan["count"], 12)
        self.assertEqual(plan["unused_frames_checked"], 84)
        self.assertIn("not exercised", plan["scope"])
        self.assertFalse(result["controller"]["present"])

    def test_source_tree_and_factory_roles_cannot_be_substituted(self):
        component, controller, case = components()
        for field in ("sha", "tree"):
            other = copy.deepcopy(case)
            other["source"][field] = "0"*40
            with self.subTest(field=field), self.assertRaises(ValueError):
                state.decode_tts_state(component, controller, other)
        other = copy.deepcopy(case)
        other["plugin"]["class_id"], other["plugin"]["controller_id"] = (
            other["plugin"]["controller_id"], other["plugin"]["class_id"])
        with self.assertRaises(ValueError):
            state.decode_tts_state(component, controller, other)

    def test_ordered_parameter_inventory_and_numeric_types_are_required(self):
        component, controller, case = components()
        for mutate in (
            lambda x: x["parameters"].reverse(),
            lambda x: x["plugin"]["parameters"][0].update(id="2106"),
            lambda x: x["parameters"][0].update(value=True),
            lambda x: x["parameters"][0].update(value=math.nan),
            lambda x: x["expected"].update(parameter_tolerance=True),
            lambda x: x["expected"].update(parameter_tolerance=.001),
            lambda x: x.update(state_setup="one_silent_processing_block"),
            lambda x: x["parameters"][5].update(value=1),
        ):
            other = copy.deepcopy(case)
            mutate(other)
            with self.assertRaises(ValueError):
                state.decode_tts_state(component, controller, other)

    def test_component_size_type_and_magic_are_exact_before_decoding(self):
        component, controller, case = components()
        for value in (component[:-1], component+b"\0", bytearray(component),
                      changed(component, 0, b"LGC2"), b"AR03"+component[4:]):
            with self.subTest(size=len(value)), self.assertRaises(ValueError):
                state.decode_tts_state(value, controller, case)

    def test_processor_values_must_be_finite_in_range_and_configured(self):
        component, controller, case = components()
        for value in (math.nan, math.inf, -.1, 1.1, .75):
            with self.subTest(value=value), self.assertRaises(ValueError):
                state.decode_tts_state(changed(component, 4, struct.pack("<f", value)), controller, case)

    def test_controller_absence_or_extra_section_never_gets_state_credit(self):
        component, controller, case = components()
        for bad in (None, b"", controller[:-1], component):
            with self.assertRaises(ValueError):
                state.decode_tts_state(component, bad, case)
        art, _, art_case = components(False)
        for extra in (b"", controller):
            with self.assertRaises(ValueError):
                state.decode_tts_state(art, extra, art_case)

    def test_controller_bank_flags_and_each_embedded_phrase_are_checked(self):
        component, controller, case = components()
        mutations = [(0, b"LG02"), (4, b"\x01"), (7, b"\x02")]
        for slot in range(4):
            mutations.extend([(8+slot*852, b"PH01"), (8+slot*852+8, struct.pack("<I", 2))])
        for offset, data in mutations:
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                state.decode_tts_state(component, changed(controller, offset, data), case)

    def test_logos_generation_is_observed_while_zero_is_invalid(self):
        component, controller, case = components()
        result = state.decode_tts_state(changed(component, 32, struct.pack("<I", 3)), controller, case)
        self.assertEqual(result["component"]["authored_phrase"]["generation"], 3)
        with self.assertRaises(ValueError):
            state.decode_tts_state(changed(component, 32, bytes(4)), controller, case)

    def test_phrase_content_timing_and_unused_storage_are_all_checked(self):
        component, controller, case = components()
        # Body-relative: count, text-size, mode, truncation, unsupported, text,
        # active/unused phone, active/unused duration, stress and pitch.
        for offset, payload in ((4, b"\x0b\0"), (6, b"\x0c\0"), (8, b"\x01"),
                                (9, b"\x01"), (10, b"\x01\0"), (12, b"x"),
                                (268, b"\x01"), (363, b"\x01"), (364, b"\x56\0"),
                                (554, b"\x63\0"), (556, b"\x01"), (843, b"\x01")):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                state.decode_tts_state(changed(component, 32+offset, payload), controller, case)

    def test_articulum_mode_reserved_bytes_and_phrase_generation_are_exact(self):
        component, controller, case = components(False)
        for offset, payload in ((32, b"\x01"), (33, b"\x01"), (35, b"\x01"),
                                (36, b"PH01"), (40, struct.pack("<I", 1)),
                                (44, struct.pack("<I", 2))):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                state.decode_tts_state(changed(component, offset, payload), controller, case)

    def test_articulation_plan_header_must_agree_with_the_saved_phrase(self):
        component, controller, case = components(False)
        for offset, payload in ((0, b"AP02"), (4, struct.pack("<I", 2)),
                                (8, struct.pack("<I", 2)), (12, b"\x0b\0"),
                                (14, b"\x01"), (15, b"\x01")):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                state.decode_tts_state(changed(component, 888+offset, payload), controller, case)

    def test_active_and_unused_plan_frames_reject_tampering_and_nonfinite_values(self):
        component, controller, case = components(False)
        for offset, payload in ((16, struct.pack("<f", math.nan)),
                                (16, struct.pack("<f", .9)),
                                (52, struct.pack("<h", 1)),
                                (54, struct.pack("<H", 86)),
                                (16+95*40, struct.pack("<f", .51)),
                                (54+95*40, struct.pack("<H", 99))):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                state.decode_tts_state(changed(component, 888+offset, payload), controller, case)


if __name__ == "__main__":
    unittest.main()
