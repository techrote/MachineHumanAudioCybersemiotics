"""Generate and verify the editable, DAW-neutral MHAC workshop session.
No MIDI/audio dependency; source is explicit authored data, not a host session.
"""
import argparse
import csv
import io
import json
import pathlib
import struct

TRACKS = ("logos", "articulum", "polyphoneme", "semantic-voices")
def need(condition, message):
    if not condition:
        raise ValueError(message)

def vlq(number):
    need(isinstance(number, int) and 0 <= number <= 0x0FFFFFFF, "MIDI delta bounds")
    buf = [number & 127]
    while number >> 7:
        number >>= 7
        buf.append((number & 127) | 128)
    return bytes(reversed(buf))

def chunk(name, data):
    return name + struct.pack(">I", len(data)) + data

def meta(kind, data):
    return bytes([255, kind]) + vlq(len(data)) + data

def validate(score):
    need(score.get("schema") == "MHAC-WORKSHOP-SESSION-1", "score schema")
    need(score.get("tempo_bpm") == 120 and score.get("ppq") == 480 and score.get("sample_rate") == 48000,
         "reference tempo/PPQ/rate contract")
    beats = score.get("beats")
    need(type(beats) is int and 1 <= beats <= 240, "bounded score length")
    total = beats * score["ppq"]
    need(tuple(t["id"] for t in score["tracks"]) == TRACKS, "four ordered instrument tracks")
    events = {}
    for track in score["tracks"]:
        need(isinstance(track["notes"], list) and 0 < len(track["notes"]) <= 1024, "note capacity")
        seq = []
        for idx, n in enumerate(track["notes"], 1):
            tick, duration, channel, pitch, velocity = (n[k] for k in ("tick", "duration", "channel", "pitch", "velocity"))
            need(all(type(x) is int for x in (tick, duration, channel, pitch, velocity)), "integer MIDI fields")
            need(0 <= tick < total and 0 < duration <= total-tick and 1 <= channel <= 16 and
                 0 <= pitch <= 127 and 1 <= velocity <= 127, "note field bounds")
            need(channel <= (8 if track["id"] == "polyphoneme" else 1), "instrument channel contract")
            # Off before on at equal timestamps; note IDs stable in source order.
            seq.append((tick, 1, channel-1, pitch, velocity, idx))
            seq.append((tick+duration, 0, channel-1, pitch, 0, idx))
        seq.sort()
        active = {}
        for tick, on, ch, pitch, velocity, nid in seq:
            key = (ch, pitch)
            if on:
                need(key not in active, "overlapping identical MIDI key")
                active[key] = nid
                need(len(active) <= (8 if track["id"] == "polyphoneme" else 1), "instrument voice capacity")
            else:
                need(active.get(key) == nid, "orphan or misordered release")
                del active[key]
        need(not active, "unreleased notes")
        events[track["id"]] = seq
    return total, events

def midi_bytes(score, total, events):
    tempo = 500000
    tempo_track = (b"\x00" + meta(3, b"Folded Light - reference tempo") +
                   b"\x00" + meta(81, tempo.to_bytes(3, "big")) +
                   b"\x00" + meta(88, bytes([4, 2, 24, 8])) +
                   vlq(total) + meta(47, b""))
    out = chunk(b"MThd", struct.pack(">HHH", 1, 5, 480)) + chunk(b"MTrk", tempo_track)
    for track in score["tracks"]:
        seq = events[track["id"]]
        data = bytearray(b"\x00" + meta(3, track["instrument"].encode("ascii")))
        last = 0
        for tick, on, ch, pitch, velocity, _ in seq:
            data.extend(vlq(tick-last))
            data.extend((0x90|ch if on else 0x80|ch, pitch, velocity))
            last = tick
        data.extend(vlq(total-last) + meta(47, b""))
        out += chunk(b"MTrk", bytes(data))
    return out

def read_vlq(data, pos):
    value = 0
    for _ in range(4):
        need(pos < len(data), "truncated MIDI delta")
        b = data[pos]
        pos += 1
        value = (value << 7) | (b & 127)
        if b < 128:
            return value, pos
    raise ValueError("oversized MIDI delta")

def verify_midi(data, total, events):
    # Parse the emitted standard file independently of the writer's offsets.
    need(data[:14] == b"MThd\x00\x00\x00\x06\x00\x01\x00\x05\x01\xe0", "SMF1 header")
    pos = 14
    for index in range(5):
        need(data[pos:pos+4] == b"MTrk" and pos+8 <= len(data), "MIDI track")
        length = struct.unpack_from(">I", data, pos+4)[0]
        end = pos+8+length
        need(end <= len(data), "MIDI track truncation")
        track = data[pos+8:end]
        off = 0
        time = 0
        found = []
        ended = False
        tempo = None
        while off < len(track):
            delta, off = read_vlq(track, off)
            time += delta
            need(off < len(track), "MIDI status")
            status = track[off]
            off += 1
            if status == 255:
                kind = track[off]
                off += 1
                size, off = read_vlq(track, off)
                need(off+size <= len(track), "meta chunk")
                if kind == 81:
                    tempo = int.from_bytes(track[off:off+size], "big")
                off += size
                if kind == 47:
                    need(size == 0 and off == len(track), "end-of-track")
                    ended = True
            else:
                need(status & 240 in (128,144) and off+2 <= len(track), "explicit note status")
                on = int((status & 240) == 144)
                found.append((time, on, status & 15, track[off], track[off+1]))
                off += 2
        need(ended and time == total, "exact track duration")
        if index == 0:
            need(tempo == 500000 and not found, "tempo track")
        else:
            need(found == [e[:5] for e in events[TRACKS[index-1]]], "MIDI event replay mismatch")
        pos = end
    need(pos == len(data), "MIDI trailing data")

def csv_bytes(seq):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("frame", "on", "channel", "pitch", "velocity", "id"))
    for tick, on, ch, pitch, vel, nid in seq:
        writer.writerow((tick*50, on, ch, pitch, vel, nid))
    return out.getvalue().encode("ascii")

def payloads(score):
    total, events = validate(score)
    midi = midi_bytes(score, total, events)
    verify_midi(midi, total, events)
    result = {"folded-light.mid": midi, "session-frames.txt": (str(total*50)+"\n").encode("ascii")}
    for name, seq in events.items():
        result[name+".csv"] = csv_bytes(seq)
    return result

def build(source, out):
    score = json.loads(source.read_text(encoding="utf-8"))
    result = payloads(score)
    out.mkdir(parents=True, exist_ok=True)
    (out/"score.json").write_bytes(source.read_bytes())
    (out/"workshop_session.py").write_bytes(pathlib.Path(__file__).read_bytes())
    for name, data in result.items():
        (out/name).write_bytes(data)
    verify(out)
    print("WORKSHOP_SESSION_PASS", score["title"], len(score["tracks"]), score["beats"], "beats")

def verify(out):
    score = json.loads((out/"score.json").read_text(encoding="utf-8"))
    for name, data in payloads(score).items():
        need((out/name).read_bytes() == data, "session payload mismatch: "+name)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=pathlib.Path)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.out)
        print("WORKSHOP_SESSION_VERIFY_PASS")
    else:
        need(args.source is not None, "source required")
        build(args.source, args.out)

if __name__ == "__main__":
    main()
