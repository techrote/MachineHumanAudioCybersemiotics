"""Narrow opt-in for actual Element MIDI capture; no fixture timing claims."""

def trace_requested(host, value):
    if value not in ('', '0', '1'):
        raise ValueError('invalid MHAC_ELEMENT_MIDI_TRACE value')
    if value == '1' and host != 'element':
        raise ValueError('Element MIDI trace requires Element host')
    return value == '1'


def verify_window(audio, frames, block, before):
    def need(condition, message):
        if not condition:
            raise ValueError('Element MIDI trace: ' + message)
    need(isinstance(audio, dict), 'missing observation window')
    need(audio.get('native_input_midi_trace_complete') is True and
         audio.get('native_input_midi_overflow') is False, 'incomplete or overflowed capture')
    events = audio.get('native_input_midi_messages')
    need(isinstance(events, list) and len(events) <= 256, 'missing or oversized sequence')
    for key, value in (
        ('native_input_midi_capture_capacity', 256), ('native_input_midi_byte_capacity', 16),
        ('native_input_midi_total_count', len(events)), ('native_input_midi_captured_count', len(events)),
        ('native_input_midi_events', len(events)), ('native_input_midi_events_before', before),
        ('native_input_midi_events_after', before + len(events)), ('native_processed_frames', frames),
        ('native_process_calls', (frames + block - 1) // block),
    ):
        need(type(audio.get(key)) is int and audio[key] == value, key + ' mismatch')
    previous = -1
    for event in events:
        need(isinstance(event, dict) and set(event) == {'frame', 'sample_offset', 'bytes'}, 'event shape')
        frame, offset, data = event['frame'], event['sample_offset'], event['bytes']
        need(type(frame) is int and 0 <= frame < frames and frame >= previous and
             type(offset) is int and offset == frame % block, 'event time/order')
        need(isinstance(data, list) and 1 <= len(data) <= 16 and
             all(type(b) is int and 0 <= b <= 255 for b in data), 'event bytes')
        previous = frame
    return len(events)


def verify_element_trace(report, case):
    block = case['block_size']
    if case.get('state_setup'):
        setup = report.get('state_setup')
        if not isinstance(setup, dict) or verify_window(setup.get('audio'), block, block, 0) != 0:
            raise ValueError('Element MIDI trace: expected empty actual setup window')
    count = verify_window(report.get('audio'), case['frame_count'], block, 0)
    return {'status': 'PASS', 'primary_event_count': count, 'scope': 'actual capture completeness only'}
