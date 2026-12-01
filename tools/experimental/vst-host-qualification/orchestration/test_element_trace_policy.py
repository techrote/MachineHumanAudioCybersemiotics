import copy
import unittest
from element_trace_policy import trace_requested, verify_element_trace


def window(frames, events):
    return dict(native_input_midi_trace_complete=True, native_input_midi_overflow=False,
                native_input_midi_messages=events, native_input_midi_capture_capacity=256,
                native_input_midi_byte_capacity=16, native_input_midi_total_count=len(events),
                native_input_midi_captured_count=len(events), native_input_midi_events=len(events),
                native_input_midi_events_before=0, native_input_midi_events_after=len(events),
                native_processed_frames=frames, native_process_calls=frames//256)


class TracePolicy(unittest.TestCase):
    def setUp(self):
        self.case = dict(block_size=256, frame_count=96000, state_setup='one_silent_processing_block')
        self.report = dict(state_setup={'audio': window(256, [])}, audio=window(96000, [
            dict(frame=512, sample_offset=0, bytes=[144, 60, 95]),
            dict(frame=47999, sample_offset=127, bytes=[128, 67, 0])]))

    def test_opt_in(self):
        self.assertTrue(trace_requested('element', '1'))
        for host in ('element', 'bespoke'):
            for value in ('', '0'):
                self.assertFalse(trace_requested(host, value))
        for host, value in [('bespoke', '1'), ('element', 'true'), ('element', ' 1')]:
            with self.assertRaises(ValueError):
                trace_requested(host, value)

    def test_actual_not_expected_timing(self):
        self.assertEqual(verify_element_trace(self.report, self.case)['primary_event_count'], 2)

    def test_missing_setup_or_primary(self):
        for key in ('state_setup', 'audio'):
            report = copy.deepcopy(self.report)
            del report[key]
            with self.assertRaises(ValueError):
                verify_element_trace(report, self.case)

    def test_invalid_fields(self):
        for key, value in [('native_input_midi_trace_complete', False), ('native_input_midi_overflow', True),
                           ('native_input_midi_captured_count', 1), ('native_input_midi_total_count', True),
                           ('native_input_midi_events_before', 1), ('native_input_midi_events_after', 3),
                           ('native_process_calls', 374), ('native_processed_frames', 95999),
                           ('native_input_midi_byte_capacity', 17), ('native_input_midi_capture_capacity', 255)]:
            report = copy.deepcopy(self.report)
            report['audio'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_element_trace(report, self.case)

    def test_invalid_event(self):
        for key, value in [('frame', 511), ('sample_offset', 256), ('bytes', [128, 256]), ('bytes', [True])]:
            report = copy.deepcopy(self.report)
            report['audio']['native_input_midi_messages'][1][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                verify_element_trace(report, self.case)

    def test_nonempty_setup(self):
        report = copy.deepcopy(self.report)
        report['state_setup']['audio'] = window(256, [dict(frame=0, sample_offset=0, bytes=[208, 63])])
        with self.assertRaises(ValueError):
            verify_element_trace(report, self.case)


if __name__ == '__main__':
    unittest.main()
