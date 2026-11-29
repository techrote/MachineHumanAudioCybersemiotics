#!/usr/bin/env python3
"""Independent archive-only audit of Element campaign 9.

The authenticated inspector supplies the exact run/head/artifact archive. This
module never extracts or executes its contents and imports no common
qualification validators. The frozen campaign 7/8 auditor is left unchanged;
only its pure bounded readers and original four-case checks are reused.

Evidence-consistency status and actual module/case status remain separate.
POLYPHONEME coverage is default-score and parameter reconstruction with three
overlapping notes, one gain change and a declared silent setup block. It does
not establish authored-score editing, complete note-ownership semantics,
native custom-editor attachment, stock-application or owner acceptance.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import struct
from typing import Any
import zipfile

import audit_element as frozen

need = frozen.need
digest = frozen.digest
finite_number = frozen.finite_number
TARGET_INFRASTRUCTURE_SHA = "1bb01ff70aad3fd08aaebcd3379be2529982da35"
FROZEN_AUDITOR_BLOB = "83d0b3bcffcbf9da6b7d4c82e55803d3ac549be0"
POLY_SCOPE = {
    "instrumented_application": True,
    "default_score_parameter_reconstruction": True,
    "authored_score_mutation": False,
    "standard_preset_import": False,
    "full_note_ownership": False,
    "custom_editor_native_attachment": False,
    "stock_application": False,
    "physical_owner_audition": False,
}

EXPECTED_POLY = json.loads(r'''{
  "windows-x64": {
    "schema_version": 1,
    "case_id": "polyphoneme-default-score-windows-48k-256-active-state",
    "source": {
      "repository": "techrote/MachineHumanAudioCybersemiotics",
      "sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "tree": "c36672b5024257dcb2af4ca4f68f929243bfed0e"
    },
    "plugin": {
      "name": "MHAC POLYPHONEME",
      "type": "instrument",
      "class_id": "83E0A7C1F9B54D62A149EC7D40A3D8B6",
      "controller_id": "2D6BE914715C48AD91FEA2B7C08356E2",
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
      ]
    },
    "channels": {
      "input": 0,
      "output": 2
    },
    "sample_rate": 48000,
    "block_size": 256,
    "frame_count": 96000,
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
    "input_signal": {
      "type": "silence",
      "amplitude": 0,
      "frequency": 220,
      "seed": 831
    },
    "stimuli": [
      {
        "type": "note_on",
        "frame": 512,
        "channel": 1,
        "note": 60,
        "velocity": 0.75
      },
      {
        "type": "note_on",
        "frame": 8192,
        "channel": 1,
        "note": 64,
        "velocity": 0.5
      },
      {
        "type": "note_on",
        "frame": 12288,
        "channel": 1,
        "note": 67,
        "velocity": 0.5
      },
      {
        "type": "parameter",
        "frame": 24576,
        "id": "2300",
        "value": 0.4
      },
      {
        "type": "note_off",
        "frame": 32000,
        "channel": 1,
        "note": 60,
        "velocity": 0
      },
      {
        "type": "note_off",
        "frame": 40000,
        "channel": 1,
        "note": 64,
        "velocity": 0
      },
      {
        "type": "note_off",
        "frame": 48000,
        "channel": 1,
        "note": 67,
        "velocity": 0
      }
    ],
    "state_setup": "one_silent_processing_block",
    "state_setup_rationale": "The exact source publishes processor parameter snapshots at process completion. One explicitly observed silent/no-MIDI block adopts the default authored score and configured gain before native save. Fresh restoration must recover parameters before any processing, then execute the same declared silent block. Runtime voices/cursors are intentionally not serialized.",
    "exercise_editor": true,
    "required_checks": [
      "discovery",
      "identity",
      "processing",
      "parameters",
      "state",
      "topology"
    ],
    "optional_checks": [
      "editor"
    ],
    "processing_witness": "native-instance-callback-count",
    "expected": {
      "rms_min": 0.000001,
      "peak_max": 1,
      "parameter_tolerance": 0.000001,
      "audio_abs_tolerance": 0.00001
    },
    "platform": "windows-x64",
    "artifact": {
      "id": 15321228636,
      "name": "MHAC-VST-TTS-FOUNDRY-003-Windows",
      "run_id": 46289030240,
      "sha256": "87232d9752654820d15694e9521bc40bcdf8944f8c0af788865a54c78bc859f7",
      "inner_archive": {
        "path": "MHAC-VST-TTS-FOUNDRY-003.zip",
        "sha256": "be40b483f79edec6fd94056ed9f941cbd8abca3b51fe6318aea3febea9e5e244"
      }
    },
    "bundle_path": "MHACPolyphoneme.vst3",
    "module_binary": "Contents/x86_64-win/MHACPolyphoneme.vst3",
    "payload": {
      "Contents/Resources/LICENSE.txt": "bcefe3f3928dbc395deed6100b2e7dc74672a88c10e67a7803689961e30316a9",
      "Contents/Resources/SDK-LOCK.txt": "f3a7cd5525e466e0ea2e7878ba64c2a75c44b023d6ff79fe397f77032cb3c9a7",
      "Contents/Resources/moduleinfo.json": "5c954fe2912e1b0290dc9f3f1b63ca6ec687e6b7ddff749e78f89267acf5ac61",
      "Contents/Resources/polyphoneme.uidesc": "93bc076b2a48738c275bae1384ef10779ce32243ae5bb844255d52db008fd6e1",
      "Contents/x86_64-win/MHACPolyphoneme.vst3": "6497ce6d4c433310f64566816ce3fd36712409c18540fe78b9e08b3fd4afd447",
      "PlugIn.ico": "1dda09aceb9fa930a3894cce4ad57edd8fa48ce58157c97ba5f971d2d4e79821",
      "desktop.ini": "3f3d19c85c40231d4dec0c6526b77d8325031eb7d52fcf141d68feaa3a88547f"
    },
    "disposition": "infrastructure-witness-only",
    "hold_reason": "The exact #837 Foundry003 M3 distribution remains Draft/HOLD with owner and catalogue gates open. Authenticated package intake permits only this additive independent-host infrastructure witness; no programme promotion, standard-preset adoption or owner listening acceptance is authorized.",
    "identity_basis": {
      "package": "#837 exact Foundry003 M3 package; authenticated read-only distribution intake",
      "parameter_source_sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "parameters_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp",
      "default_score_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/authoring.hpp",
      "intake_run_id": 46296768376,
      "intake_implementation_sha": "ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f",
      "intake_receipt_git_blob": "cba6c95ba72c7cb0cee9b887aec1104463d05fab"
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "stock_application": false,
      "physical_owner_audition": false,
      "standard_preset_import": false,
      "authored_score_editing": false,
      "custom_editor_native_attachment": false
    },
    "editor_expectation": "Attempt the real host factory's advertised custom-editor wrapper lifecycle after all core state/audio observations. Preserve native VST3 attachment and authored-control interaction as BLOCKED without direct witnesses; a visible wrapper or JUCE snapshot must not imply native attachment or verified editor contents.",
    "negative_controls": [
      {
        "kind": "missing-module",
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "rationale": "The literal authenticated POLYPHONEME bundle must exist; another installed or rebuilt plugin cannot substitute."
      },
      {
        "kind": "wrong-class",
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "rationale": "The actual instantiated processor CID must match the exact reviewed POLYPHONEME processor CID."
      },
      {
        "kind": "malformed-state",
        "expected_stage": "state",
        "expected_status": "FAIL",
        "rationale": "Malformed native host state must be refused rather than replaced with a fresh default-score graph."
      },
      {
        "kind": "no-signal",
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "rationale": "This default-score MIDI-triggered case requires nonzero audio; suppressing all driving note and parameter stimuli must fail its positive RMS requirement."
      }
    ]
  },
  "linux-x86_64": {
    "schema_version": 1,
    "case_id": "polyphoneme-default-score-linux-48k-256-active-state",
    "source": {
      "repository": "techrote/MachineHumanAudioCybersemiotics",
      "sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "tree": "c36672b5024257dcb2af4ca4f68f929243bfed0e"
    },
    "plugin": {
      "name": "MHAC POLYPHONEME",
      "type": "instrument",
      "class_id": "83E0A7C1F9B54D62A149EC7D40A3D8B6",
      "controller_id": "2D6BE914715C48AD91FEA2B7C08356E2",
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
      ]
    },
    "channels": {
      "input": 0,
      "output": 2
    },
    "sample_rate": 48000,
    "block_size": 256,
    "frame_count": 96000,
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
    "input_signal": {
      "type": "silence",
      "amplitude": 0,
      "frequency": 220,
      "seed": 831
    },
    "stimuli": [
      {
        "type": "note_on",
        "frame": 512,
        "channel": 1,
        "note": 60,
        "velocity": 0.75
      },
      {
        "type": "note_on",
        "frame": 8192,
        "channel": 1,
        "note": 64,
        "velocity": 0.5
      },
      {
        "type": "note_on",
        "frame": 12288,
        "channel": 1,
        "note": 67,
        "velocity": 0.5
      },
      {
        "type": "parameter",
        "frame": 24576,
        "id": "2300",
        "value": 0.4
      },
      {
        "type": "note_off",
        "frame": 32000,
        "channel": 1,
        "note": 60,
        "velocity": 0
      },
      {
        "type": "note_off",
        "frame": 40000,
        "channel": 1,
        "note": 64,
        "velocity": 0
      },
      {
        "type": "note_off",
        "frame": 48000,
        "channel": 1,
        "note": 67,
        "velocity": 0
      }
    ],
    "state_setup": "one_silent_processing_block",
    "state_setup_rationale": "The exact source publishes processor parameter snapshots at process completion. One explicitly observed silent/no-MIDI block adopts the default authored score and configured gain before native save. Fresh restoration must recover parameters before any processing, then execute the same declared silent block. Runtime voices/cursors are intentionally not serialized.",
    "exercise_editor": true,
    "required_checks": [
      "discovery",
      "identity",
      "processing",
      "parameters",
      "state",
      "topology"
    ],
    "optional_checks": [
      "editor"
    ],
    "processing_witness": "native-instance-callback-count",
    "expected": {
      "rms_min": 0.000001,
      "peak_max": 1,
      "parameter_tolerance": 0.000001,
      "audio_abs_tolerance": 0.00001
    },
    "platform": "linux-x86_64",
    "artifact": {
      "id": 15320844667,
      "name": "MHAC-VST-TTS-FOUNDRY-003-Linux",
      "run_id": 46289030240,
      "sha256": "99e6a8e1ec1c5ac4b107433a8a107a04bb64a088cab171fb9954e320c6a2680d",
      "inner_archive": {
        "path": "MHAC-VST-TTS-FOUNDRY-003.zip",
        "sha256": "335573f24e25f53703c96b41d5beaca4cfd1aba3bb615b0c8882cadf1285573a"
      }
    },
    "bundle_path": "MHACPolyphoneme.vst3",
    "module_binary": "Contents/x86_64-linux/MHACPolyphoneme.so",
    "payload": {
      "Contents/Resources/LICENSE.txt": "d6115b263faa1cdf8c7372d70889c833dde1cec95252e7ee93e4f7d599ec96ca",
      "Contents/Resources/SDK-LOCK.txt": "b2bc8f2becfd68d0097d74da98c061b24d8d5ee11bbbc51ed717f6eb16363bcc",
      "Contents/Resources/moduleinfo.json": "7f2899800824bad308e0bb38e9837c79efe9036eb6e6f7720c41909dcd69fed8",
      "Contents/Resources/polyphoneme.uidesc": "4340f45236d0d0013daf16338116f7979f4acf60dd7cedaf16efcdef98e40f91",
      "Contents/x86_64-linux/MHACPolyphoneme.so": "51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033"
    },
    "disposition": "infrastructure-witness-only",
    "hold_reason": "The exact #837 Foundry003 M3 distribution remains Draft/HOLD with owner and catalogue gates open. Authenticated package intake permits only this additive independent-host infrastructure witness; no programme promotion, standard-preset adoption or owner listening acceptance is authorized.",
    "identity_basis": {
      "package": "#837 exact Foundry003 M3 package; authenticated read-only distribution intake",
      "parameter_source_sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
      "parameters_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp",
      "default_score_source": "tools/experimental/tts-foundry/vst-tts-foundry-003/authoring.hpp",
      "intake_run_id": 46296768376,
      "intake_implementation_sha": "ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f",
      "intake_receipt_git_blob": "cba6c95ba72c7cb0cee9b887aec1104463d05fab"
    },
    "coverage": {
      "instrumented_application": true,
      "multi_plugin_chain": false,
      "stock_application": false,
      "physical_owner_audition": false,
      "standard_preset_import": false,
      "authored_score_editing": false,
      "custom_editor_native_attachment": false
    },
    "editor_expectation": "Attempt the real host factory's advertised custom-editor wrapper lifecycle after all core state/audio observations. Preserve native VST3 attachment and authored-control interaction as BLOCKED without direct witnesses; a visible wrapper or JUCE snapshot must not imply native attachment or verified editor contents.",
    "negative_controls": [
      {
        "kind": "missing-module",
        "expected_stage": "discovery",
        "expected_status": "FAIL",
        "rationale": "The literal authenticated POLYPHONEME bundle must exist; another installed or rebuilt plugin cannot substitute."
      },
      {
        "kind": "wrong-class",
        "expected_stage": "identity",
        "expected_status": "FAIL",
        "rationale": "The actual instantiated processor CID must match the exact reviewed POLYPHONEME processor CID."
      },
      {
        "kind": "malformed-state",
        "expected_stage": "state",
        "expected_status": "FAIL",
        "rationale": "Malformed native host state must be refused rather than replaced with a fresh default-score graph."
      },
      {
        "kind": "no-signal",
        "expected_stage": "processing",
        "expected_status": "FAIL",
        "rationale": "This default-score MIDI-triggered case requires nonzero audio; suppressing all driving note and parameter stimuli must fail its positive RMS requirement."
      }
    ]
  }
}''')

HOST_EXPECTATIONS = json.loads(r'''{
  "windows-x64": {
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
      "README.md": "067f5e9e802b08b72531b1561087e269bf0b500799687cf00c7fbe6f615a1daf",
      "build.py": "fd4d67cf99980a58f9f5b5c4e13f4591a1184cc2b35fc34221e0dc643b7ac74e",
      "inject.cmake": "f7cb270bce79a6710a4a4cbdd4f3e1d240f13fceea18849cdc737178a4b6b841",
      "main.cpp": "a18926a1a1c49f8abc52bc018fe047d826efc142bf41d258ea7291dafbcd7abb",
      "target.cmake": "d6ae2c59253b668e4ba228d35a9cb969ad64d2386eec253253cbf39b640b2a89"
    },
    "generated_overrides": {
      "mhac-overrides\\datapath.cpp": "f09ba54bda377fde7cd2778e5d655e05ce58d8c6a65b724fd79a52938a85d23e",
      "mhac-overrides\\graphbuilder.cpp": "ebbff2d8683752f414362821cf47e82fdca1fd77fb2c01f0eddd80edc1366a8b",
      "mhac-overrides\\graphmanager.cpp": "d89c453b48039706c33c39975312c5b32a62158e9a9778cc46a40e318cf273f7"
    },
    "adapter_source_sha256": "ea9e49e711e5e7eda5ada318a3886ccedba38af628159538d22caf14c303a1f4"
  },
  "linux-x86_64": {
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
      "README.md": "067f5e9e802b08b72531b1561087e269bf0b500799687cf00c7fbe6f615a1daf",
      "build.py": "fd4d67cf99980a58f9f5b5c4e13f4591a1184cc2b35fc34221e0dc643b7ac74e",
      "inject.cmake": "be87ffd89860cc8822c73615b8f0eac184aa36ade552178f27dba84b7fc2cf33",
      "main.cpp": "d5a6021f500e05e3ebce9d6d418264c8a28835e2a43299a3f4552334625d0389",
      "target.cmake": "9e8c82ebf560032b62dfe75cdca81bf16db768f538696700bf5a34ec7cafbfbd"
    },
    "generated_overrides": {
      "mhac-overrides/datapath.cpp": "01c288b9152c309c159e5a0feffad0b248f644a16e29fcdc5dd752ec673575e2",
      "mhac-overrides/graphbuilder.cpp": "ef7706483ee137eb38b751c4c30ebddcbecc44c05e208253bb5fd2f1e1887d07",
      "mhac-overrides/graphmanager.cpp": "02b1dc87665499cdf31fcc642249f672deac55ace06708f488587b99b0d05adf"
    },
    "adapter_source_sha256": "03c6850a8607935ace922ceaf570761320af7d8951e36bc645b590a7a7b6e73c"
  }
}''')

DEFAULT_PHRASES = json.loads(r'''[
  {
    "text": "signal calls",
    "phones": [
      19,
      3,
      9,
      14,
      1,
      16,
      0,
      10,
      1,
      16,
      16,
      19
    ]
  },
  {
    "text": "echo returns",
    "phones": [
      2,
      22,
      4,
      0,
      15,
      2,
      12,
      5,
      15,
      14,
      19
    ]
  },
  {
    "text": "a word in the air",
    "phones": [
      1,
      0,
      25,
      4,
      15,
      8,
      0,
      3,
      14,
      0,
      23,
      2,
      0,
      1,
      3,
      15
    ]
  },
  {
    "text": "another word arrives",
    "phones": [
      1,
      14,
      4,
      23,
      2,
      15,
      0,
      25,
      4,
      15,
      8,
      0,
      1,
      15,
      15,
      3,
      18,
      2,
      19
    ]
  },
  {
    "text": "we make a mouth",
    "phones": [
      25,
      2,
      0,
      13,
      1,
      10,
      2,
      0,
      1,
      0,
      13,
      4,
      5,
      23
    ]
  },
  {
    "text": "we make a world",
    "phones": [
      25,
      2,
      0,
      13,
      1,
      10,
      2,
      0,
      1,
      0,
      25,
      4,
      15,
      16,
      8
    ]
  },
  {
    "text": "shape becomes song",
    "phones": [
      21,
      1,
      11,
      2,
      0,
      7,
      2,
      10,
      4,
      13,
      2,
      19,
      0,
      19,
      4,
      28
    ]
  },
  {
    "text": "the song becomes light",
    "phones": [
      23,
      2,
      0,
      19,
      4,
      28,
      0,
      7,
      2,
      10,
      4,
      13,
      2,
      19,
      0,
      16,
      3,
      9,
      24,
      12
    ]
  }
]''')

# Exact duration milliseconds after the pinned float constants are rounded by
# make_phrase_document. Enum order is Pause, A ... Ng in phonetics.hpp at b0ad3689.
PHONE_DURATIONS = (80, 130, 120, 110, 130, 130, 100, 65, 60, 70, 55, 50,
                   50, 85, 80, 85, 80, 80, 80, 85, 85, 90, 75, 80, 70,
                   75, 70, 75, 90)


def frozen_source_receipt() -> dict[str, Any]:
    path = Path(frozen.__file__)
    need(path.stat().st_size <= 128 * 1024, "Frozen auditor source exceeds bound")
    data = path.read_bytes()
    # The inspector runs on Linux, and the repository marks Python files LF.
    identity = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    need(identity == FROZEN_AUDITOR_BLOB, "Frozen campaign 7/8 auditor source changed")
    return {"git_blob": identity, "sha256": digest(data), "byte_size": len(data)}


def ppath(raw: Any, platform: str):
    need(isinstance(raw, str) and raw and "\0" not in raw, "Missing runtime path")
    if platform == "linux-x86_64":
        need("\\" not in raw, "Backslash in Linux runtime path")
        path = PurePosixPath(raw)
    else:
        path = PureWindowsPath(raw)
    need(path.is_absolute() and ".." not in path.parts, "Unsafe absolute runtime path")
    return path


def case_root(case: dict[str, Any], platform: str):
    path = ppath(case["native_session_path"], platform)
    need(path.name == "audition.els", "Wrong native project filename")
    return path.parent


def specimen_member(base: str, root, scope: str, raw: Any, platform: str) -> str:
    path = ppath(raw, platform)
    relative = path.relative_to(root.joinpath(*scope.split("/")))
    need(relative.parts and all(p not in ("..", ".") for p in relative.parts),
         "Specimen escaped its own phase/control")
    return base + "/" + scope + "/" + "/".join(relative.parts)


def check_process(process: dict[str, Any], phase: str, root, scope: str,
                  host: dict[str, Any], platform: str, expected_return: int) -> None:
    need(process.get("timed_out") is False and
         type(process.get("returncode")) is int and process["returncode"] == expected_return,
         "Actual process crashed, timed out or exited unexpectedly")
    need(type(process.get("pid")) is int and process["pid"] > 0 and
         finite_number(process.get("elapsed_seconds")) and 0 <= process["elapsed_seconds"] <= 7200,
         "Missing or unbounded native process observation")
    command = process.get("command")
    need(isinstance(command, list) and len(command) == 7 and
         command[1] == "--mhac-case" and command[3] == "--mhac-output" and
         command[5:] == ["--mhac-phase", phase], "Unexpected native command")
    directory = root.joinpath(*scope.split("/"))
    need(ppath(command[0], platform) == ppath(host["executable"], platform) and
         ppath(command[2], platform) == directory / "case.json" and
         ppath(command[4], platform) == directory / "adapter.json",
         "Native executable or invocation paths differ")


def verify_runtime_fixture(case: dict[str, Any], expected: dict[str, Any]) -> None:
    for key, value in expected.items():
        need(case.get(key) == value, "Runtime case differs from exact reviewed fixture: " + key)


def verify_case_receipt(result: dict[str, Any], expected: dict[str, Any],
                        row: dict[str, Any], host: dict[str, Any], platform: str) -> None:
    need(result.get("case_id") == expected["case_id"] and
         result.get("status") == row.get("status") and
         result.get("host") == "element" and result.get("platform") == platform and
         result.get("promotion_authorized") is False, "Case envelope/scope differs")
    for key in ("source_sha", "source_tree", "dependencies", "adapter_files",
                "adapter_source_sha256", "executable_sha256"):
        need(result["host_provenance"].get(key) == host.get(key),
             "Case host provenance differs: " + key)
    acquisition = result["acquisition"]
    identity = acquisition["identity"]
    need(acquisition.get("status") == "PASS" and
         identity["source_sha"] == expected["source"]["sha"] and
         identity["source_tree"] == expected["source"]["tree"] and
         identity["artifact_id"] == expected["artifact"]["id"] and
         identity["run_id"] == expected["artifact"]["run_id"] and
         acquisition["outer_archive"]["sha256"] == expected["artifact"]["sha256"] and
         acquisition["inner_archive"]["sha256"] == expected["artifact"]["inner_archive"]["sha256"] and
         acquisition["payload"] == expected["payload"] and
         acquisition["module_binary_sha256"] == expected["payload"][expected["module_binary"]],
         "Case acquisition differs from the exact authenticated distribution")


def bind_positive_acquisition(case: dict[str, Any], result: dict[str, Any],
                              expected: dict[str, Any], platform: str) -> dict[str, Any]:
    root = case_root(case, platform)
    need(root.name == expected["case_id"], "Runtime case directory differs from its exact case identity")
    acquisition = result["acquisition"]
    identity = acquisition["identity"]
    need(acquisition.get("case_id") == expected["case_id"] and
         acquisition.get("metadata_mode") == "live-github-api" and
         identity.get("producer_status") == "completed" and
         identity.get("producer_conclusion") == "success" and
         identity.get("github_digest") == "sha256:" + expected["artifact"]["sha256"] and
         acquisition.get("promotion_authorized") is False and
         acquisition.get("disposition") == expected["disposition"],
         "Acquisition lacks exact live successful producer provenance or retained HOLD scope")
    bundle = root / "input" / "distribution"
    for part in PurePosixPath(expected["bundle_path"]).parts:
        bundle /= part
    binary = bundle.joinpath(*PurePosixPath(expected["module_binary"]).parts)
    outer = root / "input" / "actions-artifact.zip"
    inner = (root / "input" / "outer").joinpath(*PurePosixPath(expected["artifact"]["inner_archive"]["path"]).parts)
    need(ppath(case["module_path"], platform) == bundle and
         ppath(acquisition["module_path"], platform) == bundle,
         "Runtime/acquisition module path is not the exact case extraction bundle")
    need(ppath(acquisition["module_binary"], platform) == binary,
         "Acquisition binary path differs from the declared payload file")
    need(ppath(acquisition["outer_archive"]["path"], platform) == outer and
         ppath(acquisition["inner_archive"]["path"], platform) == inner,
         "Acquisition archives do not belong to this exact case input directory")
    moduleinfo = bundle / "Contents" / "Resources" / "moduleinfo.json"
    need(ppath(acquisition["moduleinfo"]["path"], platform) == moduleinfo and
         acquisition["moduleinfo"]["sha256"] == expected["payload"]["Contents/Resources/moduleinfo.json"],
         "Module-information receipt differs from the exact extracted payload")
    return {"module_path": str(bundle), "module_binary": str(binary),
            "outer_archive_path": str(outer), "inner_archive_path": str(inner),
            "moduleinfo_path": str(moduleinfo), "metadata_mode": acquisition["metadata_mode"],
            "producer_status": identity["producer_status"],
            "producer_conclusion": identity["producer_conclusion"],
            "promotion_authorized": False}


def poly_plugin(report: dict[str, Any], case: dict[str, Any], platform: str) -> dict[str, Any]:
    for key in ("name", "type", "class_id", "controller_id"):
        need(report["plugin"].get(key) == case["plugin"][key], "Actual POLYPHONEME identity differs: " + key)
    bundle = ppath(case["module_path"], platform)
    relative = PurePosixPath(case["module_binary"])
    need(not relative.is_absolute() and ".." not in relative.parts and
         "\\" not in case["module_binary"], "Invalid declared module binary")
    actual = ppath(report["loaded_module_path"], platform)
    binary = bundle.joinpath(*relative.parts)
    need(actual in (bundle, binary), "Actual module is not the exact bundle or declared inner binary")
    need(report.get("loaded_path_kind") == ("bundle" if actual == bundle else "declared_binary"),
         "Actual loaded module classification differs")
    return frozen.parameter_observation(report["plugin"]["parameters"], case)


def poly_topology() -> dict[str, Any]:
    # Element exposes its four parameter ports after the two audio outputs.
    value = copy.deepcopy(frozen.TOPOLOGIES["golden"])
    value["nodes"][-1]["name"] = "MHAC POLYPHONEME"
    value["arcs"][0]["destination_port"] = 6
    return value


def poly_audio(reader, base: str, root, scope: str, audio: dict[str, Any],
               platform: str, frames: int, calls: int, midi: int):
    member = specimen_member(base, root, scope, audio["wav_path"], platform)
    measured, samples = frozen.parse_float_wav(reader.read(member, 8 * 1024 * 1024))
    for key, value in (("frames", frames), ("channels", 2)):
        need(type(audio.get(key)) is int and audio[key] == value and measured[key] == value,
             "WAV/native audio dimension differs: " + key)
    need(finite_number(audio.get("sample_rate")) and audio["sample_rate"] == 48000 and
         measured["sample_rate"] == 48000, "WAV/native sample rate differs")
    need(audio.get("finite") is True and measured["finite"], "Non-finite primary/setup specimen")
    for key in ("rms", "peak"):
        need(finite_number(audio.get(key)) and
             math.isclose(audio[key], measured[key], rel_tol=1e-9, abs_tol=1e-12),
             "Native metric differs from independently parsed WAV: " + key)
    need(all(type(audio.get(key)) is int for key in
             ("native_process_calls", "native_processed_frames", "native_input_midi_events")) and
         audio["native_process_calls"] == calls and audio["native_processed_frames"] == frames and
         audio["native_input_midi_events"] == midi, "Actual native callback/frame/MIDI witness differs")
    need(finite_number(audio.get("input_peak")) and audio["input_peak"] == 0,
         "Declared silent input has an invalid or nonzero observed peak")
    measured.update({"member": member, "native_process_calls": calls,
                     "native_processed_frames": frames, "native_input_midi_events": midi,
                     "reported_input_peak": audio["input_peak"]})
    return measured, samples


def poly_setup(reader, base: str, root, scope: str, report: dict[str, Any],
               case: dict[str, Any], phase: str, platform: str) -> dict[str, Any]:
    setup = report["state_setup"]
    timing = "before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"
    need(setup.get("mode") == "one_silent_processing_block" and
         setup.get("order") == frozen.ORDERS[phase] and setup.get("timing") == timing,
         "Declared setup/save/render ordering differs")
    need(type(setup.get("native_process_calls_before")) is int and
         type(setup.get("native_process_calls_after")) is int and
         setup["native_process_calls_before"] == 0 and setup["native_process_calls_after"] == 1,
         "Setup did not follow initial/restored parameters as the first actual callback")
    observed = frozen.parameter_observation(setup["parameters_before"], case)
    need(observed["configured_values_match"], "Parameters differ before any setup callback")
    need(finite_number(setup.get("input_peak")) and setup["input_peak"] == 0 and
         type(setup.get("midi_event_count")) is int and setup["midi_event_count"] == 0 and
         type(setup.get("stimulus_parameter_event_count")) is int and setup["stimulus_parameter_event_count"] == 0,
         "Setup contains undeclared or incorrectly typed stimuli")
    measured, _ = poly_audio(reader, base, root, scope, setup["audio"], platform, 256, 1, 0)
    need(measured["rms"] == 0 and measured["peak"] == 0, "Setup output is not exactly silent")
    return {"mode": setup["mode"], "timing": timing, "order": setup["order"],
            "parameters_before_any_callback": observed,
            "native_process_calls_before": 0, "native_process_calls_after": 1,
            "midi_event_count": 0, "stimulus_parameter_event_count": 0,
            "independently_measured_audio": measured}


def expected_phrase_bytes(index: int) -> bytes:
    item = DEFAULT_PHRASES[index]
    text = item["text"].encode("ascii")
    phones = item["phones"]
    need(0 < len(phones) <= 96 and len(text) < 256, "Invalid source-derived phrase inventory")
    header = struct.pack("<4sIIHHHBB", b"PH02", 2, 1, len(phones), len(text), 0, 0, 0)
    durations = [PHONE_DURATIONS[p] for p in phones] + [100] * (96 - len(phones))
    result = (header + text + b"\0" * (256 - len(text)) +
              bytes(phones) + b"\0" * (96 - len(phones)) +
              struct.pack("<96H", *durations) + b"\0" * (96 + 192))
    need(len(result) == 852, "Source-derived PH02 byte count differs")
    return result


def decode_poly_component(component: bytes, expected: dict[str, Any]) -> dict[str, Any]:
    # Independent bounded decoding of the pinned FV01/PP01/PH02 state layout.
    # This does not execute or import any plugin source.
    need(40 <= len(component) <= 65536 and component[:4] == b"FV01" and
         int.from_bytes(component[4:8], "little") == len(component) - 8,
         "Malformed POLYPHONEME FV01 component state")
    values = struct.unpack_from("<4d", component, 8)
    need(all(math.isfinite(v) and 0 <= v <= 1 for v in values), "Invalid saved normalized parameters")
    wanted = [p["value"] for p in expected["parameters"]]
    need(all(abs(a - b) <= expected["expected"]["parameter_tolerance"]
             for a, b in zip(values, wanted)), "Native saved parameter values differ")
    author = component[40:]
    need(len(author) == 9 + 8 * (852 + 49) and author[:4] == b"PP01" and
         int.from_bytes(author[4:8], "little") == 1 and author[8] == 8,
         "Saved score is not the source default generation/eight-lane structure")
    lanes = []
    cursor = 9
    for index in range(8):
        phrase = author[cursor:cursor + 852]
        need(phrase == expected_phrase_bytes(index),
             "Saved default phrase/pronunciation/performance differs in lane " + str(index))
        cursor += 852
        patch = struct.unpack_from("<5d", author, cursor)
        excitation = author[cursor + 40]
        delay = struct.unpack_from("<d", author, cursor + 41)[0]
        desired = (float(index) - 3, -.85 + 1.7 * index / 7, .75, .7 + .1 * index, 1.0)
        need(all(math.isfinite(v) and abs(v - target) <= 1e-12 for v, target in zip(patch, desired)) and
             excitation == index % 3 and delay == index * 900,
             "Saved default lane patch/delay differs in lane " + str(index))
        lanes.append({"lane": index, "text": DEFAULT_PHRASES[index]["text"],
                      "phrase_sha256": digest(phrase), "phone_count": len(DEFAULT_PHRASES[index]["phones"]),
                      "pitch": patch[0], "pan": patch[1], "gain": patch[2],
                      "character": patch[3], "rate": patch[4], "excitation": excitation,
                      "delay_ms": delay})
        cursor += 49
    need(cursor == len(author), "Trailing authored state bytes")
    return {"component_magic": "FV01", "component_sha256": digest(component),
            "decoded_parameter_values": list(values), "authored_magic": "PP01",
            "authored_sha256": digest(author), "authored_generation": 1, "default_lanes": lanes,
            "scope": "Exact source-default score and configured parameters decoded; no authored mutation or runtime voice/cursor continuation is tested."}


def poly_native_state(reader, base: str, expected: dict[str, Any],
                      result: dict[str, Any], require_restore: bool) -> dict[str, Any]:
    native = reader.read(base + "/audition.els", 4 * 1024 * 1024)
    need(len(native) > 16, "Native .els is empty or truncated")
    identity = digest(native)
    save_hash = result["phases"]["save"].get("native_session_sha256")
    restore_hash = result["phases"].get("restore", {}).get("native_session_sha256")
    need(save_hash == identity, "Final native project differs from its save-time receipt")
    if require_restore:
        need(restore_hash == identity, "Native project changed during fresh restoration")
    xml_data = reader.read(base + "/save/session-inspect.xml", 2 * 1024 * 1024)
    nodes = frozen.safe_xml(xml_data).findall('.//Node[@id="100"]')
    need(len(nodes) == 1, "Saved native graph lacks exactly one plugin node 100")
    state = frozen.decode_memory_block(nodes[0].attrib["state"])
    need(len(state) >= 8 and state[:4] == bytes.fromhex("56433221"),
         "Unexpected JUCE binary XML component state")
    count = int.from_bytes(state[4:8], "little")
    need(0 < count <= len(state) - 8, "Truncated JUCE state XML")
    state_xml = frozen.safe_xml(state[8:8 + count])
    sections = [child.tag for child in state_xml]
    need(sections == ["IComponent"], "Pinned processor/controller state-section inventory differs")
    component = frozen.decode_memory_block(state_xml.findtext("IComponent"))
    decoded = decode_poly_component(component, expected)
    return {"member": base + "/audition.els", "sha256": identity,
            "save_time_receipt_sha256": save_hash, "restore_time_receipt_sha256": restore_hash,
            "immutability_corroborated_by_both_phase_receipts": require_restore,
            "inspection_xml_sha256": digest(xml_data), "state_sections": sections,
            "decoded": decoded,
            "limit": "Final .els bytes are independently hashed. Earlier bytes are attested by phase receipts; component decoding uses the host-written inspection XML, not a new full ValueTree deserializer."}


def poly_editor(reader, base: str, root, phase: str, report: dict[str, Any],
                platform: str) -> dict[str, Any]:
    need(report.get("editor_observation_phase") == "after_core_state_and_audio_observations",
         "Editor attempt preceded state/audio observations")
    checks = report["checks"]
    need(checks["editor"]["status"] == "BLOCKED", "Optional custom-editor witness was promoted to a PASS")
    witness = report.get("editor")
    if witness is None:
        need(checks["editor"].get("detail") ==
             "No X11 DISPLAY is available for actual graphical editor qualification" and
             platform == "linux-x86_64", "Unexplained missing custom-editor attempt")
        return {"status": "BLOCKED", "wrapper_attempt_available": False,
                "native_attachment_observed": False, "authored_control_interaction_observed": False,
                "reason": checks["editor"]["detail"]}
    need(witness.get("custom") is True and witness.get("custom_editor_advertised") is True and
         witness.get("wrapper_showing") is True and
         witness.get("kind") == "advertised_custom_editor_wrapper" and
         witness.get("creation_path") == "element::NodeEditorFactory::createAudioProcessorEditor",
         "Custom wrapper lifecycle evidence differs from the reviewed adapter")
    need(witness.get("native_attachment", {}).get("status") == "BLOCKED" and
         checks["custom_plugin_editor"]["status"] == "BLOCKED" and
         checks["editor_control_interaction"]["status"] == "BLOCKED",
         "Unobserved native attachment/authored interaction received qualification credit")
    member = specimen_member(base, root, phase, witness["screenshot"], platform)
    image = reader.read(member, 8 * 1024 * 1024)
    need(len(image) >= 24 and image[:8] == b"\x89PNG\r\n\x1a\n" and image[12:16] == b"IHDR",
         "Wrapper screenshot lacks a PNG header")
    width, height = struct.unpack_from(">II", image, 16)
    need(0 < width <= 4096 and 0 < height <= 4096, "Unbounded wrapper screenshot dimensions")
    return {"status": "BLOCKED", "wrapper_attempt_available": True, "reported": witness,
            "png_member": member, "png_sha256": digest(image), "png_width": width, "png_height": height,
            "native_attachment_observed": False, "authored_control_interaction_observed": False,
            "limit": "Visible JUCE wrapper, header and bytes only; no IPlugView::attached return, native child pixels or human visual acceptance is inferred."}


def poly_phase(reader, base: str, phase: str, expected: dict[str, Any],
               result: dict[str, Any], host: dict[str, Any], platform: str,
               nonces: set[str], output: dict[str, Any]):
    case = reader.json(base + "/" + phase + "/case.json")
    report = reader.json(base + "/" + phase + "/adapter.json")
    receipt = result["phases"][phase]
    output.update({"reported_status": receipt.get("status"), "native_status": report.get("status"),
                   "native_error": report.get("error"), "native_checks": report.get("checks"),
                   "parameter_mismatch": report.get("parameter_mismatch"),
                   "observed_plugin": report.get("plugin"), "topology": report.get("topology"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    verify_runtime_fixture(case, expected)
    frozen.verify_envelope(report, case, phase, nonces)
    root = case_root(case, platform)
    output["positive_acquisition_path_binding"] = bind_positive_acquisition(case, result, expected, platform)
    need(ppath(receipt["isolation_root"], platform) == root / phase / "isolated",
         "Settings isolation is not specific to this fresh phase")
    native_status = report.get("status")
    need(native_status in ("PASS", "FAIL", "BLOCKED"), "Unexpected native phase status")
    check_process(receipt["process"], phase, root, phase, host, platform, 0 if native_status == "PASS" else 1)
    if native_status != "PASS":
        need(result.get("status") != "PASS" and receipt.get("status") != "PASS" and
             isinstance(report.get("error"), str) and report["error"] and
             any(isinstance(value, dict) and value.get("status") in ("FAIL", "BLOCKED")
                 for value in report.get("checks", {}).values()),
             "Adverse native phase lacks a retained diagnostic or was promoted")
        output["adverse_native_phase_preserved"] = True
        output["functional_observations_complete"] = False
        # Preserve independently readable partial specimens without treating
        # failure to finish the protocol as a successful processing witness.
        if isinstance(report.get("audio"), dict) and isinstance(report["audio"].get("wav_path"), str):
            member = specimen_member(base, root, phase, report["audio"]["wav_path"], platform)
            measured, _ = frozen.parse_float_wav(reader.read(member, 8 * 1024 * 1024))
            output["partial_audio_after_adverse_phase"] = {"member": member, **measured}
        return None
    need(receipt.get("status") == "PASS", "Native PASS was rejected by the common validator")
    parameters = poly_plugin(report, case, platform)
    output["parameters"] = parameters
    need(parameters["configured_values_match"], "Initial/freshly restored parameters differ")
    need(report.get("topology") == poly_topology(), "Actual native routing differs from the source-reviewed graph")
    need(report.get("parameter_observation_phase") == "before_render", "Parameter observation timing differs")
    need(ppath(report["native_session_path"], platform) == root / "audition.els",
         "Native session path differs")
    for key in expected["required_checks"]:
        need(report["checks"][key]["status"] == "PASS" and receipt["checks"][key] == "PASS",
             "Required native/common gate is not PASS: " + key)
    output["state_setup"] = poly_setup(reader, base, root, phase, report, case, phase, platform)
    measured, samples = poly_audio(reader, base, root, phase, report["audio"], platform, 96000, 375, 6)
    output["independently_measured_primary_audio"] = measured
    need(measured["rms"] >= expected["expected"]["rms_min"] and
         measured["peak"] <= expected["expected"]["peak_max"], "Measured specimen violates case-specific bounds")
    for key in ("frames", "channels", "sample_rate", "finite", "sha256"):
        need(receipt["measured_audio"].get(key) == measured[key], "Common specimen receipt differs: " + key)
    final = frozen.parameter_observation(report["post_render_plugin"]["parameters"], case)
    wanted = {p["id"]: p["value"] for p in case["parameters"]}
    for event in case["stimuli"]:
        if event["type"] == "parameter":
            wanted[event["id"]] = event["value"]
    need(all(abs(p["value"] - wanted[p["id"]]) <= case["expected"]["parameter_tolerance"]
             for p in final["observed"]), "Observed final gain automation differs")
    output["post_render_parameters"] = final["observed"]
    evidence = report["evidence"]
    need(evidence.get("host_source_sha") == HOST_EXPECTATIONS[platform]["source_sha"] and
         evidence.get("native_engine") == "element::GraphNode::render" and
         evidence.get("graph_enabled") is True and evidence.get("node_enabled") is True and
         evidence.get("node_bypassed") is False and evidence.get("plugin_suspended") is False and
         evidence.get("physical_audio_device") is False and evidence.get("stock_application") is False,
         "Actual native graph/enabled/bypass scope differs")
    output["editor"] = poly_editor(reader, base, root, phase, report, platform)
    need(receipt["checks"].get("editor") == "BLOCKED", "Common receipt hid custom-editor limitation")
    output["functional_observations_complete"] = True
    return samples


def poly_control(reader, base: str, kind: str, expected: dict[str, Any],
                 positive_case: dict[str, Any], result: dict[str, Any],
                 host: dict[str, Any], platform: str, nonces: set[str],
                 output: dict[str, Any]) -> None:
    scope = "negative/" + kind
    case = reader.json(base + "/" + scope + "/case.json")
    report = reader.json(base + "/" + scope + "/adapter.json")
    receipt = result["negative_controls"][kind]
    root = case_root(positive_case, platform)
    directory = root.joinpath(*scope.split("/"))
    stage, diagnostic, phase = frozen.REFUSALS[kind]
    output.update({"native_status": report.get("status"), "native_error": report.get("error"),
                   "native_checks": report.get("checks"), "reported_control_status": receipt.get("status"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    mutation = copy.deepcopy(positive_case)
    mutation["invocation_id"] = case.get("invocation_id")
    mutation["native_session_path"] = str(directory / "negative.els")
    if kind == "missing-module":
        mutation["module_path"] = str(directory / "does-not-exist.vst3")
    elif kind == "wrong-class":
        mutation["plugin"]["class_id"] = "0" * 32
    elif kind == "no-signal":
        mutation["stimuli"] = []
        mutation["input_signal"] = {"type": "silence", "amplitude": 0}
    need(case == mutation, "Negative control changed more than its declared stimulus/identity/state")
    frozen.verify_envelope(report, case, phase, nonces)
    check_process(receipt["process"], phase, root, scope, host, platform, 1)
    need(report.get("status") == "FAIL" and report.get("error") == diagnostic and
         report["checks"][stage]["status"] in ("FAIL", "BLOCKED") and
         report["checks"]["processing"]["status"] != "PASS", "Control lacked its exact intended native refusal")
    prior = () if kind == "missing-module" else ("discovery",) if kind in ("wrong-class", "malformed-state") else ("discovery", "identity")
    need(all(report["checks"][name]["status"] == "PASS" for name in prior),
         "Control failed before its intended rejection stage")
    need(receipt.get("status") == "PASS" and receipt.get("actual_refusal_status") == "FAIL" and
         receipt.get("expected_rejection_check") == stage and receipt.get("reason") == diagnostic,
         "Common control receipt promoted an unrelated failure")
    need(ppath(receipt["isolation_root"], platform) == directory / "isolated",
         "Control settings were not isolated from the positive phases")
    log = reader.read(base + "/" + scope + "/process.log", 256 * 1024)
    need(diagnostic.encode("utf-8") in log, "Native refusal diagnostic is absent from actual process log")
    output["process_log_sha256"] = digest(log)
    if kind == "malformed-state":
        malformed = reader.read(base + "/" + scope + "/negative.els", 1024)
        need(malformed == b"MHAC deliberately malformed native state\x00\xff",
             "Malformed native-state fixture differs")
        output["malformed_state_sha256"] = digest(malformed)
    elif kind == "no-signal":
        parameters = poly_plugin(report, case, platform)
        need(parameters["configured_values_match"], "No-signal control changed initial parameters")
        output["parameters"] = parameters
        output["state_setup"] = poly_setup(reader, base, root, scope, report, case, "save", platform)
        measured, _ = poly_audio(reader, base, root, scope, report["audio"], platform, 96000, 375, 0)
        need(measured["rms"] == 0 and measured["peak"] == 0, "No-signal control did not produce an actual silent specimen")
        output["independently_measured_refused_audio"] = measured
    output["intended_refusal_observed"] = True


def frozen_case(reader, case_id: str, expected: dict[str, Any], row: dict[str, Any],
                host: dict[str, Any], nonces: set[str]) -> dict[str, Any]:
    item: dict[str, Any] = {"case_id": case_id, "case_group": "frozen_campaign006_baseline",
                           "phases": {}, "negative_controls": {}, "failures": []}
    errors = item["failures"]
    base = "campaign/" + case_id
    active = expected.get("state_setup") == "one_silent_processing_block"
    result: dict[str, Any] = {}
    try:
        result = reader.json(base + "/result.json")
        item.update({"reported_status": result.get("status"), "reported_reason": result.get("reason"),
                     "reported_qualification_scope": result.get("qualification_scope")})
        wanted = "PASS" if active else "FAIL"
        need(result.get("status") == wanted, "Original case outcome differs from campaign 006")
        verify_case_receipt(result, expected, row, host, "windows-x64")
        item["acquisition_receipt_matches_exact_source_and_distribution"] = True
    except Exception as error:
        errors.append("case receipt: " + type(error).__name__ + ": " + str(error)[:1200])
    samples = {}
    for phase in ("save", "restore"):
        phase_output: dict[str, Any] = {}
        item["phases"][phase] = phase_output
        try:
            runtime_case = reader.json(base + "/" + phase + "/case.json")
            phase_output["positive_acquisition_path_binding"] = bind_positive_acquisition(
                runtime_case, result, expected, "windows-x64")
            value = frozen.phase_observation(reader, base, phase, expected, result, host, nonces, phase_output)
            if value is not None:
                samples[phase] = value
            phase_output["audit_consistency_status"] = "PASS"
        except Exception as error:
            phase_output["audit_consistency_status"] = "FAIL"
            phase_output["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
            errors.append(phase + ": " + phase_output["audit_error"])
    try:
        save_case = reader.json(base + "/save/case.json")
        restore_case = reader.json(base + "/restore/case.json")
        root = frozen.runtime_directory(save_case)
        need(frozen.runtime_directory(restore_case) == root, "Fresh phase selected another native project")
        need(result["phases"]["save"]["process"]["pid"] != result["phases"]["restore"]["process"]["pid"],
             "Save/restore process IDs are not independent")
        item["native_saved_state"] = frozen.native_state_observation(reader, base, expected, result, active)
        if active:
            a, b = samples["save"], samples["restore"]
            maximum = max((abs(x - y) for x, y in zip(a, b)), default=0.0)
            same_count = len(a) == len(b)
            comparison = {"same_sample_count": same_count, "max_absolute_difference": maximum,
                          "exact_float_samples_equal": same_count and a == b,
                          "within_fixture_tolerance": same_count and maximum <= expected["expected"]["audio_abs_tolerance"]}
            item["independent_save_restore_audio_comparison"] = comparison
            need(comparison["exact_float_samples_equal"], "Frozen active-state sample baseline changed")
            need(result["fresh_process_state"].get("status") == "PASS" and
                 result["fresh_process_state"].get("maximum_sample_delta") == maximum,
                 "Common frozen-state comparison differs")
            need(set(result.get("negative_controls", {})) == set(frozen.REFUSALS),
                 "Frozen active case lost a deliberate control")
            for kind in frozen.REFUSALS:
                control: dict[str, Any] = {}
                item["negative_controls"][kind] = control
                try:
                    frozen.negative_observation(reader, base, kind, expected, result, host, root, nonces, control)
                    control["audit_consistency_status"] = "PASS"
                except Exception as error:
                    control["audit_consistency_status"] = "FAIL"
                    control["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
                    errors.append(kind + ": " + control["audit_error"])
        else:
            need(not result.get("negative_controls"), "Stopped failure improperly acquired control credit")
    except Exception as error:
        errors.append("state/comparison: " + type(error).__name__ + ": " + str(error)[:1200])
    item["audit_consistency_status"] = "FAIL" if errors else "PASS"
    return item


def poly_case(reader, expected: dict[str, Any], row: dict[str, Any], host: dict[str, Any],
              platform: str, nonces: set[str]) -> dict[str, Any]:
    case_id = expected["case_id"]
    base = "campaign/" + case_id
    item: dict[str, Any] = {"case_id": case_id, "case_group": "additive_default_score_witness",
                           "coverage": dict(POLY_SCOPE), "phases": {}, "negative_controls": {},
                           "failures": [], "functional_observations_complete": False}
    errors = item["failures"]
    result: dict[str, Any] = {}
    try:
        result = reader.json(base + "/result.json")
        item.update({"reported_status": result.get("status"), "reported_reason": result.get("reason"),
                     "reported_qualification_scope": result.get("qualification_scope")})
        need(result.get("status") in ("PASS", "FAIL", "BLOCKED"), "Unexpected additive case status")
        verify_case_receipt(result, expected, row, host, platform)
        item["acquisition_receipt_matches_exact_source_and_distribution"] = True
    except Exception as error:
        errors.append("case receipt: " + type(error).__name__ + ": " + str(error)[:1200])
    samples = {}
    phases = result.get("phases", {})
    try:
        need(isinstance(phases, dict) and set(phases) in ({"save"}, {"save", "restore"}),
             "Missing or unexpected actual phase inventory")
    except Exception as error:
        errors.append("phase inventory: " + type(error).__name__ + ": " + str(error)[:1200])
    for phase in ("save", "restore"):
        phase_output: dict[str, Any] = {}
        item["phases"][phase] = phase_output
        if phase not in phases:
            phase_output.update({"audit_consistency_status": "BLOCKED", "native_status": "NOT_RUN",
                                 "reason": "No phase receipt; earlier hosting failure retained without restore credit."})
            if result.get("status") == "PASS":
                errors.append(phase + ": PASS case has no actual phase receipt")
            continue
        try:
            value = poly_phase(reader, base, phase, expected, result, host, platform, nonces, phase_output)
            if value is not None:
                samples[phase] = value
            phase_output["audit_consistency_status"] = "PASS"
        except Exception as error:
            phase_output["audit_consistency_status"] = "FAIL"
            phase_output["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
            errors.append(phase + ": " + phase_output["audit_error"])
    try:
        if "save" in samples:
            save_case = reader.json(base + "/save/case.json")
            root = case_root(save_case, platform)
            item["native_saved_state"] = poly_native_state(reader, base, expected, result, "restore" in samples)
        if set(samples) == {"save", "restore"}:
            restore_case = reader.json(base + "/restore/case.json")
            need(case_root(restore_case, platform) == root, "Fresh process selected another project")
            verify_runtime_fixture(restore_case, expected)
            need(phases["save"]["process"]["pid"] != phases["restore"]["process"]["pid"],
                 "Native save/restore did not use separate process IDs")
            a, b = samples["save"], samples["restore"]
            maximum = max((abs(x - y) for x, y in zip(a, b)), default=0.0)
            same_count = len(a) == len(b)
            comparison = {"same_sample_count": same_count, "max_absolute_difference": maximum,
                          "exact_float_samples_equal": same_count and a == b,
                          "within_fixture_tolerance": same_count and maximum <= expected["expected"]["audio_abs_tolerance"],
                          "cross_platform_bit_identity_required": False}
            item["independent_save_restore_audio_comparison"] = comparison
            if comparison["within_fixture_tolerance"]:
                need(result["fresh_process_state"].get("status") == "PASS" and
                     result["fresh_process_state"].get("maximum_sample_delta") == maximum,
                     "Common fresh-state comparison differs")
                need(set(result.get("negative_controls", {})) == set(frozen.REFUSALS),
                     "Complete positive baseline lacks four deliberate controls")
                for kind in frozen.REFUSALS:
                    control: dict[str, Any] = {}
                    item["negative_controls"][kind] = control
                    try:
                        poly_control(reader, base, kind, expected, save_case, result, host, platform, nonces, control)
                        control["audit_consistency_status"] = "PASS"
                    except Exception as error:
                        control["audit_consistency_status"] = "FAIL"
                        control["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
                        errors.append(kind + ": " + control["audit_error"])
                item["functional_observations_complete"] = not errors
                if item["functional_observations_complete"]:
                    need(result.get("status") == "PASS", "Complete observations conflict with common case outcome")
            else:
                need(result.get("status") == "FAIL" and not result.get("negative_controls"),
                     "Failed fresh-state audio comparison was promoted or given control credit")
                item["adverse_fresh_state_comparison_preserved"] = True
        else:
            need(result.get("status") != "PASS" and not result.get("negative_controls"),
                 "Incomplete positive baseline received qualification/control credit")
    except Exception as error:
        errors.append("state/comparison: " + type(error).__name__ + ": " + str(error)[:1200])
    item["functional_observations_complete"] = item["functional_observations_complete"] and not errors
    item["audit_consistency_status"] = "FAIL" if errors else "PASS"
    return item


def audit_element_campaign9(archive: zipfile.ZipFile, *, platform: str,
                            infrastructure_sha: str, campaign_sequence: int = 9,
                            prefix: str = "") -> dict[str, Any]:
    reader = frozen.Members(archive, prefix)
    output: dict[str, Any] = {
        "schema_version": 1,
        "audit_kind": "independent authenticated-artifact inspection",
        "scope": "Campaign 9 only: original Windows campaign-006 baselines are reported separately from the additive default-score POLYPHONEME case.",
        "target_infrastructure_sha": infrastructure_sha,
        "target_campaign_sequence": campaign_sequence, "platform": platform,
        "qualification_credit": False, "promotion_authorized": False,
        "frozen_baseline": {
            "implementation_sha": frozen.BASELINE_IMPLEMENTATION_SHA,
            "artifact_id": frozen.BASELINE_ARTIFACT_ID,
            "artifact_sha256": frozen.BASELINE_ARTIFACT_SHA256,
            "cases": {},
        },
        "additive_default_score_cases": {}, "failures": [],
    }
    failures = output["failures"]
    nonces: set[str] = set()
    try:
        need(platform in ("windows-x64", "linux-x86_64"), "Unexpected campaign 9 platform")
        need(infrastructure_sha == TARGET_INFRASTRUCTURE_SHA and
             re.fullmatch("[0-9a-f]{40}", infrastructure_sha) and
             type(campaign_sequence) is int and campaign_sequence == 9,
             "This independent audit is bound only to the reviewed campaign 9 implementation")
        output["frozen_auditor_source"] = frozen_source_receipt()
        infrastructure = reader.json("infrastructure.json")
        need(infrastructure.get("infrastructure_sha") == infrastructure_sha and
             infrastructure.get("status") == "PASS", "Different infrastructure input")
        host = reader.json("host-build.json")
        output["host_build_status"] = host.get("status")
        need(host.get("status") == "PASS" and host.get("host") == "element" and
             host.get("platform") == platform and host.get("stock_application_built") is False,
             "Host receipt does not describe the reviewed instrumented build")
        for key, value in HOST_EXPECTATIONS[platform].items():
            need(host.get(key) == value, "Campaign 9 host source/adapter/generated bytes differ: " + key)
        need(isinstance(host.get("executable_sha256"), str) and
             re.fullmatch("[0-9a-f]{64}", host["executable_sha256"]), "Missing executable digest")
        checkouts = host.get("source_checkout_verification")
        pins = HOST_EXPECTATIONS[platform]
        need(isinstance(checkouts, dict) and isinstance(checkouts.get("dependencies"), dict) and
             set(checkouts["dependencies"]) == set(pins["dependencies"]),
             "Pinned recursive checkout receipts are incomplete")
        pairs = [(checkouts.get("host"), {"sha": pins["source_sha"], "tree": pins["source_tree"]})]
        pairs += [(checkouts["dependencies"][name], pin) for name, pin in pins["dependencies"].items()]
        for actual, pin in pairs:
            need(isinstance(actual, dict) and actual.get("sha") == pin["sha"] and
                 actual.get("tree") == pin["tree"] and actual.get("untracked_payload") == {} and
                 actual.get("tracked_diff_sha256") == digest(b'""'),
                 "Host or dependency checkout was changed or untracked")
        output["host"] = {key: host.get(key) for key in
                          ("source_sha", "source_tree", "adapter_files", "adapter_source_sha256",
                           "generated_overrides", "executable_sha256", "cache_key",
                           "cache_reused", "qualification_kind")}
        output["host"]["clean_checkout_receipts_verified"] = len(pairs)
        campaign = reader.json("campaign/campaign.json")
        output["reported_module_campaign_status"] = campaign.get("status")
        need(campaign.get("sequence") == 9 and campaign.get("host") == "element" and
             campaign.get("platform") == platform and campaign.get("promotion_authorized") is False,
             "Campaign identity/scope differs")
        expected_poly = EXPECTED_POLY[platform]
        expected_ids = set(frozen.EXPECTED_CASES) if platform == "windows-x64" else set()
        expected_ids.add(expected_poly["case_id"])
        rows = campaign.get("cases")
        need(isinstance(rows, list) and len(rows) == len(expected_ids) and
             all(isinstance(row, dict) for row in rows) and
             {row.get("case_id") for row in rows} == expected_ids,
             "Campaign omitted or substituted an exact requested case")
        by_id = {row["case_id"]: row for row in rows}
        statuses = [row.get("status") for row in rows]
        need(all(value in ("PASS", "FAIL", "BLOCKED", "SKIP") for value in statuses),
             "Unknown case outcome in campaign rows")
        aggregate = "FAIL" if "FAIL" in statuses else "BLOCKED" if any(
            value in ("BLOCKED", "SKIP") for value in statuses) else "PASS"
        need(campaign.get("status") == aggregate, "Aggregate campaign status hides individual case outcomes")
        if platform == "windows-x64":
            for case_id, expected in frozen.EXPECTED_CASES.items():
                item = frozen_case(reader, case_id, expected, by_id[case_id], host, nonces)
                output["frozen_baseline"]["cases"][case_id] = item
                failures.extend(case_id + ": " + message for message in item["failures"])
            need(len(nonces) == 16, "Frozen four-case baseline lacks its 16 independent invocations")
            output["frozen_baseline"]["distinct_native_invocation_count"] = len(nonces)
            output["frozen_baseline"]["audit_consistency_status"] = (
                "PASS" if all(item["audit_consistency_status"] == "PASS"
                              for item in output["frozen_baseline"]["cases"].values()) else "FAIL")
            output["frozen_baseline"]["original_stopped_failures_required"] = True
        else:
            output["frozen_baseline"].update({"audit_consistency_status": "NOT_APPLICABLE",
                                               "reason": "No frozen-catalogue Linux distribution was admitted by the original four Windows fixtures."})
        before_poly = len(nonces)
        item = poly_case(reader, expected_poly, by_id[expected_poly["case_id"]], host, platform, nonces)
        output["additive_default_score_cases"][expected_poly["case_id"]] = item
        failures.extend(expected_poly["case_id"] + ": " + message for message in item["failures"])
        observed_poly = len(nonces) - before_poly
        output["additive_distinct_native_invocation_count"] = observed_poly
        if item["functional_observations_complete"]:
            need(observed_poly == 6, "Complete Poly save/restore and four controls lack six distinct invocations")
        else:
            need(0 <= observed_poly <= 6, "Unexpected Poly invocation inventory")
        output["distinct_native_invocation_count"] = len(nonces)
    except Exception as error:
        failures.append("global: " + type(error).__name__ + ": " + str(error)[:1200])
    output["inputs"] = reader.inputs
    output["audit_consistency_status"] = "FAIL" if failures else "PASS"
    return output
