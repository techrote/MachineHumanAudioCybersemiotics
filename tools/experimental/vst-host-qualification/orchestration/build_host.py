"""Pin, fingerprint, cache-verify and build one genuine application adapter."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from common import QualificationError, bounded_process, canonical_hash, load_json, require, sha256, write_json
from run import ROOT, hash_adapter, verify_host_receipt
from runtime_libraries import software_opengl_lock
from trace_profile import SPECS, profile_for, require_profile


def capture(args, *, cwd=None, required=True, strip=True):
    try:
        completed = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, timeout=120, check=False)
        if required:
            require(completed.returncode == 0, f"command failed: {args[0]}: {completed.stdout[-2000:]}")
        return completed.stdout.strip() if strip else completed.stdout
    except FileNotFoundError:
        if required:
            raise
        return "unavailable"


def toolchain_identity():
    compiler = ["cl"] if os.name == "nt" else [os.environ.get("CXX", "c++"), "--version"]
    packages = capture(["dpkg-query", "-W", "-f=${binary:Package}=${Version}\n"], required=False) if sys.platform.startswith("linux") else "Windows image and MSVC identity recorded"
    return {"system": platform.platform(), "machine": platform.machine(), "python": sys.version,
            "runner_image": os.environ.get("ImageOS", "local"), "runner_image_version": os.environ.get("ImageVersion", "local"),
            "compiler": capture(compiler, required=False), "cmake": capture(["cmake", "--version"]),
            "ninja": capture(["ninja", "--version"]), "installed_packages_sha256": canonical_hash(packages),
            "installed_packages_text": packages, "installed_packages_hash_format": "canonical-json-string-utf8",
            "boost_version": os.environ.get("MHAC_BOOST_VERSION"), "boost_headers_sha256": os.environ.get("MHAC_BOOST_HEADERS_SHA256"),
            "compiler_environment": {key: os.environ.get(key) for key in (
                "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS", "CL", "_CL_", "LINK", "_LINK_", "INCLUDE", "LIB", "LIBPATH",
                "VCToolsVersion", "WindowsSDKVersion")}}


def diagnostic_profile(host, case_id):
    current = "windows-x64" if sys.platform == "win32" else "linux-x86_64" if sys.platform.startswith("linux") else "unsupported"
    return profile_for(host, case_id, current)


def profile_spec_hash(profile):
    return sha256(ROOT / "adapters" / "element" / SPECS[profile]) if profile in SPECS else None


def fingerprint(host, case_id=""):
    if host == "element" and os.name == "nt" and not os.environ.get("MHAC_BOOST_SOURCE_RECEIPT"):
        from windows_boost import prepare
        os.environ.update(prepare(ROOT.parents[2] / ".mhac-build-deps/boost-1.87.0",
                                  ROOT.parents[2] / ".mhac-build-deps/boost-source.json"))
    lock = load_json(ROOT / "HOST-LOCK.json")["hosts"][host]
    if host == "bespoke":
        software_opengl_lock(lock.get("windows_software_opengl"))
    build_helpers = {path.relative_to(ROOT / "orchestration").as_posix(): sha256(path)
                     for path in sorted((ROOT / "orchestration").rglob("*"))
                     if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}
    identity = {"schema_version": 1, "host": host, "host_lock": lock,
                "adapter_source_sha256": hash_adapter(host), "toolchain": toolchain_identity(),
                "build_helpers": build_helpers, "build_helpers_sha256": canonical_hash(build_helpers)}
    identity["element_trace_profile"] = diagnostic_profile(host, case_id)
    identity["trace_spec_sha256"] = profile_spec_hash(identity["element_trace_profile"])
    identity["cache_key"] = canonical_hash(identity)
    return identity


def preserve_corresponding_source(root, host, identity):
    """Keep source/build instructions alongside cached executables.

    The original host and recursive dependencies already live under root/source
    and root/build/dependencies. This captures the out-of-tree extension too.
    """
    capsule = root / "corresponding-source"
    capsule.mkdir(parents=True, exist_ok=True)
    for folder in (ROOT / "adapters" / host, ROOT / "orchestration"):
        target = capsule / ("adapter" if folder.parent.name == "adapters" else "orchestration")
        for source in folder.rglob("*"):
            if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
                destination = target / source.relative_to(folder)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
    for filename in ("HOST-LOCK.json", "CONTRACT.md"):
        shutil.copy2(ROOT / filename, capsule / filename)
    auxiliary = None
    if host == "element" and os.environ.get("MHAC_BOOST_SOURCE_RECEIPT"):
        boost = load_json(os.environ["MHAC_BOOST_SOURCE_RECEIPT"])
        archive = Path(boost["source_archive"])
        expected = identity["host_lock"]["source_archives"]["windows-x64"]["boost"]["sha256"]
        require(sha256(archive) == expected, "Boost source archive changed before cache preservation")
        target = capsule / archive.name
        if not target.exists() or sha256(target) != expected:
            shutil.copy2(archive, target)
        write_json(capsule / "boost-source-receipt.json", boost)
        auxiliary = {"source_archive": str(target), "sha256": expected}
    inventory = {"host_source": str(root / "source"), "host_recursive_dependencies": identity["host_lock"]["dependencies"],
                 "out_of_tree_adapter_and_build_scripts": str(capsule), "auxiliary_source_archive": auxiliary,
                 "infrastructure_commit": capture(["git", "-C", str(ROOT), "rev-parse", "HEAD"]),
                 "adapter_source_sha256": identity["adapter_source_sha256"],
                 "scope": "Corresponding build source retained with cache; no standalone binary delivery publication or MHAC plugin relicensing."}
    write_json(capsule / "SOURCE-INVENTORY.json", inventory)
    return inventory


def ensure_source(lock, source, log):
    if not source.exists():
        source.mkdir(parents=True)
        commands = [["git", "init", str(source)], ["git", "-C", str(source), "config", "core.autocrlf", "false"],
                    ["git", "-C", str(source), "remote", "add", "origin", lock["repository"]],
                    ["git", "-C", str(source), "fetch", "--depth=1", "origin", lock["sha"]],
                    ["git", "-C", str(source), "checkout", "--detach", lock["sha"]],
                    ["git", "-c", "core.autocrlf=false", "-C", str(source), "submodule", "update", "--init", "--recursive", "--depth=1"]]
        for index, command in enumerate(commands):
            result = bounded_process(command, cwd=source.parent, log_path=log.parent / f"checkout-{index}.log", timeout=600)
            require(result["returncode"] == 0 and not result["timed_out"], f"pinned host checkout failed: {command}")
    require(capture(["git", "-C", str(source), "rev-parse", "HEAD"]) == lock["sha"], "cached host HEAD differs from lock")
    require(capture(["git", "-C", str(source), "rev-parse", "HEAD^{tree}"]) == lock["tree"], "cached host tree differs from lock")


def verify_checkout(source, pin, *, expected_diff="", allowed_untracked=None):
    """Verify the actual build inputs, including files outside Git's index.

    A matching HEAD is insufficient for a CMake source glob. Include ignored
    files in this check because an ignored .cpp can still enter compilation.
    Builds are out of tree; Bespoke's two copied adapter files are explicit.
    """
    source = Path(source)
    require(source.is_dir(), f"cached corresponding source missing: {source}")
    require(capture(["git", "-C", str(source), "rev-parse", "HEAD"]) == pin["sha"], f"source HEAD differs from lock: {source}")
    require(capture(["git", "-C", str(source), "rev-parse", "HEAD^{tree}"]) == pin["tree"], f"source tree differs from lock: {source}")
    actual_diff = capture(["git", "-C", str(source), "diff", "--binary", "HEAD"], strip=False)
    require(actual_diff.replace("\r\n", "\n") == expected_diff.replace("\r\n", "\n"),
            f"source tracked changes differ from declared adapter patch: {source}")
    untracked = set(filter(None, capture(["git", "-C", str(source), "ls-files", "--others", "-z"], strip=False).split("\0")))
    allowed = allowed_untracked or {}
    require(untracked == set(allowed), f"undeclared or missing untracked source files: {source}: {sorted(untracked ^ set(allowed))}")
    for relative, expected_hash in allowed.items():
        require(sha256(source / relative) == expected_hash, f"copied adapter source differs: {relative}")
    return {"path": str(source), "sha": pin["sha"], "tree": pin["tree"],
            "tracked_diff_sha256": canonical_hash(actual_diff.replace("\r\n", "\n")),
            "untracked_payload": allowed}


def verify_source_state(root, host, lock):
    source = Path(root) / "source"
    patch, copies = "", {}
    if host == "bespoke":
        adapter = ROOT / "adapters" / host
        patch = (adapter / "upstream.patch").read_text(encoding="utf-8")
        copies = {"Source/" + name: sha256(adapter / name) for name in ("MHACQualification.h", "MHACQualification.cpp")}
    checked = {"host": verify_checkout(source, lock, expected_diff=patch, allowed_untracked=copies), "dependencies": {}}
    for name, pin in lock["dependencies"].items():
        directory = Path(root) / "build" / "dependencies" / name if host == "element" and name in {"juce", "sol2"} else source / name
        checked["dependencies"][name] = verify_checkout(directory, pin)
    return checked


def normalize_dependencies(actual, expected):
    require(isinstance(actual, dict) and set(actual) == set(expected), "build dependency set differs from lock")
    for name, pin in expected.items():
        found = actual[name]
        if isinstance(found, str):
            require(found == pin["sha"], f"dependency SHA mismatch: {name}")
        else:
            require(found.get("sha") == pin["sha"], f"dependency SHA mismatch: {name}")
            if "tree" in found:
                require(found["tree"] == pin["tree"], f"dependency tree mismatch: {name}")
    return expected


def build(host, root, output, jobs=3, case_id=""):
    root, output = Path(root).resolve(), Path(output).resolve()
    root.mkdir(parents=True, exist_ok=True)
    identity = fingerprint(host, case_id)
    write_json(output.parent / "host-fingerprint.json", identity)
    receipt_path = root / "host-build.json"
    if receipt_path.exists():
        cached = load_json(receipt_path)
        if cached.get("cache_key") == identity["cache_key"]:
            verify_host_receipt(cached, host)
            require_profile(cached, identity["element_trace_profile"], identity["trace_spec_sha256"])
            cached["source_checkout_verification"] = verify_source_state(root, host, identity["host_lock"])
            cached["cache_reused"] = True
            cached["corresponding_source"] = preserve_corresponding_source(root, host, identity)
            write_json(output, cached)
            return cached
    source, build_dir = root / "source", root / "build"
    lock = identity["host_lock"]
    ensure_source(lock, source, root / "checkout.log")
    raw_path = root / "adapter-build.json"
    command = [sys.executable, str(ROOT / lock["build_script"]), "--source", str(source), "--build", str(build_dir),
               "--output", str(raw_path), "--jobs", str(jobs)]
    if host == "element":
        command.extend(("--trace-profile", identity["element_trace_profile"]))
    if host == "bespoke" and os.name == "nt":
        command.append("--windows-software-opengl")
    result = bounded_process(command, cwd=ROOT, log_path=output.parent / "host-build.log", timeout=7200)
    require(raw_path.is_file(), "adapter build produced no receipt")
    raw = load_json(raw_path)
    write_json(output.parent / "adapter-build-receipt.json", raw)
    for log_candidate in (raw.get("build_log"), str(build_dir / "mhac-element-build.log")):
        if log_candidate and Path(log_candidate).is_file():
            shutil.copyfile(log_candidate, output.parent / "host-compiler.log")
            break
    if result["returncode"] or result["timed_out"] or raw.get("status") != "PASS":
        failure = {"schema_version": 1, "host": host, "status": "FAIL", "reason": raw.get("error", raw.get("reason", "host build failed")),
                   "process": result, "raw_adapter_receipt": raw, "cache_key": identity["cache_key"], "toolchain": identity["toolchain"]}
        write_json(output, failure)
        return failure
    if host == "bespoke":
        raw["element_trace_profile"] = "none"
    require_profile(raw, identity["element_trace_profile"], identity["trace_spec_sha256"])
    require(raw.get("source_sha") == lock["sha"] and raw.get("source_tree") == lock["tree"], "adapter build source receipt mismatch")
    for name, pin in lock["dependencies"].items():
        if (source / name).is_dir():
            require(capture(["git", "-C", str(source / name), "rev-parse", "HEAD^{tree}"]) == pin["tree"], f"dependency tree differs from lock: {name}")
    executable = Path(raw["executable"]).resolve()
    source_verification = verify_source_state(root, host, lock)
    receipt = {**raw, "dependencies": normalize_dependencies(raw["dependencies"], lock["dependencies"]),
               "platform": "windows-x64" if os.name == "nt" else "linux-x86_64",
               "toolchain": identity["toolchain"], "cache_key": identity["cache_key"],
               "adapter_source_sha256": identity["adapter_source_sha256"], "cache_reused": False,
               "executable": str(executable), "executable_sha256": sha256(executable),
               "build_process": result, "qualification_kind": "instrumented-application",
               "source_checkout_verification": source_verification,
               "host_binary_delivery_artifact_published": False, "local_build_tree_contains_host_binaries": True,
               "actions_cache_publication_allowed": lock["actions_cache_policy"]["publication_allowed"],
               "actions_cache_policy": lock["actions_cache_policy"],
               "corresponding_source": preserve_corresponding_source(root, host, identity)}
    verify_host_receipt(receipt, host)
    write_json(receipt_path, receipt)
    write_json(output, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, choices=("element", "bespoke"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--fingerprint-only", action="store_true")
    parser.add_argument("--case-id", default="")
    args = parser.parse_args()
    try:
        if args.fingerprint_only:
            identity = fingerprint(args.host, args.case_id)
            write_json(args.output, identity)
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                    stream.write(f"cache_key={identity['cache_key']}\n")
            print(identity["cache_key"])
            return 0
        require(args.root is not None, "--root is required to build")
        result = build(args.host, args.root, args.output, args.jobs, args.case_id)
        return 0 if result["status"] == "PASS" else 1
    except (QualificationError, OSError, ValueError, subprocess.SubprocessError) as exc:
        write_json(args.output, {"status": "FAIL", "host": args.host, "reason": str(exc)})
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
