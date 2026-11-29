"""Verify the explicitly provisioned Windows Bespoke software graphics runtime."""
from __future__ import annotations

from pathlib import Path

from common import load_json, require, sha256, verify_architecture


ROOT = Path(__file__).resolve().parents[1]
VERSION_OVERRIDES = ("MESA_GL_VERSION_OVERRIDE", "MESA_GLES_VERSION_OVERRIDE",
                     "MESA_GLSL_VERSION_OVERRIDE", "MESA_EXTENSION_OVERRIDE", "MESA_GIT_SHA1_OVERRIDE")


def software_opengl_lock(policy):
    require(isinstance(policy, dict) and policy.get("required") is True,
            "required Windows software OpenGL policy missing")
    path = ROOT / policy.get("lock_file", "")
    require(path.resolve().is_relative_to(ROOT.resolve()) and not path.is_symlink() and
            sha256(path) == policy.get("lock_sha256"), "Windows software OpenGL lock changed")
    locked = load_json(path)
    require(locked.get("schema_version") == 1 and locked.get("name") == policy.get("name") and
            locked.get("version") == policy.get("version") and
            locked.get("source", {}).get("sha256") == policy.get("source_sha256") and
            locked.get("runtime_dlls") == ["opengl32.dll", "libgallium_wgl.dll"],
            "Windows software OpenGL dependency policy mismatch")
    return locked


def verify_runtime_libraries(receipt, executable, host_lock):
    declared = receipt.get("runtime_libraries", [])
    software = receipt.get("windows_software_opengl")
    required = receipt.get("host") == "bespoke" and receipt.get("platform") == "windows-x64"
    if not required:
        require(not declared and not software, "unexpected platform runtime library declaration")
        return []
    policy = host_lock.get("windows_software_opengl")
    locked = software_opengl_lock(policy)
    require(isinstance(software, dict) and software.get("status") == "PASS" and
            software.get("name") == locked["name"] and software.get("version") == locked["version"] and
            software.get("lock_sha256") == policy["lock_sha256"] and
            software.get("source_sha256") == policy["source_sha256"],
            "successful exact-source Windows software OpenGL receipt required")
    require(isinstance(declared, list) and len(declared) == len(locked["runtime_dlls"]) and
            all(isinstance(item, dict) for item in declared), "runtime DLL inventory missing or malformed")
    directory = Path(executable).resolve().parent
    observed_names = []
    for item in declared:
        path = Path(item.get("path", ""))
        name = path.name.lower()
        require(path.is_absolute() and not path.is_symlink() and path.resolve().parent == directory and
                name in locked["runtime_dlls"] and item.get("role") == "windows-software-opengl",
                "runtime DLL is not an exact declared adjacent library")
        require(sha256(path) == item.get("sha256"), "runtime DLL changed since source build")
        verify_architecture(path, "windows-x64")
        observed_names.append(name)
    require(sorted(observed_names) == sorted(locked["runtime_dlls"]), "runtime DLL inventory duplicates/substitutions")
    actual_names = sorted(path.name.lower() for path in directory.iterdir() if path.suffix.lower() == ".dll")
    require(actual_names == sorted(locked["runtime_dlls"]), "undeclared adjacent runtime DLL")
    return declared


def apply_runtime_environment(environment, receipt):
    if receipt.get("windows_software_opengl"):
        for key in VERSION_OVERRIDES:
            environment.pop(key, None)
        environment["GALLIUM_DRIVER"] = "softpipe"


def verify_loaded_runtime_libraries(report, receipt):
    """Use actual module handles observed by the native application, not echo."""
    expected = receipt.get("runtime_libraries", [])
    if not expected:
        require(not report.get("loaded_runtime_libraries"), "unqualified loaded runtime libraries")
        return None
    observed = report.get("loaded_runtime_libraries")
    require(isinstance(observed, list) and len(observed) == len(expected) and
            all(isinstance(item, dict) and isinstance(item.get("name"), str) and
                isinstance(item.get("path"), str) for item in observed),
            "actual loaded graphics DLL paths missing")
    expected_paths = {Path(item["path"]).name.lower(): Path(item["path"]).resolve() for item in expected}
    require(len(expected_paths) == len(expected), "ambiguous expected runtime DLL names")
    seen = set()
    for item in observed:
        name, path = item["name"].lower(), Path(item["path"])
        require(name in expected_paths and name not in seen and path.is_absolute() and not path.is_symlink() and
                path.resolve() == expected_paths[name], "actual graphics DLL is stale/system/substituted")
        seen.add(name)
    graphics = report.get("startup_graphics")
    require(isinstance(graphics, dict) and isinstance(graphics.get("renderer"), str) and
            "softpipe" in graphics["renderer"].lower() and
            "Mesa " + receipt["windows_software_opengl"]["version"] in graphics.get("opengl_version", ""),
            "actual graphics context does not identify the locked Mesa softpipe runtime")
    return {"status": "PASS", "loaded_runtime_libraries": observed, "graphics": graphics,
            "gallium_driver": "softpipe", "version_override_environment_allowed": False}
