#!/usr/bin/env python3
"""Independent read-only audit of four Element Windows cases against campaign 006.

The caller must authenticate the exact GitHub run/head, ZIP size/digest and all
member safety/CRC/expansion limits before calling audit_element. This module
performs additional bounded reads and independently parses the saved WAV bytes.
It imports no qualification validators and never launches a host or plugin.

An audit-consistency PASS means these archived observations are internally
consistent and reproduce the specified campaign-006 evidence. It is not a
hosting, stock-application, promotion or human-listening PASS. Original stopped
cases must retain their actual FAIL. Native-session immutability is corroborated
by the final saved bytes and both phase-time receipts; an archive inspector
cannot independently observe the earlier filesystem or rerun the serializer.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import struct
import uuid
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any
import zipfile

INFRASTRUCTURE_SHA = "1f8418b074e70e0f26278789d109d5e9aa6272e6"
BASELINE_IMPLEMENTATION_SHA = "5e8e907fdb40d266d6aa8dcb35472b42a50b8aad"
BASELINE_ARTIFACT_ID = 15320312128
BASELINE_ARTIFACT_SHA256 = "c71712b8fdc13ef8c6be5eec8ca94f93285a0c8bf24af85407dcb7cd6494c722"
PRIMARY_HASHES = {
    "golden-receipt-windows-48k-256": "910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024",
    "golden-receipt-windows-48k-256-active-state": "910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024",
    "freeze-socket-windows-48k-256": "a8fa096579219e1afd5cc88bb8ced2fc554346b77c2cae91bbd49da8f1f3e57a",
    "freeze-socket-windows-48k-256-active-state": "421795875afbb0bae9a0020e02cf5190d31e038cb5f3cadc64e755b8bc81c276",
}
STOPPED_VALUES = {
    "golden": [0, 0, 0.399999976158142, 0.5, 0.699999988079071],
    "freeze": [0.5, 0.800000011920929, 1, 0, 0, 1, 0.25, 0.75, 0.100000001490116, 0],
}
ORDERS = {
    "save": ["initial_parameters_verified", "silent_native_callback", "native_session_saved", "primary_render"],
    "restore": ["native_session_loaded", "restored_parameters_verified", "silent_native_callback", "primary_render"],
}
REFUSALS = {
    "missing-module": ("discovery", "Exact extracted module path does not exist", "save"),
    "wrong-class": ("identity", "Actual instantiated VST3 processor CID mismatch", "save"),
    "malformed-state": ("state", "Malformed or incompatible native Element session", "restore"),
    "no-signal": ("processing", "Output RMS below case-specific lower bound", "save"),
}

EXPECTED_CASES = json.loads(r'''{
  "golden-receipt-windows-48k-256": {
    "artifact": {
      "id": 15268920483,
      "inner_archive": {
        "path": "MHAC-VST3-Windows-x64.zip",
        "sha256": "d7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5"
      },
      "name": "MHAC-VST3-Windows-x64",
      "run_id": 46157580690,
      "sha256": "8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad"
    },
    "block_size": 256,
    "bundle_path": "MHAC-VST3/VST3/Instruments/MHACGoldenReceipt.vst3",
    "case_id": "golden-receipt-windows-48k-256",
    "channels": {
      "input": 0,
      "output": 2
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Exercise the real host editor and its parameter control when available. These frozen plugins expose no custom createView, so generic host inspection and custom-plugin-editor SKIP must remain distinct.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.000001
    },
    "frame_count": 96000,
    "hold_reason": "Frozen #819 collection remains HOLD for programme promotion. This case consumes its successful exact-source Windows distribution solely to qualify the independent-host infrastructure.",
    "identity_basis": {
      "catalogue": "frozen #819 exact collection catalogue.json",
      "parameter_source_sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "parameters_source": "tools/experimental/instrument-foundry/golden-receipt/plugin.cpp"
    },
    "input_signal": {
      "amplitude": 0,
      "frequency": 220,
      "seed": 831,
      "type": "silence"
    },
    "module_binary": "Contents/x86_64-win/MHACGoldenReceipt.vst3",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal extracted bundle must exist; another installed plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated component CID must match the reviewed processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Invalid native host state must be refused; a default graph must not substitute."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This explicit tone/MIDI case requires nonzero audio; suppressing its driving stimulus must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "200",
        "value": 0
      },
      {
        "id": "201",
        "value": 0
      },
      {
        "id": "202",
        "value": 0.5
      },
      {
        "id": "203",
        "value": 0.5
      },
      {
        "id": "204",
        "value": 0.5
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/moduleinfo.json": "70176dee3e8d9d0cc7d98e0f385bdccc9f7a7d5067508cdbdffb41771b1989d4",
      "Contents/x86_64-win/MHACGoldenReceipt.vst3": "95f3026379f6f4b0ce1e3b92a64dea7dc9613556d80ed6659e581fe8495f723b",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "platform": "windows-x64",
    "plugin": {
      "class_id": "AF04645CE81D4ABEAB751C90FFAD9163",
      "controller_id": "5EB67EEA974E44209D678B3003E153F2",
      "name": "MHAC Golden Receipt",
      "parameters": [
        {
          "id": "200",
          "name": "Motif shape"
        },
        {
          "id": "201",
          "name": "Missing onset"
        },
        {
          "id": "202",
          "name": "Span (0.2-1.5 s)"
        },
        {
          "id": "203",
          "name": "Pulse width (15-80 ms)"
        },
        {
          "id": "204",
          "name": "Gain"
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
      "sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "tree": "0bcde274891e2f7c4b2e28ee795376e418866d96"
    },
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
      },
      {
        "frame": 48128,
        "id": "204",
        "type": "parameter",
        "value": 0.6
      }
    ]
  },
  "golden-receipt-windows-48k-256-active-state": {
    "artifact": {
      "id": 15268920483,
      "inner_archive": {
        "path": "MHAC-VST3-Windows-x64.zip",
        "sha256": "d7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5"
      },
      "name": "MHAC-VST3-Windows-x64",
      "run_id": 46157580690,
      "sha256": "8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad"
    },
    "block_size": 256,
    "bundle_path": "MHAC-VST3/VST3/Instruments/MHACGoldenReceipt.vst3",
    "case_id": "golden-receipt-windows-48k-256-active-state",
    "channels": {
      "input": 0,
      "output": 2
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Exercise the real host editor and its parameter control when available. These frozen plugins expose no custom createView, so generic host inspection and custom-plugin-editor SKIP must remain distinct.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.000001
    },
    "frame_count": 96000,
    "hold_reason": "Frozen #819 collection remains HOLD for programme promotion. This case consumes its successful exact-source Windows distribution solely to qualify the independent-host infrastructure.",
    "identity_basis": {
      "catalogue": "frozen #819 exact collection catalogue.json",
      "parameter_source_sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "parameters_source": "tools/experimental/instrument-foundry/golden-receipt/plugin.cpp"
    },
    "input_signal": {
      "amplitude": 0,
      "frequency": 220,
      "seed": 831,
      "type": "silence"
    },
    "module_binary": "Contents/x86_64-win/MHACGoldenReceipt.vst3",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal extracted bundle must exist; another installed plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated component CID must match the reviewed processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Invalid native host state must be refused; a default graph must not substitute."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This explicit tone/MIDI case requires nonzero audio; suppressing its driving stimulus must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "200",
        "value": 0
      },
      {
        "id": "201",
        "value": 0
      },
      {
        "id": "202",
        "value": 0.5
      },
      {
        "id": "203",
        "value": 0.5
      },
      {
        "id": "204",
        "value": 0.5
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/moduleinfo.json": "70176dee3e8d9d0cc7d98e0f385bdccc9f7a7d5067508cdbdffb41771b1989d4",
      "Contents/x86_64-win/MHACGoldenReceipt.vst3": "95f3026379f6f4b0ce1e3b92a64dea7dc9613556d80ed6659e581fe8495f723b",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "platform": "windows-x64",
    "plugin": {
      "class_id": "AF04645CE81D4ABEAB751C90FFAD9163",
      "controller_id": "5EB67EEA974E44209D678B3003E153F2",
      "name": "MHAC Golden Receipt",
      "parameters": [
        {
          "id": "200",
          "name": "Motif shape"
        },
        {
          "id": "201",
          "name": "Missing onset"
        },
        {
          "id": "202",
          "name": "Span (0.2-1.5 s)"
        },
        {
          "id": "203",
          "name": "Pulse width (15-80 ms)"
        },
        {
          "id": "204",
          "name": "Gain"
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
      "sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "tree": "0bcde274891e2f7c4b2e28ee795376e418866d96"
    },
    "state_setup": "one_silent_processing_block",
    "state_setup_rationale": "For this exact frozen source and 48 kHz / 256-frame layout, one declared silent native graph block publishes queued initial parameter changes before native save and allows the gain transition to settle. Fresh restoration must recover parameters before any processing, then execute the identical setup block. This case qualifies an active-save state path only; the original stopped-save fixture remains separate and unchanged.",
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
      },
      {
        "frame": 48128,
        "id": "204",
        "type": "parameter",
        "value": 0.6
      }
    ]
  },
  "freeze-socket-windows-48k-256": {
    "artifact": {
      "id": 15268920483,
      "inner_archive": {
        "path": "MHAC-VST3-Windows-x64.zip",
        "sha256": "d7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5"
      },
      "name": "MHAC-VST3-Windows-x64",
      "run_id": 46157580690,
      "sha256": "8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad"
    },
    "block_size": 256,
    "bundle_path": "MHAC-VST3/VST3/Effects/MHACFreezeSocket.vst3",
    "case_id": "freeze-socket-windows-48k-256",
    "channels": {
      "input": 2,
      "output": 2
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Exercise the real host editor and its parameter control when available. These frozen plugins expose no custom createView, so generic host inspection and custom-plugin-editor SKIP must remain distinct.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.0001
    },
    "frame_count": 96000,
    "hold_reason": "Frozen #819 collection remains HOLD for programme promotion. This case consumes its successful exact-source Windows distribution solely to qualify the independent-host infrastructure.",
    "identity_basis": {
      "catalogue": "frozen #819 exact collection catalogue.json",
      "parameter_source_sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "parameters_source": "tools/experimental/signal-foundry/freeze-socket/plugin.cpp"
    },
    "input_signal": {
      "amplitude": 0.1,
      "frequency": 220,
      "seed": 831,
      "type": "sine"
    },
    "module_binary": "Contents/x86_64-win/MHACFreezeSocket.vst3",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal extracted bundle must exist; another installed plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated component CID must match the reviewed processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Invalid native host state must be refused; a default graph must not substitute."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This explicit tone/MIDI case requires nonzero audio; suppressing its driving stimulus must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "100",
        "value": 0.5
      },
      {
        "id": "101",
        "value": 0.5
      },
      {
        "id": "102",
        "value": 0.5
      },
      {
        "id": "103",
        "value": 0
      },
      {
        "id": "104",
        "value": 0
      },
      {
        "id": "105",
        "value": 0.25
      },
      {
        "id": "106",
        "value": 0.5
      },
      {
        "id": "107",
        "value": 0.75
      },
      {
        "id": "108",
        "value": 1
      },
      {
        "id": "109",
        "value": 0
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/moduleinfo.json": "e9879066711bccddfe7493ddfb217052fb738dc394341a42dffe7b05075dca24",
      "Contents/x86_64-win/MHACFreezeSocket.vst3": "b6b5614ba33e47888f8aa2a8195c99e9e63ab8b41ae288e1682377fbcd9e005c",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "platform": "windows-x64",
    "plugin": {
      "class_id": "3F74DE8192E743E6A36CB226C39DD8CE",
      "controller_id": "9B44DD9C197C4F578D2E177AF418C90B",
      "name": "MHAC Freeze Socket",
      "parameters": [
        {
          "id": "100",
          "name": "Rate (log)"
        },
        {
          "id": "101",
          "name": "Depth"
        },
        {
          "id": "102",
          "name": "Mix"
        },
        {
          "id": "103",
          "name": "Freeze contract"
        },
        {
          "id": "104",
          "name": "Hold"
        },
        {
          "id": "105",
          "name": "Step A"
        },
        {
          "id": "106",
          "name": "Step B"
        },
        {
          "id": "107",
          "name": "Step C"
        },
        {
          "id": "108",
          "name": "Step D"
        },
        {
          "id": "109",
          "name": "Bypass"
        }
      ],
      "type": "effect"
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
      "sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "tree": "0bcde274891e2f7c4b2e28ee795376e418866d96"
    },
    "stimuli": [
      {
        "frame": 48128,
        "id": "100",
        "type": "parameter",
        "value": 0.7
      }
    ]
  },
  "freeze-socket-windows-48k-256-active-state": {
    "artifact": {
      "id": 15268920483,
      "inner_archive": {
        "path": "MHAC-VST3-Windows-x64.zip",
        "sha256": "d7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5"
      },
      "name": "MHAC-VST3-Windows-x64",
      "run_id": 46157580690,
      "sha256": "8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad"
    },
    "block_size": 256,
    "bundle_path": "MHAC-VST3/VST3/Effects/MHACFreezeSocket.vst3",
    "case_id": "freeze-socket-windows-48k-256-active-state",
    "channels": {
      "input": 2,
      "output": 2
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "physical_owner_audition": false,
      "stock_application": false
    },
    "disposition": "infrastructure-witness-only",
    "editor_expectation": "Exercise the real host editor and its parameter control when available. These frozen plugins expose no custom createView, so generic host inspection and custom-plugin-editor SKIP must remain distinct.",
    "exercise_editor": true,
    "expected": {
      "audio_abs_tolerance": 0.00001,
      "parameter_tolerance": 0.000001,
      "peak_max": 1,
      "rms_min": 0.0001
    },
    "frame_count": 96000,
    "hold_reason": "Frozen #819 collection remains HOLD for programme promotion. This case consumes its successful exact-source Windows distribution solely to qualify the independent-host infrastructure.",
    "identity_basis": {
      "catalogue": "frozen #819 exact collection catalogue.json",
      "parameter_source_sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "parameters_source": "tools/experimental/signal-foundry/freeze-socket/plugin.cpp"
    },
    "input_signal": {
      "amplitude": 0.1,
      "frequency": 220,
      "seed": 831,
      "type": "sine"
    },
    "module_binary": "Contents/x86_64-win/MHACFreezeSocket.vst3",
    "negative_controls": [
      {
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "kind": "missing-module",
        "rationale": "The literal extracted bundle must exist; another installed plugin cannot substitute."
      },
      {
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "kind": "wrong-class",
        "rationale": "The actual instantiated component CID must match the reviewed processor CID."
      },
      {
        "expected_stage": "state",
        "expected_status": "FAIL",
        "kind": "malformed-state",
        "rationale": "Invalid native host state must be refused; a default graph must not substitute."
      },
      {
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "kind": "no-signal",
        "rationale": "This explicit tone/MIDI case requires nonzero audio; suppressing its driving stimulus must fail its positive RMS requirement."
      }
    ],
    "optional_checks": [
      "editor"
    ],
    "parameters": [
      {
        "id": "100",
        "value": 0.5
      },
      {
        "id": "101",
        "value": 0.5
      },
      {
        "id": "102",
        "value": 0.5
      },
      {
        "id": "103",
        "value": 0
      },
      {
        "id": "104",
        "value": 0
      },
      {
        "id": "105",
        "value": 0.25
      },
      {
        "id": "106",
        "value": 0.5
      },
      {
        "id": "107",
        "value": 0.75
      },
      {
        "id": "108",
        "value": 1
      },
      {
        "id": "109",
        "value": 0
      }
    ],
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/moduleinfo.json": "e9879066711bccddfe7493ddfb217052fb738dc394341a42dffe7b05075dca24",
      "Contents/x86_64-win/MHACFreezeSocket.vst3": "b6b5614ba33e47888f8aa2a8195c99e9e63ab8b41ae288e1682377fbcd9e005c",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "platform": "windows-x64",
    "plugin": {
      "class_id": "3F74DE8192E743E6A36CB226C39DD8CE",
      "controller_id": "9B44DD9C197C4F578D2E177AF418C90B",
      "name": "MHAC Freeze Socket",
      "parameters": [
        {
          "id": "100",
          "name": "Rate (log)"
        },
        {
          "id": "101",
          "name": "Depth"
        },
        {
          "id": "102",
          "name": "Mix"
        },
        {
          "id": "103",
          "name": "Freeze contract"
        },
        {
          "id": "104",
          "name": "Hold"
        },
        {
          "id": "105",
          "name": "Step A"
        },
        {
          "id": "106",
          "name": "Step B"
        },
        {
          "id": "107",
          "name": "Step C"
        },
        {
          "id": "108",
          "name": "Step D"
        },
        {
          "id": "109",
          "name": "Bypass"
        }
      ],
      "type": "effect"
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
      "sha": "df0175aa80487423d3dc9048e98b5de3c2bb1ad5",
      "tree": "0bcde274891e2f7c4b2e28ee795376e418866d96"
    },
    "state_setup": "one_silent_processing_block",
    "state_setup_rationale": "For this exact frozen source and 48 kHz / 256-frame layout, one declared silent native graph block publishes queued initial parameter changes before native save and allows the gain transition to settle. Fresh restoration must recover parameters before any processing, then execute the identical setup block. This case qualifies an active-save state path only; the original stopped-save fixture remains separate and unchanged.",
    "stimuli": [
      {
        "frame": 48128,
        "id": "100",
        "type": "parameter",
        "value": 0.7
      }
    ]
  }
}''')

HOST_PINS = json.loads(r'''{
  "source_sha": "b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac",
  "source_tree": "43549483a09e5cd925e7aeeaeb6d2ad134c92164",
  "dependencies": {
    "deps/clap-juce-extensions": {
      "sha": "645ed2fd0949d36639e3d63333f26136df6df769",
      "tree": "b6806d8524179195772e9b50f9c4818fd1991c2e",
      "url": "https://github.com/free-audio/clap-juce-extensions"
    },
    "deps/clap-juce-extensions/clap-libs/clap": {
      "sha": "df8f16c69ba1c1a15fb105f0c5a2e5b9ac6be742",
      "tree": "28a5b3866a672b1d8fbe5ea5ef028d0a57e21714",
      "url": "https://github.com/free-audio/clap.git"
    },
    "deps/clap-juce-extensions/clap-libs/clap-helpers": {
      "sha": "7b53a685e11465154b4ccba3065224dbcbf8a893",
      "tree": "7ac36fb7fadcb406f447809e852b8cb1ffe20f96",
      "url": "https://github.com/free-audio/clap-helpers.git"
    },
    "juce": {
      "sha": "7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2",
      "tree": "6d56aa6aa551eaa574cb40bc15dc8c820dd6bfeb",
      "url": "https://github.com/juce-framework/JUCE.git"
    },
    "sol2": {
      "sha": "c1f95a773c6f8f4fde8ca3efe872e7286afe4444",
      "tree": "34a10d6b127f4afc914c1049e6250718fdf1d6bb",
      "url": "https://github.com/ThePhD/sol2.git"
    }
  },
  "adapter_files": {
    "README.md": "4c0140b617d2de786e42b3861792066fb30b024f00e7b378f3a56c46924ecb8a",
    "build.py": "fd4d67cf99980a58f9f5b5c4e13f4591a1184cc2b35fc34221e0dc643b7ac74e",
    "inject.cmake": "f7cb270bce79a6710a4a4cbdd4f3e1d240f13fceea18849cdc737178a4b6b841",
    "main.cpp": "aeabc01331d5a5faf25a9a0129998f5c0826122539209c4ef30232eb470004df",
    "target.cmake": "d6ae2c59253b668e4ba228d35a9cb969ad64d2386eec253253cbf39b640b2a89"
  },
  "generated_overrides": {
    "mhac-overrides\\datapath.cpp": "f09ba54bda377fde7cd2778e5d655e05ce58d8c6a65b724fd79a52938a85d23e",
    "mhac-overrides\\graphbuilder.cpp": "ebbff2d8683752f414362821cf47e82fdca1fd77fb2c01f0eddd80edc1366a8b",
    "mhac-overrides\\graphmanager.cpp": "d89c453b48039706c33c39975312c5b32a62158e9a9778cc46a40e318cf273f7"
  }
}''')

TOPOLOGIES = json.loads(r'''{
  "golden": {
    "nodes": [
      {
        "id": 1,
        "name": "Audio In",
        "audio_inputs": 0,
        "audio_outputs": 2,
        "midi_inputs": 0,
        "midi_outputs": 0
      },
      {
        "id": 2,
        "name": "Audio Out",
        "audio_inputs": 2,
        "audio_outputs": 0,
        "midi_inputs": 0,
        "midi_outputs": 0
      },
      {
        "id": 3,
        "name": "MIDI In",
        "audio_inputs": 0,
        "audio_outputs": 0,
        "midi_inputs": 0,
        "midi_outputs": 1
      },
      {
        "id": 4,
        "name": "MIDI Out",
        "audio_inputs": 0,
        "audio_outputs": 0,
        "midi_inputs": 1,
        "midi_outputs": 0
      },
      {
        "id": 100,
        "name": "MHAC Golden Receipt",
        "audio_inputs": 0,
        "audio_outputs": 2,
        "midi_inputs": 1,
        "midi_outputs": 0
      }
    ],
    "arcs": [
      {
        "source_node": 3,
        "source_port": 0,
        "destination_node": 100,
        "destination_port": 7
      },
      {
        "source_node": 100,
        "source_port": 0,
        "destination_node": 2,
        "destination_port": 0
      },
      {
        "source_node": 100,
        "source_port": 1,
        "destination_node": 2,
        "destination_port": 1
      }
    ]
  },
  "freeze": {
    "nodes": [
      {
        "id": 1,
        "name": "Audio In",
        "audio_inputs": 0,
        "audio_outputs": 2,
        "midi_inputs": 0,
        "midi_outputs": 0
      },
      {
        "id": 2,
        "name": "Audio Out",
        "audio_inputs": 2,
        "audio_outputs": 0,
        "midi_inputs": 0,
        "midi_outputs": 0
      },
      {
        "id": 3,
        "name": "MIDI In",
        "audio_inputs": 0,
        "audio_outputs": 0,
        "midi_inputs": 0,
        "midi_outputs": 1
      },
      {
        "id": 4,
        "name": "MIDI Out",
        "audio_inputs": 0,
        "audio_outputs": 0,
        "midi_inputs": 1,
        "midi_outputs": 0
      },
      {
        "id": 100,
        "name": "MHAC Freeze Socket",
        "audio_inputs": 2,
        "audio_outputs": 2,
        "midi_inputs": 1,
        "midi_outputs": 0
      }
    ],
    "arcs": [
      {
        "source_node": 1,
        "source_port": 0,
        "destination_node": 100,
        "destination_port": 0
      },
      {
        "source_node": 1,
        "source_port": 1,
        "destination_node": 100,
        "destination_port": 1
      },
      {
        "source_node": 3,
        "source_port": 0,
        "destination_node": 100,
        "destination_port": 14
      },
      {
        "source_node": 100,
        "source_port": 2,
        "destination_node": 2,
        "destination_port": 0
      },
      {
        "source_node": 100,
        "source_port": 3,
        "destination_node": 2,
        "destination_port": 1
      }
    ]
  }
}''')


class EvidenceError(ValueError):
    pass


def need(condition: bool, message: str) -> None:
    if not condition:
        raise EvidenceError(message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def reject_constant(value: str) -> None:
    raise EvidenceError("Non-finite JSON constant: " + value)


def finite_json_float(value: str) -> float:
    parsed = float(value)
    need(math.isfinite(parsed), "Non-finite JSON numeric value: " + value[:80])
    return parsed


def unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        need(key not in result, "Duplicate JSON key: " + key)
        result[key] = value
    return result


class Members:
    def __init__(self, archive: zipfile.ZipFile, prefix: str):
        need(isinstance(archive, zipfile.ZipFile), "Expected authenticated ZipFile")
        need("\\" not in prefix and not prefix.startswith("/"), "Unsafe member prefix")
        parts = PurePosixPath(prefix).parts
        need(all(part not in ("..", ".") for part in parts), "Unsafe member prefix")
        self.archive = archive
        self.prefix = prefix.rstrip("/") + "/" if prefix else ""
        self.inputs: dict[str, dict[str, Any]] = {}

    def read(self, member: str, limit: int = 4 * 1024 * 1024) -> bytes:
        path = PurePosixPath(member)
        need(not path.is_absolute() and "\\" not in member and
             all(part not in ("..", ".") for part in path.parts),
             "Unsafe exact member name")
        name = self.prefix + member
        info = self.archive.getinfo(name)
        need(not info.is_dir() and 0 <= info.file_size <= limit,
             "Member exceeds read limit: " + name)
        need(not (info.flag_bits & 1), "Encrypted evidence member")
        with self.archive.open(info) as stream:
            data = stream.read(limit + 1)
        need(len(data) == info.file_size and len(data) <= limit,
             "Truncated or oversized member: " + name)
        self.inputs[name] = {"sha256": digest(data), "byte_size": len(data)}
        return data

    def json(self, member: str) -> dict[str, Any]:
        value = json.loads(self.read(member).decode("utf-8-sig"),
                           object_pairs_hook=unique_pairs,
                           parse_float=finite_json_float,
                           parse_constant=reject_constant)
        need(isinstance(value, dict), "Expected JSON object: " + member)
        return value


def parse_float_wav(data: bytes) -> tuple[dict[str, Any], tuple[float, ...]]:
    need(44 <= len(data) <= 8 * 1024 * 1024, "WAV size outside independent bound")
    need(data[:4] == b"RIFF" and data[8:12] == b"WAVE", "Not a RIFF WAVE specimen")
    need(struct.unpack_from("<I", data, 4)[0] + 8 == len(data), "RIFF byte count mismatch")
    chunks: dict[bytes, bytes] = {}
    offset = 12
    while offset < len(data):
        need(len(chunks) < 32 and offset + 8 <= len(data), "Invalid WAV chunk framing")
        kind, size = struct.unpack_from("<4sI", data, offset)
        offset += 8
        need(kind not in chunks and offset + size <= len(data), "Duplicate or truncated WAV chunk")
        chunks[kind] = data[offset:offset + size]
        offset += size + (size & 1)
        need(offset <= len(data), "Missing WAV alignment byte")
    need(offset == len(data) and b"fmt " in chunks and b"data" in chunks, "Missing WAV chunks")
    need(len(chunks[b"fmt "]) >= 16, "Truncated WAVE fmt")
    code, channels, rate, byte_rate, align, bits = struct.unpack_from("<HHIIHH", chunks[b"fmt "])
    need(code == 3 and bits == 32 and channels == 2 and rate == 48000,
         "This audit only accepts the actual reviewed stereo 48 kHz IEEE float32 format")
    need(align == channels * 4 and byte_rate == rate * align, "WAV alignment/rate mismatch")
    payload = chunks[b"data"]
    need(0 < len(payload) <= 4 * 1024 * 1024 and len(payload) % align == 0, "Invalid WAV payload")
    values = tuple(value[0] for value in struct.iter_unpack("<f", payload))
    finite = all(math.isfinite(value) for value in values)
    measured = {
        "format_tag": code, "bits_per_sample": bits, "frames": len(payload) // align,
        "channels": channels, "sample_rate": rate, "finite": finite,
        "rms": math.sqrt(math.fsum(v * v for v in values) / len(values)) if finite else None,
        "peak": max(abs(v) for v in values) if finite else None,
        "sha256": digest(data), "sample_count": len(values),
    }
    return measured, values


def runtime_directory(case: dict[str, Any]) -> PureWindowsPath:
    path = PureWindowsPath(case["native_session_path"])
    need(path.is_absolute() and ".." not in path.parts and path.name == "audition.els",
         "Unexpected primary native-session path")
    return path.parent


def runtime_member(base: str, runtime_root: PureWindowsPath, scope: str, raw: str) -> str:
    path = PureWindowsPath(raw)
    need(path.is_absolute() and ".." not in path.parts, "Invalid runtime evidence path")
    relative = path.relative_to(runtime_root / PureWindowsPath(scope))
    need(relative.parts and all(part not in ("..", ".") for part in relative.parts),
         "Runtime specimen is outside its own phase/control")
    return base + "/" + scope + "/" + "/".join(relative.parts)


def parameter_observation(parameters: Any, case: dict[str, Any]) -> dict[str, Any]:
    need(isinstance(parameters, list) and len(parameters) == len(case["plugin"]["parameters"]),
         "Wrong complete parameter count")
    identities = [{"id": p.get("id"), "name": p.get("name")} for p in parameters]
    need(identities == case["plugin"]["parameters"], "Parameter IDs/names/order differ")
    need(all(finite_number(p.get("value")) and 0 <= p["value"] <= 1 for p in parameters),
         "Invalid normalized parameter observation")
    actual = {p["id"]: p["value"] for p in parameters}
    tolerance = case["expected"]["parameter_tolerance"]
    mismatches = [{"id": p["id"], "expected": p["value"], "actual": actual[p["id"]]}
                  for p in case["parameters"] if abs(actual[p["id"]] - p["value"]) > tolerance]
    return {"observed": parameters, "configured_values_match": not mismatches, "mismatches": mismatches}


def verify_envelope(report: dict[str, Any], case: dict[str, Any], phase: str,
                    nonces: set[str]) -> None:
    need(report.get("schema_version") == 1 and report.get("host") == "element" and
         report.get("case_id") == case["case_id"] and report.get("phase") == phase,
         "Adapter envelope mismatch")
    nonce = report.get("invocation_id")
    need(isinstance(nonce, str) and nonce == case.get("invocation_id"), "Stale or missing invocation nonce")
    need(str(uuid.UUID(nonce)) == nonce and nonce not in nonces, "Invalid or repeated invocation nonce")
    nonces.add(nonce)


def verify_process(process: dict[str, Any], phase: str, runtime_root: PureWindowsPath,
                   scope: str, host: dict[str, Any], expected_return: int) -> None:
    need(process.get("timed_out") is False and process.get("returncode") == expected_return,
         "Process timeout/crash/unexpected exit")
    need(type(process.get("pid")) is int and process["pid"] > 0, "Missing actual process ID")
    need(finite_number(process.get("elapsed_seconds")) and process["elapsed_seconds"] >= 0,
         "Invalid process timing")
    command = process.get("command")
    need(isinstance(command, list) and len(command) == 7, "Unexpected native invocation")
    need(PureWindowsPath(command[0]) == PureWindowsPath(host["executable"]),
         "Different executable in actual native invocation")
    need(command[1] == "--mhac-case" and command[3] == "--mhac-output" and
         command[5:] == ["--mhac-phase", phase], "Unexpected adapter arguments")
    need(PureWindowsPath(command[2]) == runtime_root / PureWindowsPath(scope) / "case.json" and
         PureWindowsPath(command[4]) == runtime_root / PureWindowsPath(scope) / "adapter.json",
         "Process report/case paths do not belong to this phase/control")


def audio_observation(reader: Members, base: str, root: PureWindowsPath, scope: str,
                      audio: dict[str, Any], frames: int, calls: int, midi_events: int
                      ) -> tuple[dict[str, Any], tuple[float, ...]]:
    member = runtime_member(base, root, scope, audio["wav_path"])
    measured, samples = parse_float_wav(reader.read(member, 8 * 1024 * 1024))
    for key, expected in (("frames", frames), ("channels", 2), ("sample_rate", 48000)):
        need(measured[key] == expected and audio.get(key) == expected, "Audio dimension mismatch: " + key)
    need(measured["finite"] and audio.get("finite") is True, "Non-finite specimen")
    for key in ("rms", "peak"):
        need(finite_number(audio.get(key)) and
             math.isclose(audio[key], measured[key], rel_tol=1e-9, abs_tol=1e-12),
             "Native metric differs from independently parsed WAV: " + key)
    need(audio.get("native_process_calls") == calls and
         audio.get("native_processed_frames") == frames and
         audio.get("native_input_midi_events") == midi_events,
         "Actual instance callback/frame/MIDI counts differ")
    measured.update({"member": member, "native_process_calls": audio["native_process_calls"],
                     "native_processed_frames": audio["native_processed_frames"],
                     "native_input_midi_events": audio["native_input_midi_events"],
                     "reported_input_peak": audio.get("input_peak")})
    return measured, samples


def setup_observation(reader: Members, base: str, root: PureWindowsPath, scope: str,
                      report: dict[str, Any], case: dict[str, Any], phase: str) -> dict[str, Any]:
    setup = report["state_setup"]
    need(setup.get("mode") == "one_silent_processing_block", "Missing declared state-setup mode")
    need(setup.get("order") == ORDERS[phase], "Incorrect actual setup/save/render order")
    timing = "before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"
    need(setup.get("timing") == timing and setup.get("native_process_calls_before") == 0 and
         setup.get("native_process_calls_after") == 1, "Setup timing/counter observation differs")
    parameters = parameter_observation(setup["parameters_before"], case)
    need(parameters["configured_values_match"], "Pre-callback setup parameters differ")
    need(setup.get("input_peak") == 0 and setup.get("midi_event_count") == 0 and
         setup.get("stimulus_parameter_event_count") == 0, "Setup was not silent/no-MIDI/no-automation")
    measured, _ = audio_observation(reader, base, root, scope, setup["audio"], 256, 1, 0)
    need(measured["rms"] == 0 and measured["peak"] == 0 and
         setup["audio"].get("input_peak") == 0, "Setup WAV/input is not exactly silent")
    return {"mode": setup["mode"], "timing": setup["timing"], "order": setup["order"],
            "parameters_before_any_callback": parameters, "measured_audio": measured,
            "native_process_calls_before": 0, "native_process_calls_after": 1,
            "input_peak": setup["input_peak"], "midi_event_count": setup["midi_event_count"],
            "stimulus_parameter_event_count": setup["stimulus_parameter_event_count"]}


def check_plugin(report: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    plugin = report["plugin"]
    for key in ("name", "class_id", "controller_id", "type"):
        need(plugin.get(key) == case["plugin"][key], "Actual plugin identity differs: " + key)
    bundle = PureWindowsPath(case["module_path"])
    binary = PureWindowsPath(case["module_binary"])
    actual = PureWindowsPath(report["loaded_module_path"])
    need(bundle.is_absolute() and actual.is_absolute() and not binary.is_absolute() and
         ".." not in bundle.parts + binary.parts + actual.parts, "Invalid module path")
    need(actual in (bundle, bundle / binary), "Actual module path is neither exact bundle nor declared binary")
    need(report.get("loaded_path_kind") == ("bundle" if actual == bundle else "declared_binary"),
         "Reported loaded-path classification differs")
    return parameter_observation(plugin["parameters"], case)


def decode_memory_block(text: str) -> bytes:
    length, encoded = text.split(".", 1)
    need(length.isdecimal() and len(length) <= 7 and len(encoded) <= 2 * 1024 * 1024,
         "Unbounded JUCE MemoryBlock encoding")
    size = int(length)
    need(0 < size <= 1024 * 1024, "Invalid JUCE MemoryBlock size")
    alphabet = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
    result = bytearray()
    value = bits = 0
    for character in encoded:
        need(character in alphabet, "Invalid JUCE MemoryBlock character")
        value |= alphabet.index(character) << bits
        bits += 6
        while bits >= 8:
            result.append(value & 255)
            value >>= 8
            bits -= 8
    need(size <= len(result) <= size + 2, "JUCE MemoryBlock length mismatch")
    return bytes(result[:size])


def safe_xml(data: bytes) -> ET.Element:
    need(len(data) <= 2 * 1024 * 1024 and
         b"<!DOCTYPE" not in data.upper() and b"<!ENTITY" not in data.upper(),
         "Unsupported or unsafe XML declaration")
    return ET.fromstring(data)


def native_state_observation(reader: Members, base: str, case: dict[str, Any],
                             result: dict[str, Any], active: bool) -> dict[str, Any]:
    native = reader.read(base + "/audition.els", 4 * 1024 * 1024)
    need(len(native) > 16, "Native .els is empty or truncated")
    native_hash = digest(native)
    phase_receipts = result["phases"]
    save_hash = phase_receipts["save"].get("native_session_sha256")
    restore_hash = phase_receipts["restore"].get("native_session_sha256")
    need(save_hash == native_hash, "Final .els differs from save-time receipt")
    if active:
        need(restore_hash == native_hash, "Final .els differs from restore-time receipt")
    xml_bytes = reader.read(base + "/save/session-inspect.xml", 2 * 1024 * 1024)
    nodes = safe_xml(xml_bytes).findall('.//Node[@id="100"]')
    need(len(nodes) == 1, "Unexpected native inspection plugin-node count")
    state = decode_memory_block(nodes[0].attrib["state"])
    need(len(state) >= 8 and state[:4] == bytes.fromhex("56433221"), "Unexpected binary XML state header")
    xml_size = int.from_bytes(state[4:8], "little")
    need(0 < xml_size <= len(state) - 8, "Truncated binary XML state")
    state_xml = safe_xml(state[8:8 + xml_size])
    sections = [child.tag for child in state_xml]
    need(sections == ["IComponent"], "Frozen baseline component/controller state layout changed")
    component = decode_memory_block(state_xml.findtext("IComponent"))
    family = "golden" if case["case_id"].startswith("golden-") else "freeze"
    if family == "golden":
        need(component[:4] == b"GR01", "Wrong Golden Receipt state magic")
        offset, scale = 4, 16777216
    else:
        need(component[:4] == b"MHFZ" and component[4:8] == b"\x01\x00\x00\x00",
             "Wrong Freeze Socket state magic/version")
        offset, scale = 8, 1000000
    need(len(component) == offset + 4 * len(case["parameters"]), "Native component state length differs")
    integers = struct.unpack_from("<" + "I" * len(case["parameters"]), component, offset)
    values = [value / scale for value in integers]
    wanted = [p["value"] for p in case["parameters"]] if active else STOPPED_VALUES[family]
    need(all(abs(a - b) <= 1e-6 for a, b in zip(values, wanted)), "Decoded native component values differ")
    return {"member": base + "/audition.els", "sha256": native_hash,
            "save_time_receipt_sha256": save_hash, "restore_time_receipt_sha256": restore_hash,
            "immutability_corroborated_by_both_phase_receipts": active,
            "immutability_limit": "Final archived bytes independently hashed; earlier on-disk bytes are attested by phase-time receipts.",
            "inspection_xml_sha256": digest(xml_bytes), "state_sections": sections,
            "component_magic": component[:4].decode("ascii"), "component_sha256": digest(component),
            "decoded_component_values": values,
            "codec_limit": "The component blob is decoded independently from the host-written inspection XML; this does not reimplement the complete native ValueTree serializer."}


def phase_observation(reader: Members, base: str, phase: str, expected: dict[str, Any],
                      result: dict[str, Any], host: dict[str, Any], nonces: set[str],
                      output: dict[str, Any]) -> tuple[float, ...] | None:
    case = reader.json(base + "/" + phase + "/case.json")
    report = reader.json(base + "/" + phase + "/adapter.json")
    receipt = result["phases"][phase]
    output.update({"reported_status": receipt.get("status"), "native_status": report.get("status"),
                   "native_error": report.get("error"), "native_checks": report.get("checks"),
                   "parameter_mismatch": report.get("parameter_mismatch"),
                   "observed_plugin": report.get("plugin"), "topology": report.get("topology"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    for key, value in expected.items():
        need(case.get(key) == value, "Runtime case differs from the reviewed fixture: " + key)
    verify_envelope(report, case, phase, nonces)
    active = expected.get("state_setup") == "one_silent_processing_block"
    should_pass = active or phase == "save"
    need(report.get("status") == ("PASS" if should_pass else "FAIL") and
         receipt.get("status") == report["status"], "Actual phase outcome differs from the baseline")
    root = runtime_directory(case)
    verify_process(receipt["process"], phase, root, phase, host, 0 if should_pass else 1)
    need(PureWindowsPath(receipt["isolation_root"]) == root / phase / "isolated",
         "Settings isolation is not specific to this phase")
    output["parameters"] = check_plugin(report, case)
    family = "golden" if case["case_id"].startswith("golden-") else "freeze"
    need(report.get("topology") == TOPOLOGIES[family], "Observed native topology differs from the baseline")
    if not should_pass:
        need(report["checks"]["parameters"]["status"] == "FAIL" and
             report.get("error", "").startswith("Configured/restored parameter value mismatch: "),
             "Stopped restore failed at an unexpected stage")
        need(not report.get("audio") and not report.get("state_setup"), "Stopped failure gained processing evidence")
        actual = [p["value"] for p in report["plugin"]["parameters"]]
        need(all(abs(a - b) <= 1e-6 for a, b in zip(actual, STOPPED_VALUES[family])),
             "Stopped restore values differ from the retained failure")
        need(output["parameters"]["mismatches"], "Stopped failure lacks independently observed parameter mismatch")
        output["stopped_failure_preserved"] = True
        return None
    need(output["parameters"]["configured_values_match"], "Saved/restored initial parameter values differ")
    for check in expected["required_checks"]:
        need(report["checks"][check]["status"] == "PASS" and receipt["checks"][check] == "PASS",
             "Required native/common check is not PASS: " + check)
    need(report.get("parameter_observation_phase") == "before_render", "Parameter observation timing differs")
    need(PureWindowsPath(report["native_session_path"]) == root / "audition.els", "Native-session report path differs")
    if active:
        output["state_setup"] = setup_observation(reader, base, root, phase, report, case, phase)
    else:
        need(not report.get("state_setup"), "Original stopped-save case acquired an undeclared setup callback")
    midi_count = sum(event["type"] in ("note_on", "note_off") for event in case["stimuli"])
    measured, samples = audio_observation(reader, base, root, phase, report["audio"], 96000, 375, midi_count)
    output["independently_measured_primary_audio"] = measured
    need(measured["rms"] >= expected["expected"]["rms_min"] and
         measured["peak"] <= expected["expected"]["peak_max"], "Measured audio violates the actual fixture bounds")
    need(measured["sha256"] == PRIMARY_HASHES[case["case_id"]], "Primary WAV differs from campaign-006 exact bytes")
    output["campaign006_exact_primary_wav_match"] = True
    for key in ("frames", "channels", "sample_rate", "finite", "sha256"):
        need(receipt["measured_audio"].get(key) == measured[key], "Common audio receipt differs: " + key)
    final = parameter_observation(report["post_render_plugin"]["parameters"], case)
    desired = {p["id"]: p["value"] for p in case["parameters"]}
    for event in case["stimuli"]:
        if event["type"] == "parameter":
            desired[event["id"]] = event["value"]
    need(all(abs(p["value"] - desired[p["id"]]) <= case["expected"]["parameter_tolerance"]
             for p in final["observed"]), "Final observed automation values differ")
    output["post_render_parameters"] = final["observed"]
    evidence = report["evidence"]
    need(evidence.get("host_source_sha") == HOST_PINS["source_sha"] and
         evidence.get("native_engine") == "element::GraphNode::render" and
         evidence.get("graph_enabled") is True and evidence.get("node_enabled") is True and
         evidence.get("node_bypassed") is False and evidence.get("plugin_suspended") is False and
         evidence.get("physical_audio_device") is False and evidence.get("stock_application") is False,
         "Actual native engine/enabled/bypass evidence differs")
    need(report.get("editor_observation_phase") == "after_core_state_and_audio_observations",
         "Editor interaction preceded core state/audio observation")
    for check in ("editor", "editor_control_interaction"):
        need(report["checks"][check]["status"] == "PASS", "Actual editor/control witness is not PASS")
    need(report["checks"]["custom_plugin_editor"]["status"] == "SKIP" and
         report["editor"].get("custom") is False, "Custom-editor limitation was not retained")
    interaction = report["editor"]["interaction"]
    need(all(finite_number(interaction.get(k)) for k in ("before", "edited", "observed", "restored")) and
         abs(interaction["edited"] - interaction["observed"]) <= 1e-6 and
         abs(interaction["before"] - interaction["restored"]) <= 1e-6 and
         abs(interaction["edited"] - interaction["before"]) > 1e-6,
         "Actual native editor control mutation/restoration differs")
    png_member = runtime_member(base, root, phase, report["editor"]["screenshot"])
    png = reader.read(png_member, 8 * 1024 * 1024)
    need(len(png) >= 24 and png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR",
         "Editor screenshot lacks a PNG header")
    width, height = struct.unpack_from(">II", png, 16)
    need(0 < width <= 4096 and 0 < height <= 4096, "Unbounded screenshot dimensions")
    output["editor"] = {"reported": report["editor"], "png_member": png_member,
                        "png_sha256": digest(png), "png_width": width, "png_height": height,
                        "limit": "Image bytes/header are checked; no human visual or physical interaction acceptance is inferred."}
    return samples


def negative_observation(reader: Members, base: str, kind: str, expected: dict[str, Any],
                         result: dict[str, Any], host: dict[str, Any], root: PureWindowsPath,
                         nonces: set[str], output: dict[str, Any]) -> None:
    scope = "negative/" + kind
    case = reader.json(base + "/" + scope + "/case.json")
    report = reader.json(base + "/" + scope + "/adapter.json")
    receipt = result["negative_controls"][kind]
    stage, diagnostic, phase = REFUSALS[kind]
    output.update({"native_status": report.get("status"), "native_error": report.get("error"),
                   "native_checks": report.get("checks"), "reported_control_status": receipt.get("status"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    verify_envelope(report, case, phase, nonces)
    verify_process(receipt["process"], phase, root, scope, host, 1)
    need(report.get("status") == "FAIL" and report.get("error") == diagnostic and
         report["checks"][stage]["status"] in ("FAIL", "BLOCKED"), "Negative control refused incorrectly")
    need(receipt.get("status") == "PASS" and receipt.get("actual_refusal_status") == "FAIL" and
         receipt.get("expected_rejection_check") == stage and receipt.get("reason") == diagnostic,
         "Common negative-control receipt differs from actual refusal")
    need(PureWindowsPath(receipt["isolation_root"]) == root / PureWindowsPath(scope) / "isolated",
         "Negative control settings isolation is not distinct")
    if kind == "no-signal":
        need(case["stimuli"] == [] and case["input_signal"]["type"] == "silence" and
             case["input_signal"]["amplitude"] == 0, "No-signal control still has driving stimuli")
        output["parameters"] = check_plugin(report, case)
        need(output["parameters"]["configured_values_match"], "No-signal control changed initial parameters")
        output["state_setup"] = setup_observation(reader, base, root, scope, report, case, "save")
        measured, _ = audio_observation(reader, base, root, scope, report["audio"], 96000, 375, 0)
        need(measured["rms"] == 0 and measured["peak"] == 0, "No-signal refusal lacks an actual silent specimen")
        output["independently_measured_refused_audio"] = measured
    elif kind == "wrong-class":
        need(case["plugin"]["class_id"] != expected["plugin"]["class_id"], "Wrong-class case was not changed")
    elif kind == "missing-module":
        need(PureWindowsPath(case["module_path"]) != root / "input" / "distribution" / PureWindowsPath(expected["bundle_path"]),
             "Missing-module case retained the positive module path")
    output["intended_refusal_observed"] = True


def audit_element(archive: zipfile.ZipFile, *, prefix: str = "",
                  infrastructure_sha: str = INFRASTRUCTURE_SHA,
                  campaign_sequence: int = 7) -> dict[str, Any]:
    reader = Members(archive, prefix)
    output: dict[str, Any] = {
        "schema_version": 1, "audit_kind": "independent authenticated-artifact inspection",
        "scope": "Four exact Element Windows fixtures against frozen campaign-006 baselines; target head/sequence supplied by the authenticated inspector request.",
        "target_infrastructure_sha": infrastructure_sha, "target_campaign_sequence": campaign_sequence,
        "qualification_credit": False, "promotion_authorized": False,
        "baseline": {"implementation_sha": BASELINE_IMPLEMENTATION_SHA,
                     "artifact_id": BASELINE_ARTIFACT_ID, "artifact_sha256": BASELINE_ARTIFACT_SHA256},
        "case_results": {}, "failures": [],
    }
    failures = output["failures"]
    nonces: set[str] = set()
    try:
        need(isinstance(infrastructure_sha, str) and re.fullmatch("[0-9a-f]{40}", infrastructure_sha),
             "Invalid explicit infrastructure SHA")
        need(type(campaign_sequence) is int and 1 <= campaign_sequence <= 1000000,
             "Invalid explicit campaign sequence")
        infrastructure = reader.json("infrastructure.json")
        need(infrastructure.get("infrastructure_sha") == infrastructure_sha and
             infrastructure.get("status") == "PASS", "Different infrastructure input")
        host = reader.json("host-build.json")
        need(host.get("status") == "PASS" and host.get("host") == "element" and
             host.get("platform") == "windows-x64" and host.get("stock_application_built") is False,
             "Host receipt does not describe the reviewed instrumented Windows build")
        for key, value in HOST_PINS.items():
            need(host.get(key) == value, "Host source/dependency/adapter bytes changed: " + key)
        need(isinstance(host.get("executable_sha256"), str) and
             re.fullmatch("[0-9a-f]{64}", host["executable_sha256"]), "Missing executable digest")
        output["host"] = {k: host.get(k) for k in ("source_sha", "source_tree", "executable_sha256",
                                                   "cache_key", "cache_reused", "qualification_kind")}
        campaign = reader.json("campaign/campaign.json")
        output["reported_module_campaign_status"] = campaign.get("status")
        need(campaign.get("sequence") == campaign_sequence and campaign.get("host") == "element" and
             campaign.get("platform") == "windows-x64" and campaign.get("status") == "FAIL" and
             campaign.get("promotion_authorized") is False, "Campaign envelope/outcome differs")
        rows = campaign.get("cases")
        need(isinstance(rows, list) and len(rows) == 4 and
             {row["case_id"] for row in rows} == set(EXPECTED_CASES), "Wrong campaign case inventory")
        rows_by_id = {row["case_id"]: row for row in rows}
        for case_id, expected in EXPECTED_CASES.items():
            item: dict[str, Any] = {"case_id": case_id, "phases": {}, "negative_controls": {}, "failures": []}
            output["case_results"][case_id] = item
            own_failures = item["failures"]
            base = "campaign/" + case_id
            active = expected.get("state_setup") == "one_silent_processing_block"
            result: dict[str, Any] = {}
            try:
                result = reader.json(base + "/result.json")
                item["reported_status"] = result.get("status")
                item["reported_reason"] = result.get("reason")
                item["reported_qualification_scope"] = result.get("qualification_scope")
                wanted = "PASS" if active else "FAIL"
                need(result.get("status") == wanted and rows_by_id[case_id].get("status") == wanted,
                     "Individual case outcome differs from the campaign-006 baseline")
                need(result.get("promotion_authorized") is False and result.get("host") == "element" and
                     result.get("platform") == "windows-x64", "Case scope/provenance differs")
                for key in ("source_sha", "source_tree", "dependencies", "adapter_files", "executable_sha256"):
                    need(result["host_provenance"].get(key) == host.get(key), "Case used a different host: " + key)
                acquisition = result["acquisition"]
                identity = acquisition["identity"]
                need(acquisition.get("status") == "PASS" and identity["source_sha"] == expected["source"]["sha"] and
                     identity["source_tree"] == expected["source"]["tree"] and
                     identity["artifact_id"] == expected["artifact"]["id"] and
                     identity["run_id"] == expected["artifact"]["run_id"] and
                     acquisition["outer_archive"]["sha256"] == expected["artifact"]["sha256"] and
                     acquisition["inner_archive"]["sha256"] == expected["artifact"]["inner_archive"]["sha256"] and
                     acquisition["payload"] == expected["payload"] and
                     acquisition["module_binary_sha256"] == expected["payload"][expected["module_binary"]],
                     "Distribution/source acquisition receipt differs")
                item["acquisition_receipt_matches_exact_source_and_distribution"] = True
            except Exception as error:
                own_failures.append("case receipt: " + type(error).__name__ + ": " + str(error)[:1200])
            samples: dict[str, tuple[float, ...]] = {}
            for phase in ("save", "restore"):
                phase_output: dict[str, Any] = {}
                item["phases"][phase] = phase_output
                try:
                    value = phase_observation(reader, base, phase, expected, result, host, nonces, phase_output)
                    if value is not None:
                        samples[phase] = value
                    phase_output["audit_consistency_status"] = "PASS"
                except Exception as error:
                    phase_output["audit_consistency_status"] = "FAIL"
                    phase_output["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
                    own_failures.append(phase + ": " + phase_output["audit_error"])
            try:
                save_case = reader.json(base + "/save/case.json")
                restore_case = reader.json(base + "/restore/case.json")
                root = runtime_directory(save_case)
                need(runtime_directory(restore_case) == root, "Fresh phase has a different native session path")
                need(result["phases"]["save"]["process"]["pid"] != result["phases"]["restore"]["process"]["pid"],
                     "Save/restore process IDs are not independent")
                item["native_saved_state"] = native_state_observation(reader, base, expected, result, active)
                if active:
                    a, b = samples["save"], samples["restore"]
                    same_count = len(a) == len(b)
                    maximum = max((abs(x - y) for x, y in zip(a, b)), default=0.0)
                    comparison = {"same_sample_count": same_count, "max_absolute_difference": maximum,
                                  "exact_float_samples_equal": same_count and a == b,
                                  "within_fixture_tolerance": same_count and maximum <= expected["expected"]["audio_abs_tolerance"]}
                    item["independent_save_restore_audio_comparison"] = comparison
                    need(comparison["exact_float_samples_equal"], "Fresh primary float samples differ")
                    need(result["fresh_process_state"].get("status") == "PASS" and
                         result["fresh_process_state"].get("maximum_sample_delta") == maximum,
                         "Common fresh-state comparison differs")
                    need(set(result.get("negative_controls", {})) == set(REFUSALS), "Missing or extra control inventory")
                    for kind in REFUSALS:
                        control: dict[str, Any] = {}
                        item["negative_controls"][kind] = control
                        try:
                            negative_observation(reader, base, kind, expected, result, host, root, nonces, control)
                            control["audit_consistency_status"] = "PASS"
                        except Exception as error:
                            control["audit_consistency_status"] = "FAIL"
                            control["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
                            own_failures.append(kind + ": " + control["audit_error"])
                else:
                    need(not result.get("negative_controls"), "Stopped failure was improperly credited with controls")
            except Exception as error:
                own_failures.append("state/comparison: " + type(error).__name__ + ": " + str(error)[:1200])
            item["audit_consistency_status"] = "FAIL" if own_failures else "PASS"
            failures.extend(case_id + ": " + message for message in own_failures)
        output["distinct_native_invocation_count"] = len(nonces)
        need(len(nonces) == 16, "The exact four phases plus controls did not provide 16 distinct invocations")
    except Exception as error:
        failures.append("global: " + type(error).__name__ + ": " + str(error)[:1200])
    output["inputs"] = reader.inputs
    output["audit_consistency_status"] = "FAIL" if failures else "PASS"
    return output
