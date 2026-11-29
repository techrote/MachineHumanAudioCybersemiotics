#!/usr/bin/env python3
"""Independent, archive-only Bespoke campaign-009 evidence audit.

No archived code or plugin is extracted, imported or executed. Native .bsk
framing, saved parameter-slider state and VST3 component state are decoded
separately. Consistency of adverse evidence is not functional qualification.
"""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import uuid
from typing import Any
import zipfile

import audit_element as frozen
import audit_element_campaign9 as poly

need = frozen.need
digest = frozen.digest
finite = frozen.finite_number
TARGET = "1bb01ff70aad3fd08aaebcd3379be2529982da35"
HELPERS = {frozen.__name__: "83d0b3bcffcbf9da6b7d4c82e55803d3ac549be0",
           poly.__name__: "d56e4ef082d6cc837c485baa062c5aea46077c34"}
HOST = json.loads(r'''{
  "source_sha": "e5195c38fdb2a7de5372a5e6d86fc63a0e433450",
  "source_tree": "507d53c3a9be38ac6eb246434f8a58feaa76b035",
  "dependencies": {
    "libs/JUCE": {
      "sha": "4f43011b96eb0636104cb3e433894cda98243626",
      "tree": "e7a184600e6fd3c1dd258ebed7b98ba3a9756805",
      "url": "https://github.com/juce-framework/JUCE"
    },
    "libs/ableton-link": {
      "sha": "a4e4c2f3e598e28e5bea90002f954b997b8c8c53",
      "tree": "b888ad15a23163441ef40ec0047840440f37a1b0",
      "url": "https://github.com/Ableton/link.git"
    },
    "libs/ableton-link/modules/asio-standalone": {
      "sha": "01b4e87c04abd4daec58e40463bcdc150085b269",
      "tree": "a537b6b462ba97b797bd7bbf037f96b6e5bc9574",
      "url": "https://github.com/chriskohlhoff/asio.git"
    },
    "libs/exprtk": {
      "sha": "ca58bbd8bcf1165dbe20268e91ccfd2d0e18e5dc",
      "tree": "f13781d7b0acf9da679891956b34eefe7cc0d129",
      "url": "https://github.com/ArashPartow/exprtk.git"
    },
    "libs/json/jsoncpp": {
      "sha": "5defb4ed1a4293b8e2bf641e16b156fb9de498cc",
      "tree": "39cf2691e2a8bd5329890d04c717071812c7aa9f",
      "url": "https://github.com/open-source-parsers/jsoncpp.git"
    },
    "libs/oddsound-mts/MTS-ESP": {
      "sha": "fcfaa59a043d515d288c9d587bf61a0a7d7571a8",
      "tree": "78f8cf575d096ccfebfbfb3ba949173f14f13335",
      "url": "https://github.com/ODDSound/MTS-ESP"
    },
    "libs/pybind11": {
      "sha": "d6ae0e163a6fb414c81c7f4a98291460e5a18bfe",
      "tree": "0da641b9643690d40efd9f53befc3b50e4218a55",
      "url": "https://github.com/pybind/pybind11"
    },
    "libs/readerwriterqueue": {
      "sha": "8e7627d18c2108aca178888d88514179899a044f",
      "tree": "16d597c36cd62f2b82098709348e3d4301ee4fc9",
      "url": "https://github.com/cameron314/readerwriterqueue.git"
    },
    "libs/tuning-library": {
      "sha": "eb8617be49ac3c2436cf54de6bff94a1b1c94acf",
      "tree": "12eb1f5bc158b17d4cb692055816f1db5a2528c3",
      "url": "https://github.com/surge-synthesizer/tuning-library"
    }
  },
  "adapter_source_sha256": "af9a0ecffb87f0b147b7607d023c8a1c7cbd141b509c533e6fa517fba97c44bb",
  "adapter_files": {
    "upstream.patch": "a36e2c957abf2efc3ed1bb351bfe901178eb7b9453725985153180f2e16efcbf",
    "MHACQualification.h": "1f5d46c8af4d3cb50a65451a02ca689d44ce855ab026989bd166ea583e54a8f3",
    "MHACQualification.cpp": "e59f42d8128f7bd760eda6579e0824225a26590cb2be4d46ce3b605807707d86",
    "build.py": "8b345eb6221be750ceb17c3479185997940c0752ebdd1a0735f69553720de40f",
    "provision_windows_opengl.py": "97dc140e32ff9775b3a9241c79ee197f6f660696bd78afab12a8e7397e931e68",
    "windows-opengl-lock.json": "2b477af6e6df6fc112dfffc20d0c80429c4187515c25fed7dd102b997b995ac4"
  },
  "normalized_patch_sha256": "7c5bf40d9c37f4c7630449ed179826bdf5d6c54815e8b8e1a867664330bb3614",
  "empty_diff_sha256": "12ae32cb1ec02d01eda3581b127c1fee3b0dc53572ed6baf239721a03d82e126"
}''')
# Exact platform checkout bytes, independently reproduced from target Git blobs.
# Root attributes force LF for md/json/py; Windows CRLF applies only to this
# adapter's .gitattributes, C++ source and header. upstream.patch is -text.
HOST_BY_PLATFORM = {"linux-x86_64": copy.deepcopy(HOST), "windows-x64": copy.deepcopy(HOST)}
HOST_BY_PLATFORM["windows-x64"]["adapter_source_sha256"] = "9d541734837e3cb311276757ba27a6255507c7baf4234524ba7b1a8cda222f94"
HOST_BY_PLATFORM["windows-x64"]["adapter_files"]["MHACQualification.cpp"] = "eebbfe187f0524bd58926f68647c08ae61070d3bef1441bb8ac7d0de73dfaecd"
HOST_BY_PLATFORM["windows-x64"]["adapter_files"]["MHACQualification.h"] = "e59d6f4657d2df15ffa7038b1e57f353427d3c97afab116607ccefe3585d7d40"
REFUSALS = {
    "missing-module": ("discovery", "missing or non-VST3 distribution bundle", "save", ()),
    "wrong-class": ("identity", "runtime processor CID mismatch", "save", ("discovery",)),
    "malformed-state": ("state", "native patch did not reconstruct VSTPlugin", "restore", ("discovery",)),
    "no-signal": ("processing", "audio RMS below case-specific lower bound", "save", ("discovery", "identity")),
}
MODULE_SEPARATOR = b"ryanchallinor"
CONTROL_SEPARATOR = b"controlseparator"
SCOPE = {"instrumented_application": True, "single_plugin_graph": True,
         "custom_editor_native_attachment": False, "authored_control_interaction": False,
         "full_note_ownership": False, "primary_input_midi_total_and_bytes": False,
         "separate_pre_save_counter": False, "stock_application": False, "physical_owner_audition": False}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def helper_sources():
    result = {}
    for module in (frozen, poly):
        path = Path(module.__file__)
        need(path.stat().st_size <= 128 * 1024, "Oversized source-bound audit helper")
        data = path.read_bytes()
        need(git_blob(data) == HELPERS[module.__name__], "Independent audit helper source changed")
        result[module.__name__] = {"git_blob": git_blob(data), "sha256": digest(data)}
    return result


def strict_json(data):
    value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=frozen.unique_pairs,
                       parse_float=frozen.finite_json_float, parse_constant=frozen.reject_constant)
    need(isinstance(value, dict), "Expected native JSON object")
    return value


class Cursor:
    def __init__(self, data):
        need(isinstance(data, bytes) and len(data) <= 4 * 1024 * 1024, "Unbounded native byte span")
        self.data, self.pos = data, 0

    def take(self, count):
        need(type(count) is int and 0 <= count <= len(self.data) - self.pos, "Truncated native byte span")
        start = self.pos
        self.pos += count
        return self.data[start:self.pos]

    def number(self, fmt):
        size = struct.calcsize("<" + fmt)
        return struct.unpack("<" + fmt, self.take(size))[0]

    def integer(self, maximum=1024):
        value = self.number("i")
        need(0 <= value <= maximum, "Native count/length outside its bound")
        return value

    def boolean(self):
        value = self.number("B")
        need(value in (0, 1), "Noncanonical native boolean")
        return bool(value)

    def real(self):
        value = self.number("f")
        need(math.isfinite(value), "Nonfinite native control value")
        return value

    def string(self, maximum=4096):
        length = self.number("Q")
        need(length <= maximum, "Oversized native string")
        value = self.take(length).decode("utf-8")
        need("\0" not in value, "Embedded NUL in native string")
        return value

    def done(self):
        need(self.pos == len(self.data), "Trailing native bytes")


def parameter_slider(data):
    c = Cursor(data)
    need(c.number("i") == 6, "Unexpected FloatSlider state revision")
    value = c.real()
    mod_min, mod_max, smooth, target = (c.real() for _ in range(4))
    smoothing = c.boolean()
    minimum, maximum = c.real(), c.real()
    mode, lfo = c.number("i"), c.boolean()
    c.done()
    need(0 <= value <= 1 and minimum == 0 and maximum == 1 and
         not smoothing and not lfo and smooth == 0, "Unexpected parameter modulation/range/smoothing")
    return {"value": value, "modulator_min": mod_min, "modulator_max": mod_max,
            "smooth": smooth, "smooth_target": target, "is_smoothing": smoothing,
            "minimum": minimum, "maximum": maximum, "mode": mode, "has_lfo": lfo}


def base_module(c, revision, sized):
    need(c.number("i") == revision and c.number("i") == 4, "Unexpected native module/base revision")
    pinned, x, y = c.boolean(), c.real(), c.real()
    size = [c.real(), c.real()] if sized else None
    count = c.integer(128)
    controls = {}
    for _ in range(count):
        name, raw = c.string(256), c.real()
        need(name not in controls, "Duplicate native control name")
        end = c.data.find(CONTROL_SEPARATOR, c.pos)
        need(end >= c.pos and end - c.pos <= 65536, "Unbounded or missing control separator")
        data = c.take(end - c.pos)
        need(c.take(len(CONTROL_SEPARATOR)) == CONTROL_SEPARATOR, "Wrong control separator")
        item = {"raw_value": raw, "state_sha256": digest(data), "state_bytes": len(data)}
        if name.startswith("paramid_"):
            item["parameter_slider"] = parameter_slider(data)
            need(abs(item["parameter_slider"]["value"] - raw) <= 1e-6,
                 "Native raw slider value differs from serialized restoration value")
        controls[name] = item
    need(c.integer(32) == 0, "Unexpected child module in fixed qualification graph")
    cables = []
    for _ in range(c.integer(64)):
        cables.append([c.string(1024) for _ in range(c.integer(64))])
    return {"revision": revision, "base_revision": 4, "pinned": pinned,
            "pinned_position": [x, y], "size": size, "controls": controls, "patch_cables": cables,
            "control_scope": "Parameter FloatSlider state decoded; other control payloads retained by hash without claiming interpretation."}


def component_from_juce(state):
    need(9 <= len(state) <= 1024 * 1024 and state[:4] == bytes.fromhex("56433221"),
         "Wrong JUCE VST3 state envelope")
    length = int.from_bytes(state[4:8], "little")
    need(length > 0 and length + 9 == len(state) and state[-1] == 0,
         "JUCE XML length/terminator differs")
    root = frozen.safe_xml(state[8:8 + length])
    need(root.tag == "VST3PluginState" and [child.tag for child in root] == ["IComponent"],
         "Unexpected VST3 state-section inventory")
    return frozen.decode_memory_block(root.findtext("IComponent"))


def decode_component(data, case):
    if case["case_id"].startswith("polyphoneme-"):
        return poly.decode_poly_component(data, case)
    family = "golden" if case["case_id"].startswith("golden-") else "freeze"
    if family == "golden":
        need(data[:4] == b"GR01", "Wrong Golden Receipt component state")
        offset, scale = 4, 16777216
    else:
        need(data[:8] == b"MHFZ\x01\0\0\0", "Wrong Freeze Socket component state")
        offset, scale = 8, 1000000
    need(len(data) == offset + 4 * len(case["parameters"]), "Frozen component state size differs")
    values = [n / scale for n in struct.unpack_from("<" + "I" * len(case["parameters"]), data, offset)]
    need(all(0 <= value <= 1 for value in values), "Invalid frozen component parameter value")
    wanted = [p["value"] for p in case["parameters"]]
    matches = all(abs(a - b) <= 1e-6 for a, b in zip(values, wanted))
    if case.get("state_setup"):
        need(matches, "Active-save component values differ from declared parameters")
    return {"component_magic": data[:4].decode("ascii"), "component_sha256": digest(data),
            "decoded_parameter_values": values, "configured_values_match": matches,
            "scope": "Embedded processor values are separate from native saved slider restoration; no Element stopped-outcome assumption."}


def decode_bsk(data, case):
    c = Cursor(data)
    need(c.string(16) == "bskfile" and c.number("i") == 427, "Unexpected pinned native .bsk header")
    screenshot = c.take(c.integer(1024 * 1024))
    if screenshot:
        need(len(screenshot) >= 24 and screenshot[:8] == b"\x89PNG\r\n\x1a\n" and
             screenshot[12:16] == b"IHDR", "Unexpected native project thumbnail")
        width, height = struct.unpack_from(">II", screenshot, 16)
        need(0 < width <= 4096 and 0 < height <= 4096, "Unbounded native thumbnail")
    layout = strict_json(c.string(1024 * 1024).encode("utf-8"))
    need(c.number("i") == 427 and c.integer(16) == 3, "Unexpected native root container")
    sections = c.take(len(c.data) - c.pos).split(MODULE_SEPARATOR)
    need(len(sections) == 4 and sections[-1] == struct.pack("<ii", 427, 0),
         "Ambiguous module delimiter or unexpected native UI container/trailing bytes")
    modules = {}
    wanted = {"mhac_output", "mhac_plugin", "mhac_keyboard" if case["plugin"]["type"] == "instrument" else "mhac_input"}
    for section in sections[:-1]:
        item = Cursor(section)
        name = item.string(256)
        need(name in wanted and name not in modules, "Unexpected or duplicate serialized native module")
        if name == "mhac_plugin":
            need(item.number("i") == 5 and item.boolean(), "Native VSTPlugin lacks loaded plugin state")
            vst = item.take(item.integer(1024 * 1024))
            need(item.integer(1024 * 1024) == 0, "Pinned JUCE VST3 program-state section must be empty")
            exposed = [item.integer(4096) for _ in range(item.integer(128))]
            need(len(set(exposed)) == len(exposed) and all(n < len(case["plugin"]["parameters"]) for n in exposed),
                 "Unexpected exposed parameter indices")
            embed, user_sized = item.boolean(), item.boolean()
            wanted_size = [item.real(), item.real()]
            module = base_module(item, 5, embed)
            preset = item.string(4096)
            item.done()
            need(not embed and not user_sized and preset == "", "Unexpected embedded editor or preset state")
            decoded = decode_component(component_from_juce(vst), case)
            sliders = {name[len("paramid_"):]: value["parameter_slider"]
                       for name, value in module["controls"].items() if name.startswith("paramid_")}
            configured = {p["id"]: p["value"] for p in case["parameters"]}
            need(set(sliders) == set(configured) and all(
                abs(sliders[key]["value"] - value) <= case["expected"].get("parameter_tolerance", 1e-6)
                for key, value in configured.items()), "Native parameter slider restoration state differs")
            module.update({"vst_state_sha256": digest(vst), "vst_state_size": len(vst),
                           "program_state_size": 0, "component": decoded,
                           "saved_parameter_sliders": sliders, "exposed_parameter_indices": exposed,
                           "embed_ui": embed, "embed_user_sized": user_sized, "embed_wanted_size": wanted_size})
        elif name == "mhac_keyboard":
            need(item.number("i") == 3, "Unexpected KeyboardDisplay revision")
            module = base_module(item, 3, True)
            module["octaves"], module["root_octave"] = item.number("i"), item.number("i")
            item.done()
        else:
            module = base_module(item, -1, False)
            item.done()
        modules[name] = module
    need(set(modules) == wanted, "Incomplete native serialized graph")
    return {"format": "Bespoke bskfile", "revision": 427, "sha256": digest(data),
            "byte_size": len(data), "git_blob": git_blob(data), "layout": layout,
            "thumbnail_bytes": len(screenshot), "thumbnail_sha256": digest(screenshot) if screenshot else None,
            "modules": modules,
            "scope": "Exact bounded three-module envelopes, VST3 component and native parameter-slider state decoded; other controls remain opaque hashes."}


def path(value, platform):
    return poly.ppath(value, platform)


def case_root(case, platform):
    value = path(case["native_session_path"], platform)
    need(value.name == "audition.bsk" and value.parent.name == case["case_id"],
         "Native project is not in its exact case directory")
    return value.parent


def member_for(base, root, scope, raw, platform, filename=None):
    value = path(raw, platform)
    directory = root.joinpath(*scope.split("/"))
    relative = value.relative_to(directory)
    need(relative.parts and ".." not in relative.parts, "Specimen escaped its phase/control")
    if filename is not None:
        need(relative.parts == (filename,), "Unexpected native specimen filename")
    return base + "/" + scope + "/" + "/".join(relative.parts)


def fixture(case, expected):
    need(set(case) == set(expected) | {"module_path", "native_session_path", "invocation_id"},
         "Runtime fixture has missing or undeclared fields")
    need(all(case.get(key) == value for key, value in expected.items()), "Runtime fixture differs")


def acquisition(case, expected, result, host, platform):
    root = case_root(case, platform)
    need(result.get("case_id") == expected["case_id"] and result.get("host") == "bespoke" and
         result.get("platform") == platform and result.get("promotion_authorized") is False and
         result.get("disposition") == expected["disposition"], "Case provenance/scope differs")
    for key in ("source_sha", "source_tree", "dependencies", "adapter_files",
                "adapter_source_sha256", "executable_sha256"):
        need(result["host_provenance"].get(key) == host.get(key), "Case build provenance differs: " + key)
    item = result["acquisition"]
    identity = item["identity"]
    need(item.get("status") == "PASS" and item.get("case_id") == expected["case_id"] and
         item.get("metadata_mode") == "live-github-api" and
         item.get("promotion_authorized") is False and item.get("disposition") == expected["disposition"],
         "Distribution acquisition lacks exact live/HOLD scope")
    need(identity.get("source_sha") == expected["source"]["sha"] and
         identity.get("source_tree") == expected["source"]["tree"] and
         identity.get("artifact_id") == expected["artifact"]["id"] and
         identity.get("run_id") == expected["artifact"]["run_id"] and
         identity.get("producer_status") == "completed" and identity.get("producer_conclusion") == "success" and
         identity.get("github_digest") == "sha256:" + expected["artifact"]["sha256"],
         "Acquisition source/producer/artifact differs")
    bundle = (root / "input" / "distribution").joinpath(*PurePosixPath(expected["bundle_path"]).parts)
    binary = bundle.joinpath(*PurePosixPath(expected["module_binary"]).parts)
    need(path(case["module_path"], platform) == bundle and path(item["module_path"], platform) == bundle and
         path(item["module_binary"], platform) == binary and
         item["payload"] == expected["payload"] and
         item["module_binary_sha256"] == expected["payload"][expected["module_binary"]],
         "Runtime module differs from the exact acquired payload")
    for name, wanted_path, wanted_hash in (
        ("outer_archive", root / "input" / "actions-artifact.zip", expected["artifact"]["sha256"]),
        ("inner_archive", (root / "input" / "outer").joinpath(*PurePosixPath(expected["artifact"]["inner_archive"]["path"]).parts),
         expected["artifact"]["inner_archive"]["sha256"]),
        ("moduleinfo", bundle / "Contents" / "Resources" / "moduleinfo.json",
         expected["payload"]["Contents/Resources/moduleinfo.json"])):
        need(path(item[name]["path"], platform) == wanted_path and item[name]["sha256"] == wanted_hash,
             "Acquisition file/path/hash differs: " + name)
    return root


def envelope(report, case, phase, nonces):
    need(type(report.get("schema_version")) is int and report["schema_version"] == 1 and
         report.get("host") == "bespoke" and report.get("host_source_sha") == HOST["source_sha"] and
         report.get("case_id") == case["case_id"] and report.get("phase") == phase,
         "Native report source/envelope differs")
    nonce = report.get("invocation_id")
    need(isinstance(nonce, str) and nonce == case.get("invocation_id") and
         str(uuid.UUID(nonce)) == nonce and nonce not in nonces, "Stale/repeated invocation nonce")
    nonces.add(nonce)
    need(report.get("qualification_kind") == "instrumented-application" and
         report.get("physical_audio_device") is False, "Native application scope differs")
    for name in ("discovery", "identity", "parameters", "processing", "state", "topology", "editor"):
        check = report["checks"][name]
        need(isinstance(check, dict) and check.get("status") in ("PASS", "FAIL", "BLOCKED", "SKIP"),
             "Missing native check: " + name)


def process_observation(item, phase, root, scope, host, platform, expected_exit=None):
    process = item["process"]
    need(type(process.get("pid")) is int and process["pid"] > 0 and
         finite(process.get("elapsed_seconds")) and 0 <= process["elapsed_seconds"] <= 7200 and
         type(process.get("timed_out")) is bool, "Invalid native process observation")
    command = process.get("command")
    directory = root.joinpath(*scope.split("/"))
    need(isinstance(command, list) and len(command) == 7 and command[1] == "--mhac-case" and
         command[3] == "--mhac-output" and command[5:] == ["--mhac-phase", phase] and
         path(command[0], platform) == path(host["executable"], platform) and
         path(command[2], platform) == directory / "case.json" and
         path(command[4], platform) == directory / "adapter.json" and
         path(item["isolation_root"], platform) == directory / "isolated",
         "Executable, case, output or isolated settings path differs")
    if expected_exit is not None:
        need(process["timed_out"] is False and type(process.get("returncode")) is int and
             process["returncode"] == expected_exit, "Native process crashed/timed out/exited unexpectedly")
    return {"pid": process["pid"], "returncode": process.get("returncode"),
            "timed_out": process["timed_out"], "elapsed_seconds": process["elapsed_seconds"],
            "isolation_root": item["isolation_root"], "command": command}


def graphics(report, host, platform):
    observed = report.get("startup_graphics")
    need(isinstance(observed, dict), "No actual early OpenGL observation")
    match = re.match(r"^(\d+)\.(\d+)", observed.get("opengl_version", ""))
    need(match and tuple(map(int, match.groups())) >= (3, 2), "Observed context does not satisfy Bespoke")
    result = {"observed": observed, "context_requirement_met": True}
    if platform == "windows-x64":
        provider = host["windows_software_opengl"]
        need(provider.get("status") == "PASS" and provider.get("name") == "mesa-wgl-softpipe" and
             provider.get("version") == "26.2.8" and
             provider.get("lock_sha256") == HOST["adapter_files"]["windows-opengl-lock.json"] and
             provider.get("source_sha256") == "58878dbad3a4bf7ec29639f5db8e2905631a52169729282a2f2614adf3cecbcf",
             "Software OpenGL source/lock receipt differs")
        need("Mesa 26.2.8" in observed["opengl_version"] and "softpipe" in observed.get("renderer", "").lower(),
             "Actual graphics context differs from locked softpipe")
        expected = {}
        for entry in host["runtime_libraries"]:
            dll = path(entry["path"], platform)
            need(dll.parent == path(host["executable"], platform).parent and
                 entry.get("role") == "windows-software-opengl" and
                 re.fullmatch("[0-9a-f]{64}", entry.get("sha256", "")) and dll.name.lower() not in expected,
                 "Runtime DLL receipt path/hash differs")
            expected[dll.name.lower()] = dll
        need(set(expected) == {"opengl32.dll", "libgallium_wgl.dll"}, "Wrong app-local graphics DLL inventory")
        actual = report.get("loaded_runtime_libraries")
        need(isinstance(actual, list) and len(actual) == 2 and
             {entry.get("name", "").lower() for entry in actual} == set(expected) and
             all(entry.get("loaded") is True and path(entry["path"], platform) == expected[entry["name"].lower()]
                 for entry in actual), "Actual loaded graphics libraries differ from exact adjacent DLLs")
        result["loaded_runtime_libraries"] = actual
        result["limit"] = "Archive audit binds observed loaded paths to source-build/hash receipts; it does not redistribute or independently reload DLL binaries."
    return result


def plugin(report, case, platform):
    actual = report["plugin"]
    need(all(actual.get(key) == case["plugin"][key] for key in ("name", "class_id", "controller_id", "type")),
         "Actual plugin class/controller/name/category differs")
    need(actual.get("input_channels") == case["channels"]["input"] and
         actual.get("output_channels") == case["channels"]["output"], "Actual plugin audio layout differs")
    bundle = path(case["module_path"], platform)
    binary = bundle.joinpath(*PurePosixPath(case["module_binary"]).parts)
    loaded = path(report["loaded_module_path"], platform)
    need(loaded in (bundle, binary) and report.get("loaded_path_kind") ==
         ("bundle" if loaded == bundle else "declared_binary") and
         path(report["declared_module_binary_path"], platform) == binary, "Actual loaded module path differs")
    return frozen.parameter_observation(actual["parameters"], case)


def layout_projection(layout, case):
    modules = layout.get("modules")
    need(isinstance(modules, list) and len(modules) == 3 and
         isinstance(layout.get("ui_modules"), list) and not layout["ui_modules"], "Unexpected serialized native module inventory")
    result = {}
    for value in modules:
        need(isinstance(value, dict) and isinstance(value.get("name"), str) and value["name"] not in result,
             "Invalid/duplicate native layout module")
        result[value["name"]] = {key: value.get(key, "") for key in ("name", "type", "target")}
    expected = {"mhac_output": {"name": "mhac_output", "type": "output", "target": ""},
                "mhac_plugin": {"name": "mhac_plugin", "type": "vstplugin", "target": "mhac_output"}}
    if case["plugin"]["type"] == "instrument":
        expected["mhac_keyboard"] = {"name": "mhac_keyboard", "type": "keyboarddisplay", "target": "mhac_plugin"}
    else:
        expected["mhac_input"] = {"name": "mhac_input", "type": "input", "target": "mhac_plugin"}
    need(result == expected, "Native serialized patch routing differs")
    plugin_layout = next(value for value in modules if value["name"] == "mhac_plugin")
    need(plugin_layout.get("parameterversion") == 1 and isinstance(plugin_layout.get("pluginId"), str) and
         plugin_layout["pluginId"], "Native VSTPlugin identity/parameter-ID layout absent")
    return result


def topology(reader, base, root, scope, phase, report, case, platform):
    graph = report["topology"]
    member = member_for(base, root, scope, report["native_layout_path"], platform, phase + "-native-layout.json")
    native = reader.json(member)
    projected = layout_projection(native, case)
    need(isinstance(graph.get("modules"), list) and len(graph["modules"]) == 3 and
         {item["name"]: item for item in graph["modules"]} == projected and
         graph.get("ui_serializable_module_count") == 0, "Observed native topology differs from serialized layout")
    inventory = graph.get("application_root_modules")
    need(isinstance(inventory, list) and 3 <= len(inventory) <= 128 and
         type(graph.get("application_root_module_count")) is int and
         graph["application_root_module_count"] == len(inventory) and
         all(isinstance(item, dict) and isinstance(item.get("name"), str) and
             isinstance(item.get("type"), str) and type(item.get("saveable")) is bool for item in inventory) and
         len({item["name"] for item in inventory}) == len(inventory) and
         {item["name"] for item in inventory if item["saveable"]} == set(projected),
         "Application-root inventory is incomplete or contaminated")
    return {"native_layout_member": member, "projection": projected, "reported": graph,
            "plugin_identifier": next(item["pluginId"] for item in native["modules"] if item["name"] == "mhac_plugin")}


def audio(reader, base, root, scope, phase, value, case, platform, setup=False):
    frames = case["block_size"] if setup else case["frame_count"]
    calls = 1 if setup else frames // case["block_size"]
    filename = phase + ("-state-setup.wav" if setup else "-audio.wav")
    member = member_for(base, root, scope, value["wav_path"], platform, filename)
    measured, samples = frozen.parse_float_wav(reader.read(member, 8 * 1024 * 1024))
    for key, expected in (("frames", frames), ("channels", 2), ("sample_rate", case["sample_rate"])):
        need(finite(value.get(key)) and value[key] == expected and measured[key] == expected,
             "Native/WAV dimension differs: " + key)
        if key != "sample_rate":
            need(type(value[key]) is int, "Native audio dimension is not integer")
    need(value.get("finite") is True and measured["finite"], "Native/WAV audio contains nonfinite data")
    for key in ("rms", "peak"):
        need(finite(value.get(key)) and math.isclose(value[key], measured[key], rel_tol=1e-9, abs_tol=1e-12),
             "Reported metric differs from independently parsed audio: " + key)
    need(type(value.get("native_process_calls")) is int and value["native_process_calls"] == calls and
         type(value.get("native_processed_frames")) is int and value["native_processed_frames"] == frames,
         "Actual completed processBlock callback/frame witness differs")
    measured.update({"member": member, "native_process_calls": calls, "native_processed_frames": frames})
    return measured, samples


def state_setup(reader, base, root, scope, phase, report, case, platform, refused=False):
    if not case.get("state_setup"):
        need("state_setup" not in report, "Undeclared setup processing in stopped-save case")
        return {"mode": "stopped-save", "declared_setup_callbacks": 0,
                "limit": "Source-bound stopped save precedes Render; campaign009 has no separately observed pre-save counter."}
    setup = report["state_setup"]
    order = list(frozen.ORDERS[phase])
    if refused:
        need(phase == "save", "Unexpected refused setup phase")
        order = order[:-1]  # RMS refusal occurs before the primary_render success marker.
    need(setup.get("mode") == "one_silent_processing_block" and setup.get("order") == order and
         setup.get("timing") == ("before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"),
         "Declared setup/state/render ordering differs")
    for key, wanted in (("native_process_calls_before", 0), ("native_process_calls_after", 1),
                        ("midi_event_count", 0), ("stimulus_parameter_event_count", 0),
                        ("native_input_midi_events_before", 0), ("native_input_midi_events_after", 0)):
        need(type(setup.get(key)) is int and setup[key] == wanted, "Actual setup counter differs: " + key)
    need(finite(setup.get("input_peak")) and setup["input_peak"] == 0, "Declared silent setup had nonzero input")
    observed = frozen.parameter_observation(setup["parameters_before"], case)
    need(observed["configured_values_match"], "Parameters differ before the first native callback")
    measured, _ = audio(reader, base, root, scope, phase, setup["audio"], case, platform, True)
    need(measured["rms"] == 0 and measured["peak"] == 0, "Declared no-MIDI silent setup output differs")
    return {"mode": setup["mode"], "order": setup["order"], "timing": setup["timing"],
            "parameters_before_any_callback": observed, "independently_measured_audio": measured,
            "actual_input_midi_before": 0, "actual_input_midi_after": 0}


def midi_routing(report, case):
    if case["plugin"]["type"] != "instrument":
        return {"scope": "Effect path has no native keyboard module; campaign009 has no primary plugin-input MIDI total or byte capture."}
    value = report["midi_routing"]
    need(value.get("source") == "mhac_keyboard" and value.get("destination") == "mhac_plugin" and
         type(value.get("receiver_count")) is int and value["receiver_count"] == 1 and
         value.get("physical_key_click_exercised") is False and
         value.get("keyboard_ui_enabled_during_render") is False and
         value.get("path") == "KeyboardDisplay inherited INoteSource::PlayNoteOutput(scheduled) -> NoteOutput -> native patch cable -> VSTPlugin",
         "Native keyboard note-cable observation differs")
    for key, count in (("fixture_note_events_dispatched", sum(event["type"] in ("note_on", "note_off") for event in case["stimuli"])),
                       ("fixture_cc_events_dispatched", sum(event["type"] == "cc" for event in case["stimuli"]))):
        need(type(value.get(key)) is int and value[key] == count, "Native note/CC dispatch count differs")
    return {"observed": value,
            "limit": "Native receiver identity and scheduled dispatch counts are observed. The complete primary plugin-input MIDI total/bytes, per-event ownership and physical key interaction are not independently witnessed; fixture dispatches are not the full native input stream."}


def editor(report, case):
    status = report["checks"]["editor"]["status"]
    need("editor" not in case["required_checks"] or status == "PASS", "Required editor gate is not PASS")
    witness = report.get("editor_witness")
    if witness is None:
        need(status == "BLOCKED" and report["checks"]["editor"].get("detail") ==
             "Editor did not become visible in real Bespoke VSTWindow", "Unexplained absent editor witness")
        return {"status": "BLOCKED", "wrapper_visible": False, "native_attachment_observed": False}
    need(type(witness.get("width")) is int and type(witness.get("height")) is int and
         0 < witness["width"] <= 8192 and 0 < witness["height"] <= 8192 and
         witness.get("closed_through_native_window") is True, "Native editor geometry/close witness differs")
    if witness.get("kind") == "plugin-custom":
        need(status == "BLOCKED" and report["checks"]["plugin_custom_editor"]["status"] == "BLOCKED" and
             witness.get("custom_wrapper_visible") is True and witness.get("native_attachment_observed") is False and
             witness.get("authored_control_interaction_observed") is False and
             witness.get("observation_scope") == "Bespoke VSTWindow and JUCE wrapper lifecycle only",
             "Visible custom wrapper was promoted to native attachment or authored interaction")
    else:
        need(witness.get("kind") == "host-generic" and
             report["checks"]["plugin_custom_editor"]["status"] == "SKIP" and status in ("PASS", "BLOCKED"),
             "Unexpected generic editor classification")
        if status == "PASS":
            values = [witness.get(key) for key in ("value_before", "value_changed", "value_restored")]
            need(witness.get("parameter_id") in {p["id"] for p in case["plugin"]["parameters"]} and
                 all(finite(value) and 0 <= value <= 1 for value in values) and
                 abs(values[1] - values[0]) > 1e-6 and abs(values[2] - values[0]) <= 1e-6,
                 "Generic control did not change and restore a known actual parameter")
    return {"status": status, "reported": witness,
            "ordering_basis": "Source-bound adapter opens editors only after core audio/state capture; no separate timestamp marker is claimed."}


def exists(reader, member):
    try:
        reader.archive.getinfo(reader.prefix + member)
        return True
    except KeyError:
        return False


def partial_audio(reader, base, root, scope, phase, report, platform):
    value = report.get("audio")
    if not isinstance(value, dict) or not isinstance(value.get("wav_path"), str):
        return None
    member = member_for(base, root, scope, value["wav_path"], platform, phase + "-audio.wav")
    measured, _ = frozen.parse_float_wav(reader.read(member, 8 * 1024 * 1024))
    return {"member": member, **measured, "qualification_credit": False}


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
    output["functional_observations_complete"] = True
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
           "functional_observations_complete": False, "failures": errors, "coverage": dict(SCOPE)}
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
            observed["audit_consistency_status"] = "PASS"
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
                out["functional_observations_complete"] = not errors and all_controls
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
    out["audit_consistency_status"] = "FAIL" if errors else "PASS"
    return out


def audit_bespoke_campaign9(archive, *, platform, infrastructure_sha, campaign_sequence=9,
                            prefix="", export_native_projects=False):
    reader = frozen.Members(archive, prefix)
    out = {"schema_version": 1, "audit_kind": "independent authenticated-artifact inspection",
           "scope": "Bespoke campaign009 only; module outcomes remain separate from evidence consistency",
           "target_infrastructure_sha": infrastructure_sha, "target_campaign_sequence": campaign_sequence,
           "platform": platform, "qualification_credit": False, "promotion_authorized": False,
           "cases": {}, "failures": [], "functional_observations_complete": False}
    failures, nonces = out["failures"], set()
    try:
        need(infrastructure_sha == TARGET and type(campaign_sequence) is int and campaign_sequence == 9 and
             platform in ("linux-x86_64", "windows-x64") and type(export_native_projects) is bool,
             "Unbound campaign/platform/export request")
        out["source_bound_helpers"] = helper_sources()
        infrastructure = reader.json("infrastructure.json")
        need(infrastructure.get("status") == "PASS" and infrastructure.get("infrastructure_sha") == TARGET,
             "Different actual implementation")
        host = reader.json("host-build.json")
        out["host"] = host_receipt(host, platform)
        campaign = reader.json("campaign/campaign.json")
        need(campaign.get("sequence") == 9 and campaign.get("host") == "bespoke" and
             campaign.get("platform") == platform and campaign.get("promotion_authorized") is False,
             "Actual campaign scope differs")
        out["reported_module_campaign_status"] = campaign.get("status")
        expected = dict(frozen.EXPECTED_CASES) if platform == "windows-x64" else {}
        extra = poly.EXPECTED_POLY[platform]
        expected[extra["case_id"]] = extra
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
