#!/usr/bin/env python3
"""Build the native Element adapter against literal source and recursive pins."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from editor_trace import prepare as prepare_editor_trace

SOURCE_SHA = "b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac"
SOURCE_TREE = "43549483a09e5cd925e7aeeaeb6d2ad134c92164"
DEPS = {
    "juce": ("https://github.com/juce-framework/JUCE.git", "7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2"),
    "sol2": ("https://github.com/ThePhD/sol2.git", "c1f95a773c6f8f4fde8ca3efe872e7286afe4444"),
}
SUBMODULES = {
    "deps/clap-juce-extensions": "645ed2fd0949d36639e3d63333f26136df6df769",
    "deps/clap-juce-extensions/clap-libs/clap": "df8f16c69ba1c1a15fb105f0c5a2e5b9ac6be742",
    "deps/clap-juce-extensions/clap-libs/clap-helpers": "7b53a685e11465154b4ccba3065224dbcbf8a893",
}


def capture(*args: str | Path, cwd: Path | None = None) -> str:
    return subprocess.check_output([str(a) for a in args], cwd=cwd, text=True, timeout=300).strip()


def run(args: list[str | Path], log: Path, timeout: int = 2400) -> None:
    with log.open("a", encoding="utf-8") as output:
        output.write("\n$ " + " ".join(str(a) for a in args) + "\n")
        output.flush()
        result = subprocess.run([str(a) for a in args], stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}); inspect {log}")


def checkout(path: Path, url: str, sha: str, log: Path) -> dict[str, str]:
    if not (path / ".git").exists():
        path.mkdir(parents=True, exist_ok=True)
        run(["git", "init", str(path)], log)
        run(["git", "-C", path, "config", "core.autocrlf", "false"], log)
        run(["git", "-C", path, "remote", "add", "origin", url], log)
        run(["git", "-C", path, "fetch", "--depth=1", "origin", sha], log)
        run(["git", "-C", path, "checkout", "--detach", sha], log)
    run(["git", "-C", path, "config", "core.autocrlf", "false"], log)
    actual = capture("git", "-C", path, "rev-parse", "HEAD")
    if actual != sha or capture("git", "-C", path, "status", "--porcelain", "--untracked-files=all", "--ignored=matching"):
        raise RuntimeError(f"Dependency differs from clean pin: {path}")
    return {"url": url, "sha": actual, "tree": capture("git", "-C", path, "rev-parse", "HEAD^{tree}")}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 2))
    parser.add_argument("--dependency-root", type=Path)
    parser.add_argument("--build-stock-app", action="store_true", help="Also build pristine Element standalone for a separately labelled stock smoke")
    parser.add_argument("--trace-profile", choices=("editor", "preset-cache"), default="editor")
    args = parser.parse_args()
    if args.trace_profile == "preset-cache" and not sys.platform.startswith("linux"):
        parser.error("preset-cache profile is Linux-only")
    if not 1 <= args.jobs <= 32:
        parser.error("--jobs must be between 1 and 32")
    # JUCE bootstraps juceaide during configure with a nested cmake --build.
    # Bound that build as well as the main target's explicit --parallel setting.
    os.environ["CMAKE_BUILD_PARALLEL_LEVEL"] = str(args.jobs)
    source, build = args.source.resolve(), args.build.resolve()
    build.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    log = build / "mhac-element-build.log"
    receipt = {"schema_version": 1, "host": "element", "status": "FAIL", "build_log": str(log)}
    try:
        if capture("git", "-C", source, "rev-parse", "HEAD") != SOURCE_SHA:
            raise RuntimeError("Element source HEAD is not the literal approved pin")
        if capture("git", "-C", source, "rev-parse", "HEAD^{tree}") != SOURCE_TREE:
            raise RuntimeError("Element source tree does not match pin")
        if capture("git", "-C", source, "status", "--porcelain", "--untracked-files=all", "--ignored=matching"):
            raise RuntimeError("Element source has modified, untracked or ignored inputs; use a pristine checkout and out-of-tree build")
        run(["git", "-C", source, "-c", "core.autocrlf=false", "submodule", "update", "--init", "--recursive"], log, 600)
        dependencies = {}
        for path, sha in SUBMODULES.items():
            local = source / path
            actual = capture("git", "-C", local, "rev-parse", "HEAD")
            if actual != sha or capture("git", "-C", local, "status", "--porcelain", "--untracked-files=all", "--ignored=matching"):
                raise RuntimeError(f"Recursive dependency mismatch: {path}")
            dependencies[path] = {"sha": actual, "tree": capture("git", "-C", local, "rev-parse", "HEAD^{tree}")}
        dep_root = args.dependency_root.resolve() if args.dependency_root else build / "dependencies"
        for name, (url, sha) in DEPS.items():
            dependencies[name] = checkout(dep_root / name, url, sha, log)
        adapter = Path(__file__).resolve().parent
        juce_source = dep_root / "juce"
        trace_receipt = None
        # Observational copies only; stock builds still use pristine JUCE.
        if sys.platform.startswith("linux") or os.name == "nt":
            spec_name = "preset_cache_trace_spec.json" if args.trace_profile == "preset-cache" else "editor_trace_spec.json"
            diagnostic_copy = build / ("mhac-" + args.trace_profile + "-trace-juce")
            trace_receipt = prepare_editor_trace(juce_source, diagnostic_copy, adapter / spec_name)
            receipt["element_trace_profile"] = args.trace_profile
            juce_source = diagnostic_copy
            receipt["editor_trace_source"] = trace_receipt
        options = ["-DCMAKE_BUILD_TYPE=Release", "-DELEMENT_BUILD_TESTS=OFF", "-DELEMENT_BUILD_PLUGINS=OFF",
                   "-DELEMENT_ENABLE_ASIO=OFF", "-DELEMENT_ENABLE_UPDATER=OFF", "-DELEMENT_ENABLE_VST2=OFF",
                   "-DELEMENT_ENABLE_LTO=OFF", "-DCMAKE_DISABLE_FIND_PACKAGE_JUCE=TRUE",
                   "-DCMAKE_DISABLE_FIND_PACKAGE_sol2=TRUE",
                   f"-DFETCHCONTENT_SOURCE_DIR_JUCE={juce_source}",
                   f"-DFETCHCONTENT_SOURCE_DIR_SOL2={dep_root / 'sol2'}",
                   f"-DCMAKE_PROJECT_element_INCLUDE={adapter / 'inject.cmake'}",
                   f"-DMHAC_ELEMENT_ADAPTER_CMAKE={adapter / 'target.cmake'}"]
        run([args.cmake, "-S", source, "-B", build, "-G", "Ninja", *options], log)
        targets = ["mhac_element"]
        run([args.cmake, "--build", build, "--config", "Release", "--target", *targets, "--parallel", str(args.jobs)], log, 3600)
        filename = "mhac_element.exe" if os.name == "nt" else "mhac_element"
        matches = [p for p in build.rglob(filename) if p.is_file()]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one built adapter executable, found {len(matches)}")
        receipt.update(status="PASS", executable=str(matches[0].resolve()), executable_sha256=sha256(matches[0]),
                       source_sha=SOURCE_SHA, source_tree=SOURCE_TREE, dependencies=dependencies,
                       build_options=options, cmake=capture(args.cmake, "--version").splitlines()[0],
                       platform=platform.platform(), architecture=platform.machine(),
                       adapter_files={p.name: sha256(p) for p in sorted(adapter.iterdir()) if p.is_file()},
                       generated_overrides={str(p.relative_to(build)): sha256(p) for p in (build / "mhac-overrides").rglob("*") if p.is_file()},
                       stock_application_built=False)
        if args.build_stock_app:
            stock_build = build.parent / (build.name + "-stock")
            stock_options = [o for o in options if not o.startswith(("-DCMAKE_PROJECT_element_INCLUDE=", "-DMHAC_ELEMENT_ADAPTER_CMAKE=", "-DFETCHCONTENT_SOURCE_DIR_JUCE="))]
            stock_options.append(f"-DFETCHCONTENT_SOURCE_DIR_JUCE={dep_root / 'juce'}")
            run([args.cmake, "-S", source, "-B", stock_build, "-G", "Ninja", *stock_options], log)
            run([args.cmake, "--build", stock_build, "--config", "Release", "--target", "element_app", "--parallel", str(args.jobs)], log, 3600)
            app_name = "element.exe" if os.name == "nt" else "element"
            apps = [p for p in stock_build.rglob(app_name) if p.is_file()]
            receipt["stock_application_paths"] = [str(p.resolve()) for p in apps]
            receipt["stock_application_built"] = bool(apps)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        receipt["status"] = "FAIL"
        receipt["error"] = str(error)
        print(error, file=sys.stderr)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
