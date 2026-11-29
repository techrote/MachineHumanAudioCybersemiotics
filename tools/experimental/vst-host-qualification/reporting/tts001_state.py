#!/usr/bin/env python3
"""Bounded data-only decoders for the exact #838 default-state host fixtures.

These are readers, not plugin encoders or substitute implementations. Callers
must separately authenticate the archive, native host envelope, loaded plugin,
exact JUCE section inventory, and fresh-process observations. No code from an
artifact is imported or executed here.
"""
from __future__ import annotations

import hashlib
import math
import struct

SOURCE_SHA = "672c3384f9c0162eb4fb83f7ec4685e7aee2ab23"
SOURCE_TREE = "5371c70eed80e2a6d1813942f6a928597cefb132"
SOURCE_FILES = {
    "state.hpp": "ad2ceaa0241b9b92a9177e4c59d8f961e6bf3deb",
    "phrase_authoring.hpp": "4f43e3f0e8255109765a115d052c5f7e50b1d67d",
    "phonetics.hpp": "c55717526416df77b73b3d75ee88a738af9a1db1",
    "articulation.hpp": "38d4677e2c7683bf71820af1557021cfb390d1bd",
    "logos_vst3.cpp": "79020a26477712ea84f36da080e5920cec05894f",
    "articulum_vst3.cpp": "e3163756e5b42360d5246b1a6a848ed174995d84",
}
PROFILES = {
    "MHAC LOGOS": ("E3B14C6F32DA44F1A221D9836F4AC587",
                   "8D4750C2B91E4F36A3F7C0125EDE2B9A", 2100),
    "MHAC ARTICULUM": ("5F86D4A1C7284A91B8C12F7DE09A6354",
                       "D21A8E9063CF4B109A287E5B4471C2DF", 2200),
}
DEFAULT_TEXT = b"machine voice"
DEFAULT_PHONES = [13, 1, 22, 3, 14, 2, 0, 18, 4, 3, 19, 2]
DEFAULT_DURATIONS = [85, 130, 75, 110, 80, 120, 80, 80, 130, 110, 85, 120]
FRAME_FIELDS = ["tongue_front", "tongue_height", "lip_round", "aspiration", "nasal",
                "voicing", "fricative", "closure", "effort"]
# Source phonetic specifications used by the one declared default phrase:
# first formant, second formant, voiced amount, noise amount.
DEFAULT_SPECS = {
    13: (300, 1000, 1, .03), 1: (750, 1200, 1, .02),
    22: (350, 1900, .1, .95), 3: (300, 2300, 1, .01),
    14: (350, 1500, 1, .04), 2: (520, 1900, 1, .02),
    0: (500, 1500, 0, 0), 18: (350, 1400, .6, .50),
    4: (500, 900, 1, .02), 19: (250, 2200, 0, 1),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bounded_bytes(data, size, label):
    need(type(data) is bytes and len(data) == size, label + " size/type differs")


def fixture_profile(case):
    need(isinstance(case, dict) and case.get("source") == {
        "repository": "techrote/MachineHumanAudioCybersemiotics",
        "sha": SOURCE_SHA, "tree": SOURCE_TREE}, "Unbound TTS source/tree")
    plugin = case.get("plugin", {})
    name = plugin.get("name")
    need(name in PROFILES, "Unbound TTS instrument")
    cid, controller, first = PROFILES[name]
    need(plugin.get("type") == "instrument" and plugin.get("class_id") == cid and
         plugin.get("controller_id") == controller, "Different processor/controller role")
    ids = [str(first + i) for i in range(7)]
    parameters, identity = case.get("parameters"), plugin.get("parameters")
    need(isinstance(parameters, list) and len(parameters) == 7 and
         isinstance(identity, list) and len(identity) == 7 and
         all(isinstance(p, dict) for p in parameters + identity) and
         [p.get("id") for p in parameters] == ids and
         [p.get("id") for p in identity] == ids, "Different ordered seven-parameter inventory")
    wanted = [p.get("value") for p in parameters]
    need(all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in wanted),
         "Invalid configured parameter value")
    tolerance = case.get("expected", {}).get("parameter_tolerance")
    need(type(tolerance) in (int, float) and math.isfinite(tolerance) and
         0 <= tolerance <= 1e-6, "Unbound parameter tolerance")
    if name == "MHAC LOGOS":
        need(wanted[5] == 0, "Default-phrase reader cannot accept another phrase program")
    need(case.get("state_setup") == "one_silent_processing_block_with_native_initial_midi",
         "Default active-save decoder cannot qualify another setup policy")
    return name, ids, wanted, tolerance


def phrase_body(data, *, layout):
    """LG02 and PH02 have different 12-byte metadata field orders."""
    bounded_bytes(data, 844, "Authored phrase body")
    if layout == "LG02":
        generation, count, text_bytes, mode, truncated, unsupported = struct.unpack_from("<IHHBBH", data)
    elif layout == "PH02":
        generation, count, text_bytes, unsupported, mode, truncated = struct.unpack_from("<IHHHBB", data)
    else:
        raise ValueError("Unknown phrase metadata layout")
    need(generation > 0 and count == 12 and text_bytes == len(DEFAULT_TEXT) and
         mode == 0 and truncated == 0 and unsupported == 0,
         "Source-default phrase metadata/content differs")
    text = data[12:268]
    need(text == DEFAULT_TEXT + bytes(256 - len(DEFAULT_TEXT)),
         "Default phrase text or unused text storage differs")
    phones = list(data[268:364])
    durations = list(struct.unpack_from("<96H", data, 364))
    stresses = list(struct.unpack_from("<96b", data, 556))
    pitches = list(struct.unpack_from("<96h", data, 652))
    need(phones == DEFAULT_PHONES + [0] * 84 and
         durations == DEFAULT_DURATIONS + [100] * 84 and
         stresses == [0] * 96 and pitches == [0] * 96,
         "Default phoneme/timing/stress/pitch or unused storage differs")
    return {"metadata_layout": layout, "body_sha256": digest(data),
            "generation": generation, "count": count, "text_bytes": text_bytes,
            "text": DEFAULT_TEXT.decode("ascii"), "mode": "OneShot",
            "truncated": False, "unsupported_characters": 0,
            "phones": phones[:count], "durations_ms": durations[:count],
            "stresses": stresses[:count], "pitch_cents": pitches[:count],
            "unused_slots_checked": 84,
            "scope": "Source-default content; no authored editing or generation-one assumption for LOGOS component"}


def phrase_wire(data):
    bounded_bytes(data, 852, "PH02 phrase wire")
    need(data[:4] == b"PH02" and struct.unpack_from("<I", data, 4)[0] == 2,
         "Wrong PH02 format/version")
    result = phrase_body(data[8:], layout="PH02")
    return {**result, "wire_sha256": digest(data), "wire_bytes": len(data), "version": 2}


def expected_default_frame(phone):
    f1, f2, voiced, noise = DEFAULT_SPECS[phone]
    values = [max(0, min(1, (f2 - 800) / 1700)),
              max(0, min(1, (900 - f1) / 650)), .2, noise, 0, voiced, 0, 0, .62]
    if phone == 4:  # O
        values[2] = .82
    elif phone == 13:  # M
        values[2], values[4], values[7] = .45, .92, .72
    elif phone == 14:  # N
        values[4], values[7] = .88, .65
    elif phone == 18:  # V
        values[6], values[2] = .72, .18
    elif phone == 19:  # S
        values[6], values[0] = 1, .88
    elif phone == 22:  # CH
        values[6], values[7], values[0] = .82, .42, .72
    elif phone == 0:
        values[5], values[3], values[6], values[8] = 0, 0, 0, 0
    return values


def articulation_wire(data, phrase):
    bounded_bytes(data, 3856, "AP01 articulation wire")
    need(data[:4] == b"AP01", "Wrong articulation plan magic")
    version, generation, count, mode, reserved = struct.unpack_from("<IIHBB", data, 4)
    need(version == 1 and generation == phrase["generation"] == 1 and
         count == phrase["count"] == 12 and mode == 0 and reserved == 0,
         "Inactive default articulation plan header differs")
    observed = []
    for index in range(96):
        values = list(struct.unpack_from("<9f", data, 16 + index * 40))
        pitch, duration = struct.unpack_from("<hH", data, 52 + index * 40)
        need(all(math.isfinite(v) and 0 <= v <= 1 for v in values),
             "Nonfinite/out-of-range articulation value")
        expected = (expected_default_frame(DEFAULT_PHONES[index]) if index < count else
                    [.5, .5, .2, .05, 0, 1, 0, 0, .75])
        expected_duration = DEFAULT_DURATIONS[index] if index < count else 100
        need(all(abs(a - b) <= 1e-6 for a, b in zip(values, expected)) and
             pitch == 0 and duration == expected_duration,
             "Source-default articulation frame or unused storage differs")
        if index < count:
            observed.append({**dict(zip(FRAME_FIELDS, values)), "pitch_cents": pitch,
                             "duration_ms": duration})
    return {"magic": "AP01", "version": version, "generation": generation,
            "count": count, "mode": "OneShot", "sha256": digest(data),
            "byte_size": len(data), "frames": observed, "unused_frames_checked": 84,
            "source_float_tolerance": 1e-6,
            "scope": "Serialized inactive default plan; automatic articulation processing is not exercised"}


def decode_tts_state(component, controller, case):
    """Decode actual sections; callers must enforce exact native XML inventory."""
    name, ids, wanted, tolerance = fixture_profile(case)
    size, magic = (876, b"LG02") if name == "MHAC LOGOS" else (4744, b"AR03")
    bounded_bytes(component, size, "Processor component")
    need(component[:4] == magic, "Processor state magic/role differs")
    values = list(struct.unpack_from("<7f", component, 4))
    need(all(math.isfinite(v) and 0 <= v <= 1 for v in values),
         "Nonfinite/out-of-range processor parameters")
    need(all(abs(a - b) <= tolerance for a, b in zip(values, wanted)),
         "Saved processor parameters differ from declared active-save configuration")
    decoded = {"magic": magic.decode("ascii"), "byte_size": len(component),
               "sha256": digest(component), "parameter_ids": ids,
               "decoded_parameter_values": values, "configured_values_match": True}
    if name == "MHAC LOGOS":
        decoded["authored_phrase"] = phrase_body(component[32:], layout="LG02")
        bounded_bytes(controller, 3416, "LOGOS controller preset-bank")
        need(controller[:4] == b"LGC2" and controller[4:8] == bytes(4),
             "Default LOGOS controller preset-bank magic/validity differs")
        slots = [phrase_wire(controller[8 + i * 852:8 + (i + 1) * 852]) for i in range(4)]
        need(all(slot["generation"] == 1 for slot in slots),
             "Default inactive controller slot generation differs")
        controller_observation = {"magic": "LGC2", "byte_size": len(controller),
                                  "sha256": digest(controller), "valid_slots": [False] * 4,
                                  "serialized_default_slots": slots,
                                  "scope": "Four unused preset slots are serialized independently of processor phrase state"}
    else:
        need(controller is None, "Unexpected ARTICULUM controller state section")
        need(component[32:36] == bytes(4), "ARTICULUM is not the declared manual-tract/default mode")
        phrase = phrase_wire(component[36:888])
        need(phrase["generation"] == 1, "Manual default phrase generation differs")
        decoded.update({"automatic_articulation": False, "authored_phrase": phrase,
                        "inactive_articulation_plan": articulation_wire(component[888:], phrase)})
        controller_observation = {"present": False, "scope": "Pinned ARTICULUM controller has no serialized controller-state section"}
    return {"source_sha": SOURCE_SHA, "source_tree": SOURCE_TREE, "source_files": dict(SOURCE_FILES),
            "plugin_name": name, "component": decoded, "controller": controller_observation,
            "qualification_credit": False, "promotion_authorized": False,
            "scope": "Independent source-bound native-state data inspection only; host process restoration and audio require separate witnesses"}
