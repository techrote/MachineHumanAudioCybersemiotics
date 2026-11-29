#!/usr/bin/env python3
"""Reproduce the pinned SDK's shared MAIN_DEPENDENCY collision without building VSTGUI."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PIN = "de6e54eeaaab35b7145f5c32c279b5e892146e04"
HERE = Path(__file__).resolve().parent
TARGETS = ("MHACLogos", "MHACArticulum")
SHARED = ("LICENSE.txt", "SDK-LOCK.txt")
# Isolate the exact helper from its unrelated SDK configuration includes.
PATTERN = (r"(?ms)^function\(smtg_target_add_plugin_resource target input_file\)"
           r".*?^endfunction\(smtg_target_add_plugin_resource\)")
CMAKELISTS = r"""
cmake_minimum_required(VERSION 3.25)
project(SharedResourceRepro LANGUAGES CXX)
set(SMTG_LINUX TRUE)
include(helper.cmake)
include(SharedResources.cmake)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/dummy.cpp" "int dummy(){return 0;}\n")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/LICENSE.txt" "shared licence fixture\n")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/SDK-LOCK.txt" "shared pin fixture\n")
foreach(target IN ITEMS ${ORDER})
  add_library(${target} MODULE "${CMAKE_CURRENT_BINARY_DIR}/dummy.cpp")
  set(path "${CMAKE_CURRENT_BINARY_DIR}/${target}.vst3")
  set_target_properties(${target} PROPERTIES SMTG_PLUGIN_PACKAGE_PATH "${path}"
    SMTG_PLUGIN_PACKAGE_RESOURCES Contents/Resources)
  file(MAKE_DIRECTORY "${path}/Contents/Resources")
  file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/${target}.uidesc" "unique fixture\n")
  if(FIXED)
    mhac_target_add_shared_resources(${target}
      "${CMAKE_CURRENT_BINARY_DIR}/LICENSE.txt"
      "${CMAKE_CURRENT_BINARY_DIR}/SDK-LOCK.txt")
    smtg_target_add_plugin_resource(${target} "${CMAKE_CURRENT_BINARY_DIR}/${target}.uidesc")
  else()
    foreach(name IN ITEMS LICENSE.txt SDK-LOCK.txt "${target}.uidesc")
      smtg_target_add_plugin_resource(${target} "${CMAKE_CURRENT_BINARY_DIR}/${name}")
    endforeach()
  endif()
endforeach()
"""

def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def resources(build, target):
    return build / (target + ".vst3") / "Contents/Resources"

def count_and_verify(build, target):
    present = 0
    for name in (*SHARED, target + ".uidesc"):
        file = resources(build, target) / name
        if file.exists():
            check(file.read_bytes() == (build / name).read_bytes(),
                  f"resource mismatch {file}")
            present += 1
    return present

def campaign(root, gen, reverse, fixed, single=False):
    label = f"{gen}-{reverse}-{fixed}-{single}".replace(" ", "-")
    build = root / label
    order = TARGETS[::-1] if reverse else TARGETS
    run("cmake", "-S", root, "-B", build, "-G", gen, "-DORDER=" + ";".join(order),
        "-DFIXED=" + ("ON" if fixed else "OFF"))
    selected = (TARGETS[1],) if single else TARGETS
    print(run("cmake", "--build", build, "--target", *selected, "--parallel", "2"))
    counts = tuple(count_and_verify(build, target) for target in TARGETS)
    wanted = (0, 3) if fixed and single else (3, 3) if fixed else (
        (2, 1) if single else (1, 3) if reverse else (3, 1))
    check(counts == wanted, f"{label}: {counts} != {wanted}")
    if fixed and single:
        dest = resources(build, TARGETS[1])
        (dest / SHARED[0]).unlink()
        run("cmake", "--build", build, "--target", TARGETS[1], "--parallel", "2")
        check((dest / SHARED[0]).read_bytes() == (build / SHARED[0]).read_bytes(),
              "deleted resource not recovered")
        with (build / SHARED[1]).open("ab") as file:
            file.write(b"changed fixture\n")
        run("cmake", "--build", build, "--target", TARGETS[1], "--parallel", "2")
        check((dest / SHARED[1]).read_bytes() == (build / SHARED[1]).read_bytes(),
              "changed resource not refreshed")
    if not fixed and not reverse and not single:
        graph = (build / "CMakeFiles/MHACArticulum.dir/build.make"
                 if gen == "Unix Makefiles" else build / "build.ninja")
        if gen == "Unix Makefiles":
            edges = [line for line in graph.read_text().splitlines()
                     if line.startswith("CMakeFiles/MHACArticulum.dir/depend:")]
        else:
            edges = [line for line in graph.read_text().splitlines()
                     if line.startswith("build cmake_object_order_depends_target_MHACArticulum:")]
        check(bool(edges), "ARTICULUM dependency graph absent")
        for name in SHARED:
            wrong = f"MHACLogos.vst3/Contents/Resources/{name}"
            right = f"MHACArticulum.vst3/Contents/Resources/{name}"
            check(any(wrong in line for line in edges), "missing wrong-destination witness")
            check(not any(right in line for line in edges), "unexpected correct destination")
        print("WRONG_DESTINATION_EDGES", *edges, sep="\n")
    print("RESOURCE_CASE_PASS", label, counts)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sdk", type=Path)
    args = parser.parse_args()
    cmake_dir = args.sdk.resolve() / "cmake"
    check(run("git", "-C", cmake_dir, "rev-parse", "HEAD").strip() == PIN,
          "SDK CMake submodule must be the approved pin")
    helper = (cmake_dir / "modules/SMTG_AddSMTGLibrary.cmake").read_text(encoding="utf-8")
    match = re.search(PATTERN, helper)
    check(match is not None, "pinned helper not found")
    with tempfile.TemporaryDirectory(prefix="mhac-resource-repro-") as tmp:
        root = Path(tmp)
        (root / "helper.cmake").write_text(match.group(0) + "\n", encoding="utf-8")
        (root / "CMakeLists.txt").write_text(CMAKELISTS, encoding="utf-8")
        shutil.copy2(HERE / "SharedResources.cmake", root)
        for gen in ("Unix Makefiles", "Ninja"):
            if gen == "Ninja" and not shutil.which("ninja"):
                print("SKIP Ninja: unavailable")
                continue
            for reverse, fixed in ((False, False), (True, False), (False, True), (True, True)):
                campaign(root, gen, reverse, fixed)
            campaign(root, gen, False, False, single=True)
            campaign(root, gen, False, True, single=True)
    print("SHARED_RESOURCE_CAUSAL_REPRO_PASS")

if __name__ == "__main__":
    main()
