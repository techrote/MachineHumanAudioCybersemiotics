#!/usr/bin/env python3
"""Independent campaign-010 Bespoke archive audit.

The campaign-009 module and all helper globals remain immutable. This reader
binds the new native observer, exact setup MIDI, complete primary input bytes,
fresh native state/audio, negative evidence and optional editor boundaries.
No archived code is imported or executed.
"""
from __future__ import annotations
import base64
import copy
import json
import math
from pathlib import Path
import re
import struct
import zipfile

import audit_bespoke_campaign9 as previous

frozen, poly = previous.frozen, previous.poly
need, digest, finite = previous.need, previous.digest, previous.finite
git_blob, path, case_root, member_for = previous.git_blob, previous.path, previous.case_root, previous.member_for
fixture, acquisition, envelope = previous.fixture, previous.acquisition, previous.envelope
process_observation, graphics, plugin = previous.process_observation, previous.graphics, previous.plugin
layout_projection, topology, audio = previous.layout_projection, previous.topology, previous.audio
midi_routing, editor, exists, partial_audio = previous.midi_routing, previous.editor, previous.exists, previous.partial_audio
decode_bsk = previous.decode_bsk
REFUSALS = previous.REFUSALS
TARGET = "ed2d6f75b0df701eb6e62a16d383e5741436349f"
TARGET_TREE = "b4c12585e1d3d6dcea7cce8d4a126c2f3394e000"
PREVIOUS_HELPER = "76dbc7574cbce58b413916a9a87f3666ecfcfd89"
MODE = "one_silent_processing_block_with_native_initial_midi"
SOURCE_SEQUENCE = [{"sample_offset": 0, "bytes": [208, 63]} for _ in range(17)]
HOST_BY_PLATFORM = copy.deepcopy(previous.HOST_BY_PLATFORM)
SOURCE_OVERRIDES = json.loads(r'''{
  "linux-x86_64": {
    "adapter_source_sha256": "9adb0ff547c99e43ab5dce69f6f6c68acc850563845d921c4ce215d272c135ad",
    "adapter_files": {
      "upstream.patch": "d506ce2c2b91f3096f3707d1c93f2684a0081e31f39903b650801e84480ed778",
      "MHACQualification.h": "1f5d46c8af4d3cb50a65451a02ca689d44ce855ab026989bd166ea583e54a8f3",
      "MHACQualification.cpp": "be73be7d41f8d9c2e91510f807d4cddb8165aef8b2115d9a5eabd71540a39348",
      "build.py": "8b345eb6221be750ceb17c3479185997940c0752ebdd1a0735f69553720de40f",
      "provision_windows_opengl.py": "97dc140e32ff9775b3a9241c79ee197f6f660696bd78afab12a8e7397e931e68",
      "windows-opengl-lock.json": "2b477af6e6df6fc112dfffc20d0c80429c4187515c25fed7dd102b997b995ac4"
    },
    "normalized_patch_sha256": "eb6f0c4a871efa75444441b4df1ab52de46b479fb8145dc9b1b5d8c2b2b8c71e"
  },
  "windows-x64": {
    "adapter_source_sha256": "fe2b02d322ec6e73d072d21712585877583e2be9462051addd40b6e9e5946012",
    "adapter_files": {
      "upstream.patch": "d506ce2c2b91f3096f3707d1c93f2684a0081e31f39903b650801e84480ed778",
      "MHACQualification.h": "e59d6f4657d2df15ffa7038b1e57f353427d3c97afab116607ccefe3585d7d40",
      "MHACQualification.cpp": "5bc647c70fe8547671dcc75938635ad701b3d5ec77d0d4a66eb49236567c3156",
      "build.py": "8b345eb6221be750ceb17c3479185997940c0752ebdd1a0735f69553720de40f",
      "provision_windows_opengl.py": "97dc140e32ff9775b3a9241c79ee197f6f660696bd78afab12a8e7397e931e68",
      "windows-opengl-lock.json": "2b477af6e6df6fc112dfffc20d0c80429c4187515c25fed7dd102b997b995ac4"
    },
    "normalized_patch_sha256": "eb6f0c4a871efa75444441b4df1ab52de46b479fb8145dc9b1b5d8c2b2b8c71e"
  }
}''')
for _platform, _values in SOURCE_OVERRIDES.items():
    HOST_BY_PLATFORM[_platform].update(_values)
NEW_CASES = json.loads(r'''{
  "linux-x86_64": {
    "artifact": {
      "id": 15320844667,
      "inner_archive": {
        "path": "MHAC-VST-TTS-FOUNDRY-003.zip",
        "sha256": "335573f24e25f53703c96b41d5beaca4cfd1aba3bb615b0c8882cadf1285573a"
      },
      "name": "MHAC-VST-TTS-FOUNDRY-003-Linux",
      "run_id": 46289030240,
      "sha256": "99e6a8e1ec1c5ac4b107433a8a107a04bb64a088cab171fb9954e320c6a2680d"
    },
    "block_size": 256,
    "bundle_path": "MHACPolyphoneme.vst3",
    "case_id": "polyphoneme-default-score-linux-48k-256-native-initial-midi",
    "channels": {
      "input": 0,
      "output": 2
    },
    "coverage": {
      "authored_score_editing": false,
      "custom_editor_native_attachment": false,
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "standard_preset_import": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Attempt the real host factory's advertised custom-editor wrapper lifecycle after all core state/audio observations. Preserve native VST3 attachment and authored-control interaction as BLOCKED without direct witnesses; a visible wrapper or JUCE snapshot must not imply native attachment or verified editor contents.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.000001
    },
    "frame_count": 96000,
    "hold_reason": "The exact #837 Foundry003 M3 distribution remains Draft/HOLD with owner and catalogue gates open. Authenticated package intake permits only this additive independent-host infrastructure witness; no programme promotion, standard-preset adoption or owner listening acceptance is authorized.",
    "identity_basis": {
      "default_score_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/authoring.hpp",
      "intake_implementation_sha": "ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f",
      "intake_receipt_git_blob": "cba6c95ba72c7cb0cee9b887aec1104463d05fab",
      "intake_run_id": 46296768376,
      "package": "#837 exact Foundry003 M3 package; authenticated read-only distribution intake",
      "parameter_source_sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "parameters_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp"
    },
    "input_signal": {
      "amplitude": 0,
      "frequency": 220,
      "seed": 831,
      "type": "silence"
    },
    "module_binary": "Contents/x86_64-linux/MHACPolyphoneme.so",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal authenticated POLYPHONEME bundle must exist; another installed or rebuilt plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated processor CID must match the exact reviewed POLYPHONEME processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Malformed native host state must be refused rather than replaced with a fresh default-score graph."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This default-score MIDI-triggered case requires nonzero audio; suppressing all driving note and parameter stimuli must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "2300",
        "value": 0.6
      },
      {
        "id": "2301",
        "value": 0
      },
      {
        "id": "2302",
        "value": 0
      },
      {
        "id": "2303",
        "value": 0
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "d6115b263faa1cdf8c7372d70889c833dde1cec95252e7ee93e4f7d599ec96ca",
      "Contents/Resources/SDK-LOCK.txt": "b2bc8f2becfd68d0097d74da98c061b24d8d5ee11bbbc51ed717f6eb16363bcc",
      "Contents/Resources/moduleinfo.json": "7f2899800824bad308e0bb38e9837c79efe9036eb6e6f7720c41909dcd69fed8",
      "Contents/Resources/polyphoneme.uidesc": "4340f45236d0d0013daf16338116f7979f4acf60dd7cedaf16efcdef98e40f91",
      "Contents/x86_64-linux/MHACPolyphoneme.so": "51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033"
    },
    "platform": "linux-x86_64",
    "plugin": {
      "class_id": "83E0A7C1F9B54D62A149EC7D40A3D8B6",
      "controller_id": "2D6BE914715C48AD91FEA2B7C08356E2",
      "name": "MHAC POLYPHONEME",
      "parameters": [
        {
          "id": "2300",
          "name": "Master gain"
        },
        {
          "id": "2301",
          "name": "MIDI channel 1 lane"
        },
        {
          "id": "2302",
          "name": "Tempo sync"
        },
        {
          "id": "2303",
          "name": "Transport restart"
        }
      ],
      "type": "instrument"
    },
    "processing_witness": "native-instance-callback-count",
    "required_checks": [
      "discovery",
      "identity",
      "processing",
      "parameters",
      "state",
      "topology"
    ],
    "sample_rate": 48000,
    "schema_version": 1,
    "source": {
      "repository": "techrote/MachineHumanAudioCybersemiotics",
      "sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "tree": "c36672b5024257dcb2af4ca4f68f929243bfed0e"
    },
    "state_setup": "one_silent_processing_block_with_native_initial_midi",
    "state_setup_rationale": "This separate active-save scenario preserves the original zero-MIDI case. The pinned Bespoke VSTPlugin initializes 17 modulation slots with channel pressure 63 at offset 0; campaign 9 observed 17 actual setup input messages but did not record their bytes. This scenario requires the new native observer to confirm the exact source-derived ordered bytes, with no suppression, hidden warmup or parameter reapplication. Element explicitly declares and must observe no setup MIDI. Both hosts must verify restored parameters before any callback, then perform exactly one silent audio-input block before the separate primary render. POLYPHONEME serializes authored/default state and parameters, not transient voices or cursors.",
    "stimuli": [
      {
        "channel": 1,
        "frame": 512,
        "note": 60,
        "type": "note_on",
        "velocity": 0.75
      },
      {
        "channel": 1,
        "frame": 8192,
        "note": 64,
        "type": "note_on",
        "velocity": 0.5
      },
      {
        "channel": 1,
        "frame": 12288,
        "note": 67,
        "type": "note_on",
        "velocity": 0.5
      },
      {
        "frame": 24576,
        "id": "2300",
        "type": "parameter",
        "value": 0.4
      },
      {
        "channel": 1,
        "frame": 32000,
        "note": 60,
        "type": "note_off",
        "velocity": 0
      },
      {
        "channel": 1,
        "frame": 40000,
        "note": 64,
        "type": "note_off",
        "velocity": 0
      },
      {
        "channel": 1,
        "frame": 48000,
        "note": 67,
        "type": "note_off",
        "velocity": 0
      }
    ],
    "state_setup_midi_by_host": {
      "element": [],
      "bespoke": [
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        }
      ]
    }
  },
  "windows-x64": {
    "artifact": {
      "id": 15321228636,
      "inner_archive": {
        "path": "MHAC-VST-TTS-FOUNDRY-003.zip",
        "sha256": "be40b483f79edec6fd94056ed9f941cbd8abca3b51fe6318aea3febea9e5e244"
      },
      "name": "MHAC-VST-TTS-FOUNDRY-003-Windows",
      "run_id": 46289030240,
      "sha256": "87232d9752654820d15694e9521bc40bcdf8944f8c0af788865a54c78bc859f7"
    },
    "block_size": 256,
    "bundle_path": "MHACPolyphoneme.vst3",
    "case_id": "polyphoneme-default-score-windows-48k-256-native-initial-midi",
    "channels": {
      "input": 0,
      "output": 2
    },
    "coverage": {
      "authored_score_editing": false,
      "custom_editor_native_attachment": false,
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "standard_preset_import": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Attempt the real host factory's advertised custom-editor wrapper lifecycle after all core state/audio observations. Preserve native VST3 attachment and authored-control interaction as BLOCKED without direct witnesses; a visible wrapper or JUCE snapshot must not imply native attachment or verified editor contents.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.000001
    },
    "frame_count": 96000,
    "hold_reason": "The exact #837 Foundry003 M3 distribution remains Draft/HOLD with owner and catalogue gates open. Authenticated package intake permits only this additive independent-host infrastructure witness; no programme promotion, standard-preset adoption or owner listening acceptance is authorized.",
    "identity_basis": {
      "default_score_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/authoring.hpp",
      "intake_implementation_sha": "ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f",
      "intake_receipt_git_blob": "cba6c95ba72c7cb0cee9b887aec1104463d05fab",
      "intake_run_id": 46296768376,
      "package": "#837 exact Foundry003 M3 package; authenticated read-only distribution intake",
      "parameter_source_sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "parameters_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp"
    },
    "input_signal": {
      "amplitude": 0,
      "frequency": 220,
      "seed": 831,
      "type": "silence"
    },
    "module_binary": "Contents/x86_64-win/MHACPolyphoneme.vst3",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal authenticated POLYPHONEME bundle must exist; another installed or rebuilt plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated processor CID must match the exact reviewed POLYPHONEME processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Malformed native host state must be refused rather than replaced with a fresh default-score graph."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This default-score MIDI-triggered case requires nonzero audio; suppressing all driving note and parameter stimuli must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "2300",
        "value": 0.6
      },
      {
        "id": "2301",
        "value": 0
      },
      {
        "id": "2302",
        "value": 0
      },
      {
        "id": "2303",
        "value": 0
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/SDK-LOCK.txt": "f3a7cd5525e466e0ea2e7878ba64c2a75c44b023d6ff79fe397f77032cb3c9a7",
      "Contents/Resources/moduleinfo.json": "5c954fe2912e1b0290dc9f3f1b63ca6ec687e6b7ddff749e78f89267acf5ac61",
      "Contents/Resources/polyphoneme.uidesc": "93bc076b2a48738c275bae1384ef10779ce32243ae5bb844255d52db008fd6e1",
      "Contents/x86_64-win/MHACPolyphoneme.vst3": "6497ce6d4c433310f64566816ce3fd36712409c18540fe78b9e08b3fd4afd447",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "platform": "windows-x64",
    "plugin": {
      "class_id": "83E0A7C1F9B54D62A149EC7D40A3D8B6",
      "controller_id": "2D6BE914715C48AD91FEA2B7C08356E2",
      "name": "MHAC POLYPHONEME",
      "parameters": [
        {
          "id": "2300",
          "name": "Master gain"
        },
        {
          "id": "2301",
          "name": "MIDI channel 1 lane"
        },
        {
          "id": "2302",
          "name": "Tempo sync"
        },
        {
          "id": "2303",
          "name": "Transport restart"
        }
      ],
      "type": "instrument"
    },
    "processing_witness": "native-instance-callback-count",
    "required_checks": [
      "discovery",
      "identity",
      "processing",
      "parameters",
      "state",
      "topology"
    ],
    "sample_rate": 48000,
    "schema_version": 1,
    "source": {
      "repository": "techrote/MachineHumanAudioCybersemiotics",
      "sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "tree": "c36672b5024257dcb2af4ca4f68f929243bfed0e"
    },
    "state_setup": "one_silent_processing_block_with_native_initial_midi",
    "state_setup_rationale": "This separate active-save scenario preserves the original zero-MIDI case. The pinned Bespoke VSTPlugin initializes 17 modulation slots with channel pressure 63 at offset 0; campaign 9 observed 17 actual setup input messages but did not record their bytes. This scenario requires the new native observer to confirm the exact source-derived ordered bytes, with no suppression, hidden warmup or parameter reapplication. Element explicitly declares and must observe no setup MIDI. Both hosts must verify restored parameters before any callback, then perform exactly one silent audio-input block before the separate primary render. POLYPHONEME serializes authored/default state and parameters, not transient voices or cursors.",
    "stimuli": [
      {
        "channel": 1,
        "frame": 512,
        "note": 60,
        "type": "note_on",
        "velocity": 0.75
      },
      {
        "channel": 1,
        "frame": 8192,
        "note": 64,
        "type": "note_on",
        "velocity": 0.5
      },
      {
        "channel": 1,
        "frame": 12288,
        "note": 67,
        "type": "note_on",
        "velocity": 0.5
      },
      {
        "frame": 24576,
        "id": "2300",
        "type": "parameter",
        "value": 0.4
      },
      {
        "channel": 1,
        "frame": 32000,
        "note": 60,
        "type": "note_off",
        "velocity": 0
      },
      {
        "channel": 1,
        "frame": 40000,
        "note": 64,
        "type": "note_off",
        "velocity": 0
      },
      {
        "channel": 1,
        "frame": 48000,
        "note": 67,
        "type": "note_off",
        "velocity": 0
      }
    ],
    "state_setup_midi_by_host": {
      "element": [],
      "bespoke": [
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        },
        {
          "sample_offset": 0,
          "bytes": [
            208,
            63
          ]
        }
      ]
    }
  }
}''')
DECLARED_SCOPE = {
    "integration_target": "instrumented Bespoke application with one plugin and native routing",
    "primary_midi_inventory": "complete bounded input bytes and fixture times checked when available",
    "pre_primary_native_counters": "actual callback/frame/MIDI continuity checked when available",
    "setup_midi_inventory": "actual bounded input bytes checked when available",
    "full_semantic_note_ownership": False, "separate_pre_save_counter": False,
    "custom_editor_native_attachment": False, "authored_control_interaction": False,
    "stock_application": False, "physical_owner_audition": False,
}


def helper_sources():
    observed = previous.helper_sources()
    source = Path(previous.__file__)
    need(source.stat().st_size <= 128 * 1024, "Oversized immutable Bespoke helper")
    data = source.read_bytes()
    need(git_blob(data) == PREVIOUS_HELPER, "Campaign009 helper source changed")
    observed[previous.__name__] = {"git_blob": git_blob(data), "sha256": digest(data), "byte_size": len(data)}
    return observed


def input_midi(value, case, *, primary):
    events = value.get("native_input_midi_messages")
    need(isinstance(events, list) and len(events) <= 256, "Native MIDI sequence absent or exceeds capacity")
    for key, wanted in (("native_input_midi_total_count", len(events)),
                        ("native_input_midi_captured_count", len(events)),
                        ("native_input_midi_capture_capacity", 256), ("native_input_midi_byte_capacity", 16)):
        need(type(value.get(key)) is int and value[key] == wanted, "Native MIDI counter/capacity differs: " + key)
    need(value.get("native_input_midi_overflow") is False, "Native MIDI capture overflowed or is incomplete")
    previous_frame = -1
    for event in events:
        wanted = {"sample_offset", "bytes", "frame"} if primary else {"sample_offset", "bytes"}
        need(isinstance(event, dict) and set(event) == wanted, "Native MIDI event field inventory differs")
        offset, data = event["sample_offset"], event["bytes"]
        need(type(offset) is int and 0 <= offset < case["block_size"], "Native MIDI offset outside actual block")
        need(isinstance(data, list) and 1 <= len(data) <= 16 and
             all(type(byte) is int and 0 <= byte <= 255 for byte in data), "Native MIDI byte/type bound violated")
        frame = event["frame"] if primary else offset
        maximum = case["frame_count"] if primary else case["block_size"]
        need(type(frame) is int and previous_frame <= frame < maximum and frame >= 0 and
             (not primary or frame % case["block_size"] == offset), "Native MIDI frame/order differs")
        previous_frame = frame
    return events


def setup_midi(setup, case):
    events = input_midi(setup, case, primary=False)
    if case.get("state_setup") == MODE:
        need(case.get("state_setup_midi_by_host") == {"element": [], "bespoke": SOURCE_SEQUENCE},
             "Exact pinned native initialization declaration differs")
        wanted = SOURCE_SEQUENCE
    else:
        need(case.get("state_setup") == "one_silent_processing_block" and
             "state_setup_midi_by_host" not in case, "Original setup mode was reinterpreted")
        wanted = []
    need(events == wanted, "Actual setup MIDI differs from its exact declared bytes/offsets/order")
    for key, expected in (("midi_event_count", len(events)),
                          ("native_input_midi_events_before", 0),
                          ("native_input_midi_events_after", len(events))):
        need(type(setup.get(key)) is int and setup[key] == expected, "Setup completed native MIDI counter differs")
    return {"messages": events, "total_count": len(events), "overflow": False,
            "exact_declared_sequence_observed": True, "source_prediction_now_checked_against_actual_bytes": True}


def state_setup(reader, base, root, scope, phase, report, case, platform, refused=False):
    if not case.get("state_setup"):
        need("state_setup" not in report, "Stopped-save case received undeclared setup")
        return {"mode": "stopped-save", "declared_setup_callbacks": 0,
                "counter_timing": "Actual monotonic native counters are checked before primary rendering; no separately sampled pre-save counter is claimed."}
    setup = report["state_setup"]
    order = list(frozen.ORDERS[phase])
    if refused:
        need(phase == "save", "Unexpected refused setup phase")
        order = order[:-1]
    need(setup.get("mode") == case["state_setup"] and setup.get("order") == order and
         setup.get("timing") == ("before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"),
         "Declared native setup/state/render ordering differs")
    for key, wanted in (("native_process_calls_before", 0), ("native_process_calls_after", 1),
                        ("stimulus_parameter_event_count", 0)):
        need(type(setup.get(key)) is int and setup[key] == wanted, "Actual setup counter differs: " + key)
    need(finite(setup.get("input_peak")) and setup["input_peak"] == 0, "Declared setup audio input is not silent")
    parameters = frozen.parameter_observation(setup["parameters_before"], case)
    need(parameters["configured_values_match"], "Parameters differ before any native setup callback")
    midi = setup_midi(setup, case)
    measured, _ = audio(reader, base, root, scope, phase, setup["audio"], case, platform, True)
    return {"mode": setup["mode"], "order": setup["order"], "timing": setup["timing"],
            "parameters_before_any_callback": parameters, "independently_measured_audio": measured,
            "actual_native_midi": midi}


def midi_routing(report, case):
    result = previous.midi_routing(report, case)
    if case["plugin"]["type"] == "instrument":
        result["limit"] = ("Native note-cable identity and dispatch are distinct from the complete observed "
                           "primary_native_midi inventory; full semantic note ownership and physical interaction remain unqualified.")
    else:
        result["scope"] = ("Native effect audio routing has no keyboard module; complete plugin-input MIDI "
                           "observations are independently checked under primary_native_midi.")
    return result


def expected_primary_midi(case):
    # Source-bound adapter rounds nonnegative velocities using juce::roundToInt.
    # VSTPlugin::PlayNote uses channel1 noteOn/noteOff; CC is block aligned.
    events = []
    for event in case["stimuli"]:
        kind = event["type"]
        if kind == "parameter":
            continue
        need(event.get("channel") == 1, "Pinned first-slice fixture changed MIDI channel")
        if kind == "note_on":
            data = [144, event["note"], int(math.floor(127 * event["velocity"] + .5))]
        elif kind == "note_off":
            data = [128, event["note"], 0]
        elif kind == "cc":
            data = [176, event["controller"], event["value"]]
        else:
            raise frozen.EvidenceError("Unbound primary MIDI fixture event")
        events.append({"frame": event["frame"], "sample_offset": event["frame"] % case["block_size"], "bytes": data})
    if not case.get("state_setup"):
        # First callback's native pressure initialization is separate from fixture dispatch.
        # MIDI already dispatched at the same offset precedes native Process additions.
        events.extend({"frame": 0, **copy.deepcopy(event)} for event in SOURCE_SEQUENCE)
    return sorted(events, key=lambda event: event["frame"])


def primary_midi(report, case):
    value = report["audio"]
    events = input_midi(value, case, primary=True)
    prior_midi = len(SOURCE_SEQUENCE) if case.get("state_setup") == MODE else 0
    prior_calls = 1 if case.get("state_setup") else 0
    for key, wanted in (("pre_primary_native_process_calls", prior_calls),
                        ("pre_primary_native_processed_frames", prior_calls * case["block_size"]),
                        ("pre_primary_native_input_midi_events", prior_midi)):
        need(type(report.get(key)) is int and report[key] == wanted, "Actual pre-primary continuity differs: " + key)
    for key, wanted in (("native_input_midi_events_before", prior_midi),
                        ("native_input_midi_events_after", prior_midi + len(events))):
        need(type(value.get(key)) is int and value[key] == wanted, "Actual primary cumulative MIDI count differs: " + key)
    wanted = expected_primary_midi(case)
    return {"messages": events, "total_count": len(events), "overflow": False,
            "expected_source_and_fixture_sequence": wanted, "exact_fixture_bytes_and_times_match": events == wanted,
            "native_initialization_in_primary_count": 0 if case.get("state_setup") else 17,
            "native_input_before": prior_midi, "native_input_after": prior_midi + len(events),
            "scope": "Complete bounded native plugin-input inventory and exact fixture byte/time comparison; full semantic note ownership/release behavior remains outside this observation."}



def retain_partial_primary_midi(output, report, case):
    """Decode available adverse input without granting a completed host phase."""
    value = report.get("audio")
    fields = ("native_input_midi_messages", "native_input_midi_total_count",
              "native_input_midi_captured_count", "native_input_midi_overflow")
    if not isinstance(value, dict) or not any(key in value for key in fields):
        return
    decoded = primary_midi(report, case)
    output["partial_primary_native_midi"] = {
        **decoded, "qualification_credit": False,
        "scope": ("Actual input and counter continuity decoded after an adverse native phase; "
                  "neither complete input capture nor a matching sequence overrides process failure.")}
    output["additional_adverse_findings"] = ([] if decoded["exact_fixture_bytes_and_times_match"] else [
        "Actual partial primary native MIDI bytes/times differ from the declared fixture; no timing tolerance was declared."])


def phase_observed_coverage(output):
    """Derive coverage only from results stored after successful decoder calls."""
    decoded = output.get("primary_native_midi")
    if not isinstance(decoded, dict):
        decoded = output.get("partial_primary_native_midi")
    primary_checked = isinstance(decoded, dict)
    setup = output.get("state_setup", {})
    setup_checked = (isinstance(setup, dict) and isinstance(setup.get("actual_native_midi"), dict)) or (
        isinstance(output.get("original_zero_midi_refusal"), dict)) or (
        isinstance(output.get("partial_setup_native_midi"), dict))
    return {
        "primary_midi_inventory_decoded": primary_checked,
        "declared_primary_bytes_and_times_compared": primary_checked,
        "pre_primary_native_counters_checked": primary_checked,
        "exact_primary_fixture_match": decoded["exact_fixture_bytes_and_times_match"] if primary_checked else None,
        "setup_midi_inventory_decoded": setup_checked,
        "completed_host_phase": output.get("functional_observations_complete") is True,
        "qualification_credit": False,
    }


def case_observed_coverage(phases):
    observed = {name: phase_observed_coverage(phases.get(name, {})) for name in ("save", "restore")}
    checked = [name for name, value in observed.items() if value["primary_midi_inventory_decoded"]]
    both = len(checked) == 2
    return {
        "positive_phases_with_decoded_primary_midi": checked,
        "positive_phases_with_checked_pre_primary_counters": checked[:],
        "positive_phases_with_decoded_setup_midi": [name for name, value in observed.items()
                                                   if value["setup_midi_inventory_decoded"]],
        "both_positive_phases_primary_midi_checked": both,
        "both_positive_phases_match_exact_primary_fixture": (
            all(value["exact_primary_fixture_match"] is True for value in observed.values()) if both else None),
        "qualification_credit": False,
    }


def phase_observation(reader, base, phase, expected, result, host, platform, nonces, output):
    case = reader.json(base + "/" + phase + "/case.json")
    fixture(case, expected)
    root = acquisition(case, expected, result, host, platform)
    receipt = result["phases"][phase]
    output["reported_status"] = receipt.get("status")
    output["process"] = process_observation(receipt, phase, root, phase, host, platform)
    report_member = base + "/" + phase + "/adapter.json"
    if not exists(reader, report_member):
        need(result.get("status") != "PASS" and receipt.get("status") != "PASS",
             "Missing native report was promoted")
        log = reader.read(base + "/" + phase + "/process.log", 1024 * 1024)
        output.update({"native_status": "NO_REPORT", "process_log_sha256": digest(log),
                       "process_log_bytes": len(log), "adverse_native_phase_preserved": True,
                       "functional_observations_complete": False})
        return None
    report = reader.json(report_member)
    envelope(report, case, phase, nonces)
    output.update({"native_status": report.get("status"), "native_error": report.get("error"),
                   "native_checks": report.get("checks"), "actual_plugin": report.get("plugin"),
                   "invocation_id": report["invocation_id"]})
    if report.get("status") != "PASS":
        need(report.get("status") in ("FAIL", "BLOCKED") and result.get("status") != "PASS" and
             receipt.get("status") != "PASS", "Adverse native phase was promoted")
        unexpected_exit = (receipt["process"].get("timed_out") or receipt["process"].get("returncode") != 2)
        if unexpected_exit:
            need(receipt.get("status") == "FAIL" and result.get("status") == "FAIL",
                 "Native crash/timeout/unexpected exit was softened")
        else:
            need(isinstance(report.get("error"), str) and report["error"], "Structured refusal lacks diagnostic")
        if report["checks"]["identity"]["status"] == "PASS":
            output["independently_checked_partial_identity"] = plugin(report, case, platform)
            output["partial_graphics"] = graphics(report, host, platform)
        setup = report.get("state_setup")
        if isinstance(setup, dict) and isinstance(setup.get("audio"), dict):
            measured, _ = audio(reader, base, root, phase, phase, setup["audio"], case, platform, True)
            output["partial_declared_setup"] = {
                "reported": setup, "independently_measured_audio": measured,
                "qualification_credit": False,
                "scope": "Adverse setup evidence retained; observed nonzero MIDI is not accepted as the original zero-MIDI setup."}
            if "native_input_midi_messages" in setup:
                actual = input_midi(setup, case, primary=False)
                output["partial_setup_native_midi"] = {
                    "messages": actual, "total_count": len(actual), "overflow": False,
                    "matches_source_initialization": actual == SOURCE_SEQUENCE,
                    "qualification_credit": False,
                    "scope": "Bounded actual setup byte inventory only; phase/state completion remains separate."}
            if (case.get("state_setup") == "one_silent_processing_block" and
                    report.get("error") == "declared silent state setup received native MIDI input"):
                actual_midi = input_midi(setup, case, primary=False)
                need(actual_midi == SOURCE_SEQUENCE, "Original zero-MIDI refusal has different observed source bytes")
                for key, wanted in (("native_process_calls_before", 0), ("native_process_calls_after", 1),
                                    ("midi_event_count", 17), ("stimulus_parameter_event_count", 0),
                                    ("native_input_midi_events_before", 0), ("native_input_midi_events_after", 17)):
                    need(type(setup.get(key)) is int and setup[key] == wanted, "Original strict refusal counter differs")
                need(setup.get("mode") == "one_silent_processing_block" and
                     setup.get("order") == ["initial_parameters_verified", "silent_native_callback"] and
                     setup.get("timing") == "before_native_save" and setup.get("input_peak") == 0 and
                     phase == "save" and not unexpected_exit,
                     "Original strict zero-MIDI refusal timing/exit differs")
                need(frozen.parameter_observation(setup["parameters_before"], case)["configured_values_match"],
                     "Original setup refusal changed initial parameters")
                output["original_zero_midi_refusal"] = {
                    "observed_messages": actual_midi, "native_input_total": 17,
                    "required_input_total": 0, "intended_original_case_status": "FAIL",
                    "source_prediction_confirmed_by_new_observer": True, "qualification_credit": False}
        retain_partial_primary_midi(output, report, case)
        output.update({"adverse_native_phase_preserved": True,
                       "unexpected_exit_or_timeout": bool(unexpected_exit),
                       "partial_audio": partial_audio(reader, base, root, phase, phase, report, platform),
                       "functional_observations_complete": False})
        return None
    need(receipt.get("status") == "PASS", "Native PASS was rejected by common validation")
    output["process"] = process_observation(receipt, phase, root, phase, host, platform, 0)
    output["graphics"] = graphics(report, host, platform)
    observed = plugin(report, case, platform)
    need(observed["configured_values_match"], "Initial/restored actual parameters differ")
    need(report.get("parameter_observation_phase") == "before_render" and
         path(report["native_session_path"], platform) == root / "audition.bsk",
         "Native state/parameter timing differs")
    for name in case["required_checks"]:
        need(report["checks"][name]["status"] == "PASS" and receipt["checks"][name] == "PASS",
             "Required actual/common gate is not PASS: " + name)
    output["parameters_before_primary_render"] = observed
    output["topology"] = topology(reader, base, root, phase, phase, report, case, platform)
    output["state_setup"] = state_setup(reader, base, root, phase, phase, report, case, platform)
    measured, samples = audio(reader, base, root, phase, phase, report["audio"], case, platform)
    need(measured["peak"] <= case["expected"]["peak_max"] and
         measured["rms"] >= case["expected"].get("rms_min", 0), "Actual primary specimen violates case-specific bounds")
    if "rms_max" in case["expected"]:
        need(measured["rms"] <= case["expected"]["rms_max"], "Primary specimen exceeds case-specific RMS maximum")
    for key in ("frames", "channels", "sample_rate", "finite", "sha256"):
        need(receipt["measured_audio"].get(key) == measured[key], "Common audio receipt differs: " + key)
    output["independently_measured_primary_audio"] = measured
    output["midi_routing"] = midi_routing(report, case)
    output["primary_native_midi"] = primary_midi(report, case)
    final = frozen.parameter_observation(report["post_render_plugin"]["parameters"], case)
    wanted = {parameter["id"]: parameter["value"] for parameter in case["parameters"]}
    expected_automation = []
    for event in case["stimuli"]:
        if event["type"] == "parameter":
            wanted[event["id"]] = event["value"]
            expected_automation.append(event)
    need(all(abs(parameter["value"] - wanted[parameter["id"]]) <= case["expected"]["parameter_tolerance"]
             for parameter in final["observed"]), "Post-render actual parameter values differ")
    automation = report.get("automation")
    need(isinstance(automation, list) and len(automation) == len(expected_automation), "Parameter automation witness count differs")
    for actual, expected_event in zip(automation, expected_automation):
        need(type(actual.get("frame")) is int and actual["frame"] == expected_event["frame"] and
             actual.get("id") == expected_event["id"] and finite(actual.get("value")) and
             abs(actual["value"] - expected_event["value"]) <= case["expected"]["parameter_tolerance"],
             "Actual native parameter automation differs")
    output["post_render_parameters"] = final["observed"]
    output["automation"] = automation
    output["editor"] = editor(report, case)
    need(receipt["checks"]["editor"] == report["checks"]["editor"]["status"],
         "Common receipt hid optional editor outcome")
    output["contract_violations"] = ([] if output["primary_native_midi"]["exact_fixture_bytes_and_times_match"] else
                                     ["Actual primary native MIDI bytes/times differ from the declared fixture; no timing tolerance was declared."])
    output["functional_observations_complete"] = not output["contract_violations"]
    return samples

def negative_observation(reader, base, kind, positive, result, host, platform, nonces, output):
    scope = "negative/" + kind
    case = reader.json(base + "/" + scope + "/case.json")
    receipt = result["negative_controls"][kind]
    stage, diagnostic, phase, prior = REFUSALS[kind]
    root = case_root(positive, platform)
    directory = root.joinpath(*scope.split("/"))
    changed = copy.deepcopy(positive)
    changed["invocation_id"] = case.get("invocation_id")
    changed["native_session_path"] = str(directory / "negative.bsk")
    if kind == "missing-module":
        changed["module_path"] = str(directory / "does-not-exist.vst3")
    elif kind == "wrong-class":
        changed["plugin"]["class_id"] = "0" * 32
    elif kind == "no-signal":
        changed["stimuli"] = []
        changed["input_signal"] = {"type": "silence", "amplitude": 0}
    need(case == changed, "Negative case changed unrelated fields")
    output.update({"reported_status": receipt.get("status"), "reported_reason": receipt.get("reason"),
                   "process": process_observation(receipt, phase, root, scope, host, platform),
                   "intended_refusal_observed": False})
    report_member = base + "/" + scope + "/adapter.json"
    if not exists(reader, report_member):
        need(receipt.get("status") == "FAIL" and result.get("status") == "FAIL",
             "Missing negative report was credited")
        output["native_status"] = "NO_REPORT"
        return
    report = reader.json(report_member)
    envelope(report, case, phase, nonces)
    output.update({"native_status": report.get("status"), "native_error": report.get("error"),
                   "native_checks": report.get("checks"), "invocation_id": report["invocation_id"]})
    intended = (
        report.get("status") == "FAIL" and report.get("error") == diagnostic and
        report["checks"][stage]["status"] in ("FAIL", "BLOCKED") and
        all(report["checks"][name]["status"] == "PASS" for name in prior) and
        report["checks"]["processing"]["status"] != "PASS" and
        receipt["process"].get("timed_out") is False and
        type(receipt["process"].get("returncode")) is int and receipt["process"]["returncode"] == 2)
    if not intended:
        need(receipt.get("status") == "FAIL" and result.get("status") == "FAIL",
             "Unrelated negative failure received refusal credit")
        output["unrelated_failure_preserved"] = True
        return
    output["graphics"] = graphics(report, host, platform)
    need(receipt.get("status") == "PASS" and receipt.get("actual_refusal_status") == "FAIL" and
         receipt.get("expected_rejection_check") == stage and receipt.get("reason") == diagnostic,
         "Common negative-control receipt differs")
    log = reader.read(base + "/" + scope + "/process.log", 1024 * 1024)
    # Bespoke Finish persists the structured diagnostic; Release logs do not echo it.
    output["process_log_sha256"] = digest(log)
    output["diagnostic_also_in_process_log"] = diagnostic.encode("utf-8") in log
    if kind == "malformed-state":
        malformed = reader.read(base + "/" + scope + "/negative.bsk", 1024)
        bad_json = b"{ deliberately invalid JSON"
        expected = struct.pack("<Q", 7) + b"bskfile" + struct.pack("<iiQ", 427, 0, len(bad_json)) + bad_json
        need(malformed == expected, "Bounded malformed native-state fixture differs")
        output["malformed_state_sha256"] = digest(malformed)
    elif kind == "wrong-class":
        actual = plugin(report, positive, platform)
        output["actual_original_plugin_parameters"] = actual
    elif kind == "no-signal":
        actual = plugin(report, case, platform)
        need(actual["configured_values_match"], "No-signal control changed initial parameters")
        output["state_setup"] = state_setup(reader, base, root, scope, phase, report, case, platform, True)
        measured, _ = audio(reader, base, root, scope, phase, report["audio"], case, platform)
        # The supplied instrument case is silent. Effects may legitimately emit
        # a finite baseline below their declared floor; evaluate their actual floor.
        need(measured["rms"] < case["expected"]["rms_min"], "No-signal did not violate its declared RMS floor")
        output["independently_measured_refused_audio"] = measured
        output["midi_routing"] = midi_routing(report, case)
        output["primary_native_midi"] = primary_midi(report, case)
        need(output["primary_native_midi"]["exact_fixture_bytes_and_times_match"],
             "No-signal control received different native MIDI from its declared/source sequence")
    output["intended_refusal_observed"] = True

def host_receipt(host, platform):
    need(platform in HOST_BY_PLATFORM, "Unbound host platform")
    expected = HOST_BY_PLATFORM[platform]
    need(host.get("status") == "PASS" and host.get("host") == "bespoke" and
         host.get("platform") == platform and host.get("qualification_kind") == "instrumented-application" and
         host.get("host_binary_delivery_artifact_published") is False and
         host.get("actions_cache_publication_allowed") is False, "Host build/delivery scope differs")
    for key in ("source_sha", "source_tree", "dependencies", "adapter_files", "adapter_source_sha256"):
        need(host.get(key) == expected[key], "Pinned host/dependencies/adapter bytes differ: " + key)
    need(re.fullmatch("[0-9a-f]{64}", host.get("executable_sha256", "")), "Missing actual executable hash receipt")
    checked = host["source_checkout_verification"]
    copies = {"Source/" + name: expected["adapter_files"][name] for name in ("MHACQualification.h", "MHACQualification.cpp")}
    actual = checked["host"]
    need(actual.get("sha") == expected["source_sha"] and actual.get("tree") == expected["source_tree"] and
         actual.get("tracked_diff_sha256") == expected["normalized_patch_sha256"] and
         actual.get("untracked_payload") == copies, "Host checkout differs from isolated exact extension")
    need(set(checked["dependencies"]) == set(expected["dependencies"]), "Missing recursive checkout observations")
    for name, pin in expected["dependencies"].items():
        actual = checked["dependencies"][name]
        need(actual.get("sha") == pin["sha"] and actual.get("tree") == pin["tree"] and
             actual.get("tracked_diff_sha256") == expected["empty_diff_sha256"] and
             actual.get("untracked_payload") == {}, "Recursive source checkout differs: " + name)
    need(isinstance(host.get("runtime_resources"), list) and len(host["runtime_resources"]) == 1 and
         isinstance(host["runtime_resources"][0].get("payload"), dict) and host["runtime_resources"][0]["payload"],
         "Bespoke resource provenance absent")
    return {key: host.get(key) for key in ("source_sha", "source_tree", "adapter_files", "adapter_source_sha256",
                                         "executable_sha256", "cache_key", "cache_reused", "qualification_kind")}

def audit_case(reader, expected, row, host, platform, nonces, export_native):
    case_id, errors = expected["case_id"], []
    base = "campaign/" + case_id
    out = {"case_id": case_id, "reported_status": row.get("status"), "phases": {}, "negative_controls": {},
           "functional_observations_complete": False, "failures": errors, "declared_scope": dict(DECLARED_SCOPE)}
    result = {}
    try:
        result = reader.json(base + "/result.json")
        need(result.get("status") == row.get("status") and result.get("status") in ("PASS", "FAIL", "BLOCKED"),
             "Case status differs from campaign row")
        out["reported_reason"] = result.get("reason")
        out["reported_state_mode"] = result.get("state_qualification_mode")
        phases = result.get("phases", {})
        need(isinstance(phases, dict) and set(phases) in ({"save"}, {"save", "restore"}),
             "Missing/unexpected positive phase inventory")
    except Exception as error:
        errors.append("case receipt: " + type(error).__name__ + ": " + str(error)[:1200])
    samples = {}
    for phase in ("save", "restore"):
        observed = {"functional_observations_complete": False}
        out["phases"][phase] = observed
        if phase not in result.get("phases", {}):
            observed.update({"native_status": "NOT_RUN", "audit_consistency_status": "BLOCKED"})
            if result.get("status") == "PASS":
                errors.append(phase + ": missing positive phase was promoted")
            continue
        try:
            value = phase_observation(reader, base, phase, expected, result, host, platform, nonces, observed)
            if value is not None:
                samples[phase] = value
            violations = observed.get("contract_violations", [])
            errors.extend(phase + ": " + message for message in violations)
            observed["audit_consistency_status"] = "FAIL" if violations else "PASS"
        except Exception as error:
            observed["functional_observations_complete"] = False
            observed["audit_consistency_status"] = "FAIL"
            observed["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
            errors.append(phase + ": " + observed["audit_error"])
    try:
        if "save" in samples:
            native = reader.read(base + "/audition.bsk", 4 * 1024 * 1024)
            decoded = decode_bsk(native, expected)
            save_case = reader.json(base + "/save/case.json")
            need(result["phases"]["save"].get("native_session_sha256") == digest(native),
                 "Archived native project differs from save-time receipt")
            need(layout_projection(decoded["layout"], expected) ==
                 out["phases"]["save"]["topology"]["projection"], "Native project layout differs from live saved graph")
            saved_id = next(item["pluginId"] for item in decoded["layout"]["modules"] if item["name"] == "mhac_plugin")
            need(saved_id == out["phases"]["save"]["topology"]["plugin_identifier"],
                 "Serialized plugin identifier differs from actual saved layout")
            out["native_saved_state"] = decoded
            out["native_saved_state"]["member"] = base + "/audition.bsk"
            out["native_saved_state"]["immutability_limit"] = "Final archive bytes independently hashed; earlier on-disk bytes are attested by the separate phase receipts."
        if set(samples) == {"save", "restore"}:
            save_receipt, restore_receipt = (result["phases"][phase] for phase in ("save", "restore"))
            restore_case = reader.json(base + "/restore/case.json")
            need(case_root(save_case, platform) == case_root(restore_case, platform) and
                 save_receipt["process"]["pid"] != restore_receipt["process"]["pid"] and
                 restore_receipt.get("native_session_sha256") == digest(native),
                 "Fresh-process identity/project immutability differs")
            a, b = (out["phases"][phase] for phase in ("save", "restore"))
            need(a["topology"]["reported"] == b["topology"]["reported"] and
                 a["topology"]["plugin_identifier"] == b["topology"]["plugin_identifier"],
                 "Native routing/application inventory changed on restoration")
            before, after = samples["save"], samples["restore"]
            maximum = max((abs(x - y) for x, y in zip(before, after)), default=0.0)
            same_count = len(before) == len(after)
            good = same_count and maximum <= expected["expected"]["audio_abs_tolerance"]
            out["independent_fresh_process_audio"] = {
                "same_sample_count": same_count, "maximum_sample_delta": maximum,
                "exact_float_samples_equal": same_count and before == after,
                "within_fixture_tolerance": good, "cross_platform_bit_identity_required": False}
            if good:
                need(result["fresh_process_state"].get("status") == "PASS" and
                     result["fresh_process_state"].get("maximum_sample_delta") == maximum and
                     set(result.get("negative_controls", {})) == set(REFUSALS),
                     "Complete positive comparison lacks correct common state/control receipts")
                for kind in REFUSALS:
                    control = {}
                    out["negative_controls"][kind] = control
                    try:
                        negative_observation(reader, base, kind, save_case, result, host, platform, nonces, control)
                        control["audit_consistency_status"] = "PASS"
                    except Exception as error:
                        control.update({"audit_consistency_status": "FAIL", "intended_refusal_observed": False,
                                        "audit_error": type(error).__name__ + ": " + str(error)[:1200]})
                        errors.append(kind + ": " + control["audit_error"])
                all_controls = all(value.get("intended_refusal_observed") for value in out["negative_controls"].values())
                out["functional_observations_complete"] = not errors and all_controls and all(
                    item.get("functional_observations_complete") for item in out["phases"].values())
                need(result.get("status") == ("PASS" if out["functional_observations_complete"] else "FAIL"),
                     "Actual functional/control observations conflict with common outcome")
            else:
                need(result.get("status") == "FAIL" and not result.get("negative_controls"),
                     "Failed fresh-process audio comparison was promoted")
                out["adverse_fresh_state_comparison_preserved"] = True
        else:
            need(result.get("status") != "PASS" and not result.get("negative_controls"),
                 "Incomplete positive baseline received qualification/control credit")
        if export_native and "native_saved_state" in out:
            if len(native) <= 256 * 1024:
                encoded = base64.b64encode(native).decode("ascii")
                out["native_project_export"] = {
                    "member": base + "/audition.bsk", "byte_size": len(native), "sha256": digest(native),
                    "git_blob": git_blob(native), "encoding": "base64",
                    "chunks": [encoded[index:index + 32768] for index in range(0, len(encoded), 32768)],
                    "intended_use": "reviewable native audition project" if out["functional_observations_complete"] else "adverse native state evidence; no owner-readiness claim"}
            else:
                out["native_project_export"] = {"status": "BLOCKED", "reason": "Native project exceeds 256KiB text-export bound",
                                                "member": base + "/audition.bsk", "byte_size": len(native), "sha256": digest(native)}
    except Exception as error:
        errors.append("native state/comparison: " + type(error).__name__ + ": " + str(error)[:1200])
    out["functional_observations_complete"] = out["functional_observations_complete"] and not errors
    for phase_output in out["phases"].values():
        phase_output["observed_coverage"] = phase_observed_coverage(phase_output)
    for control_output in out["negative_controls"].values():
        control_output["observed_coverage"] = phase_observed_coverage(control_output)
    out["observed_coverage"] = case_observed_coverage(out["phases"])
    out["audit_consistency_status"] = "FAIL" if errors else "PASS"
    return out

def audit_bespoke_campaign10(archive, *, platform, infrastructure_sha, campaign_sequence=10,
                            prefix="", export_native_projects=False):
    reader = frozen.Members(archive, prefix)
    out = {"schema_version": 1, "audit_kind": "independent authenticated-artifact inspection",
           "scope": "Bespoke campaign010 only; module outcomes remain separate from evidence consistency",
           "target_infrastructure_sha": infrastructure_sha, "target_campaign_sequence": campaign_sequence,
           "platform": platform, "qualification_credit": False, "promotion_authorized": False,
           "cases": {}, "failures": [], "functional_observations_complete": False}
    failures, nonces = out["failures"], set()
    try:
        need(infrastructure_sha == TARGET and type(campaign_sequence) is int and campaign_sequence == 10 and
             platform in ("linux-x86_64", "windows-x64") and type(export_native_projects) is bool,
             "Unbound campaign/platform/export request")
        out["source_bound_helpers"] = helper_sources()
        infrastructure = reader.json("infrastructure.json")
        need(infrastructure.get("status") == "PASS" and infrastructure.get("infrastructure_sha") == TARGET and
             infrastructure.get("infrastructure_tree") == TARGET_TREE,
             "Different actual implementation")
        host = reader.json("host-build.json")
        out["host"] = host_receipt(host, platform)
        campaign = reader.json("campaign/campaign.json")
        need(campaign.get("sequence") == 10 and campaign.get("host") == "bespoke" and
             campaign.get("platform") == platform and campaign.get("promotion_authorized") is False,
             "Actual campaign scope differs")
        out["reported_module_campaign_status"] = campaign.get("status")
        expected = dict(frozen.EXPECTED_CASES) if platform == "windows-x64" else {}
        extra = poly.EXPECTED_POLY[platform]
        expected[extra["case_id"]] = extra
        addition = NEW_CASES[platform]
        expected[addition["case_id"]] = addition
        rows = campaign.get("cases")
        need(isinstance(rows, list) and len(rows) == len(expected) and
             all(isinstance(row, dict) and row.get("status") in ("PASS", "FAIL", "BLOCKED") for row in rows) and
             {row.get("case_id") for row in rows} == set(expected), "Missing/substituted campaign case")
        statuses = [row["status"] for row in rows]
        aggregate = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "PASS"
        need(campaign.get("status") == aggregate, "Campaign aggregate hides an individual outcome")
        for row in rows:
            case_id = row["case_id"]
            before = len(nonces)
            item = audit_case(reader, expected[case_id], row, host, platform, nonces, export_native_projects)
            item["distinct_invocation_count"] = len(nonces) - before
            if item["functional_observations_complete"]:
                need(item["distinct_invocation_count"] == 6, "Complete case lacks six independent native invocations")
            else:
                need(0 <= item["distinct_invocation_count"] <= 6, "Unexpected invocation inventory")
            out["cases"][case_id] = item
            failures.extend(case_id + ": " + message for message in item["failures"])
        out["distinct_native_invocation_count"] = len(nonces)
        out["functional_observations_complete"] = not failures and all(
            item["functional_observations_complete"] for item in out["cases"].values())
    except Exception as error:
        failures.append("global: " + type(error).__name__ + ": " + str(error)[:2000])
    out["inputs"] = reader.inputs
    out["audit_consistency_status"] = "FAIL" if failures else "PASS"
    return out

