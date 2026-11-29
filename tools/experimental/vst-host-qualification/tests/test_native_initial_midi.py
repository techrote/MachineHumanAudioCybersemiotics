"""Adversarial checks for explicitly declared native initialization MIDI.

Synthetic data tests the contract only. It is not a native callback, host,
audio, editor or module-qualification witness.
"""
import copy
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from common import (NATIVE_INITIAL_MIDI_SETUP, QualificationError, load_json,
                    validate_manifest, validate_setup_midi_sequence)
from run import (validate_primary_midi_observation, validate_state_setup,
                 validate_state_setup_midi)


def sequence():
    return [{"sample_offset": 0, "bytes": [208, 63]} for _ in range(17)]


def fixture():
    value = load_json(ROOT / "fixtures/instruments/polyphoneme-default-score-windows-active-state.json")
    value["state_setup"] = NATIVE_INITIAL_MIDI_SETUP
    value["state_setup_midi_by_host"] = {"element": [], "bespoke": sequence()}
    value["state_setup_rationale"] = "Synthetic policy check; no native qualification credit."
    return value


def setup_midi(host):
    values = sequence() if host == "bespoke" else []
    return {"midi_event_count": len(values), "native_input_midi_messages": values,
            "native_input_midi_total_count": len(values), "native_input_midi_overflow": False,
            "native_input_midi_events_before": 0, "native_input_midi_events_after": len(values)}


def primary():
    events = [{"frame": 512, "sample_offset": 0, "bytes": [144, 60, 95]},
              {"frame": 512, "sample_offset": 0, "bytes": [208, 63]},
              {"frame": 32000, "sample_offset": 0, "bytes": [128, 60, 0]}]
    return {"native_input_midi_messages": events, "native_input_midi_total_count": 3,
            "native_input_midi_overflow": False,
            "native_input_midi_events_before": 17, "native_input_midi_events_after": 20}


def continuity():
    return {"pre_primary_native_process_calls": 1, "pre_primary_native_processed_frames": 256,
            "pre_primary_native_input_midi_events": 17}


class NativeInitialMidiBoundaries(unittest.TestCase):
    def test_original_zero_midi_fixtures_remain_separate(self):
        for name in ("polyphoneme-default-score-linux-active-state.json",
                     "polyphoneme-default-score-windows-active-state.json"):
            original = load_json(ROOT / "fixtures/instruments" / name)
            self.assertEqual(original["state_setup"], "one_silent_processing_block")
            self.assertNotIn("state_setup_midi_by_host", original)
            validate_manifest(original)
            with self.assertRaises(QualificationError):
                validate_state_setup_midi(setup_midi("bespoke"), original, "bespoke")

    def test_additive_policies_require_exact_hosts_and_separate_mode(self):
        validate_manifest(fixture())
        for mutate in (
            lambda x: x.pop("state_setup_midi_by_host"),
            lambda x: x["state_setup_midi_by_host"].pop("element"),
            lambda x: x["state_setup_midi_by_host"].update(other=[]),
            lambda x: x["state_setup_midi_by_host"].update(element=sequence()),
            lambda x: x["state_setup_midi_by_host"].update(bespoke=[]),
            lambda x: x.update(state_setup="one_silent_processing_block"),
            lambda x: x.pop("state_setup"),
        ):
            value = fixture()
            mutate(value)
            with self.subTest(value=value.get("state_setup")), self.assertRaises(QualificationError):
                validate_manifest(value)
        for name in ("polyphoneme-default-score-linux-native-initial-midi.json",
                     "polyphoneme-default-score-windows-native-initial-midi.json"):
            actual = load_json(ROOT / "fixtures/instruments" / name)
            validate_manifest(actual)
            self.assertEqual(actual["state_setup_midi_by_host"], fixture()["state_setup_midi_by_host"])

    def test_setup_sequence_rejects_invalid_bytes_types_order_and_bounds(self):
        bad_values = (
            None, [{"sample_offset": False, "bytes": [208, 63]}],
            [{"sample_offset": 256, "bytes": [208, 63]}],
            [{"sample_offset": 0, "bytes": [208, True]}],
            [{"sample_offset": 0, "bytes": [208, 128]}],
            [{"sample_offset": 0, "bytes": [144, 60]}],
            [{"sample_offset": 0, "bytes": [208, 63, 0]}],
            [{"sample_offset": 0, "bytes": [240, 63]}],
            [{"sample_offset": 0, "bytes": [208, 63], "frame": 0}],
            [{"sample_offset": 2, "bytes": [208, 63]}, {"sample_offset": 1, "bytes": [208, 63]}],
            sequence() * 4,
        )
        for value in bad_values:
            with self.subTest(value=value), self.assertRaises(QualificationError):
                validate_setup_midi_sequence(value, 256, "synthetic")

    def test_observed_initial_sequence_must_match_exact_bytes_and_counts(self):
        for host in ("element", "bespoke"):
            observed = setup_midi(host)
            result = validate_state_setup_midi(observed, fixture(), host)
            self.assertTrue(result["exact_declared_sequence_observed"])
            self.assertEqual(result["native_input_midi_total_count"], len(observed["native_input_midi_messages"]))
        mutations = (
            lambda x: x["native_input_midi_messages"][0].update(bytes=[208, 62]),
            lambda x: x["native_input_midi_messages"][-1].update(sample_offset=1),
            lambda x: x["native_input_midi_messages"].pop(),
            lambda x: x.update(native_input_midi_total_count=16),
            lambda x: x.update(midi_event_count=True),
            lambda x: x.update(native_input_midi_overflow=True),
            lambda x: x.pop("native_input_midi_overflow"),
            lambda x: x.update(native_input_midi_events_before=1),
            lambda x: x.update(native_input_midi_events_after=18),
        )
        for mutate in mutations:
            observed = setup_midi("bespoke")
            mutate(observed)
            with self.assertRaises(QualificationError):
                validate_state_setup_midi(observed, fixture(), "bespoke")

    def test_declared_setup_retains_pre_callback_parameters_order_and_separate_audio(self):
        case = fixture()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            payload = b"\0" * (256 * 2 * 4)
            fmt = struct.pack("<HHIIHH", 3, 2, 48000, 48000 * 8, 8, 32)
            wav_data = b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(payload)) + payload
            wav = root / "setup.wav"
            wav.write_bytes(b"RIFF" + struct.pack("<I", len(wav_data)) + wav_data)
            parameters = [{**identity, "value": next(p["value"] for p in case["parameters"] if p["id"] == identity["id"])}
                          for identity in case["plugin"]["parameters"]]
            setup = {**setup_midi("bespoke"), "mode": NATIVE_INITIAL_MIDI_SETUP,
                     "timing": "after_native_restore_and_parameter_verification",
                     "order": ["native_session_loaded", "restored_parameters_verified", "silent_native_callback", "primary_render"],
                     "native_process_calls_before": 0, "native_process_calls_after": 1,
                     "stimulus_parameter_event_count": 0, "input_peak": 0,
                     "parameters_before": parameters,
                     "audio": {"wav_path": str(wav), "frames": 256, "channels": 2, "sample_rate": 48000.0,
                               "finite": True, "rms": 0, "peak": 0,
                               "native_process_calls": 1, "native_processed_frames": 256}}
            report = {"host": "bespoke", "state_setup": setup}
            result = validate_state_setup(report, case, "restore", root, root / "primary.wav", "bespoke")
            self.assertEqual(result["native_initial_midi"]["native_input_midi_total_count"], 17)
            mutations = (
                lambda x: x.update(native_process_calls_before=1),
                lambda x: x["parameters_before"][0].update(value=.2),
                lambda x: x.update(order=["native_session_loaded", "silent_native_callback",
                                         "restored_parameters_verified", "primary_render"]),
                lambda x: x["audio"].update(wav_path=str(root / "primary.wav")),
            )
            for mutate in mutations:
                changed = copy.deepcopy(report)
                mutate(changed["state_setup"])
                with self.assertRaises(QualificationError):
                    validate_state_setup(changed, case, "restore", root, root / "primary.wav", "bespoke")

    def test_primary_observation_is_actual_input_not_declared_note_count(self):
        result = validate_primary_midi_observation(primary(), fixture(), "bespoke", continuity())
        self.assertEqual(result["native_input_midi_total_count"], 3)
        self.assertNotEqual(3, sum(event["type"] in ("note_on", "note_off") for event in fixture()["stimuli"]))
        self.assertIn("separate", result["scope"])

    def test_primary_observation_rejects_time_bytes_truncation_and_overflow(self):
        for mutate in (
            lambda x: x["native_input_midi_messages"][0].update(frame=False),
            lambda x: x["native_input_midi_messages"][0].update(sample_offset=1),
            lambda x: x["native_input_midi_messages"][1].update(frame=0),
            lambda x: x["native_input_midi_messages"][-1].update(frame=96000),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[True]),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[256]),
            lambda x: x["native_input_midi_messages"][0].update(bytes=[0] * 17),
            lambda x: x.update(native_input_midi_total_count=2),
            lambda x: x.update(native_input_midi_overflow=True),
            lambda x: x.pop("native_input_midi_total_count"),
            lambda x: x.update(native_input_midi_messages=x["native_input_midi_messages"] * 86),
        ):
            value = primary()
            mutate(value)
            with self.assertRaises(QualificationError):
                validate_primary_midi_observation(value, fixture(), "bespoke", continuity())

    def test_primary_observation_cannot_hide_extra_native_callbacks(self):
        for field, value in (("pre_primary_native_process_calls", 2),
                             ("pre_primary_native_processed_frames", 512),
                             ("pre_primary_native_input_midi_events", 18)):
            report = continuity()
            report[field] = value
            with self.assertRaises(QualificationError):
                validate_primary_midi_observation(primary(), fixture(), "bespoke", report)
        audio = primary()
        audio.update(native_input_midi_events_before=18, native_input_midi_events_after=21)
        with self.assertRaises(QualificationError):
            validate_primary_midi_observation(audio, fixture(), "bespoke", continuity())

    def test_new_bespoke_mode_requires_primary_observation_without_fabricating_element_bytes(self):
        with self.assertRaises(QualificationError):
            validate_primary_midi_observation({}, fixture(), "bespoke", continuity())
        self.assertIsNone(validate_primary_midi_observation({}, fixture(), "element"))
        old = fixture()
        old["state_setup"] = "one_silent_processing_block"
        old.pop("state_setup_midi_by_host")
        self.assertIsNone(validate_primary_midi_observation({}, old, "bespoke"))

    def test_zero_mode_rejects_contradictory_new_report_fields(self):
        old = fixture()
        old["state_setup"] = "one_silent_processing_block"
        old.pop("state_setup_midi_by_host")
        for observation in (
            {"midi_event_count": 0, "native_input_midi_total_count": True},
            {"midi_event_count": 0, "native_input_midi_messages": sequence()},
            {"midi_event_count": 0, "native_input_midi_overflow": 0},
        ):
            with self.assertRaises(QualificationError):
                validate_state_setup_midi(observation, old, "bespoke")


if __name__ == "__main__":
    unittest.main()
