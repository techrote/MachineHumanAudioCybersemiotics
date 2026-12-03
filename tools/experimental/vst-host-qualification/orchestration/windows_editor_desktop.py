"""Bounded display-mode preflight for the disposable hosted Windows editor lane.

No registry persistence, elevation, new display drivers or physical desktop access.
The native adapter still independently verifies exact geometry and displayed pixels.
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sys
import time
import unittest

MIN_MODE = (1280, 900)
MIN_WORK = (1200, 850)


def fits(size, minimum):
    return all(a >= b for a, b in zip(size, minimum))


def choose_modes(modes, current):
    # Prefer small sufficient modes at the original depth and refresh.
    return sorted(
        (m for m in modes if fits(m[:2], MIN_MODE) and m[2] == current[2]),
        key=lambda m: (m[0] * m[1], m[3] != current[3], abs(m[3] - current[3]), m),
    )


class DevMode(C.Structure):
    # Display arm of DEVMODEW's 16-byte first union.
    _fields_ = [
        ("device", W.WCHAR * 32), ("spec", W.WORD), ("driver", W.WORD),
        ("size", W.WORD), ("extra", W.WORD), ("fields", W.DWORD),
        ("position", W.POINT), ("orientation", W.DWORD), ("fixed", W.DWORD),
        ("color", C.c_short), ("duplex", C.c_short), ("yres", C.c_short),
        ("tt", C.c_short), ("collate", C.c_short), ("form", W.WCHAR * 32),
        ("logpixels", W.WORD), ("bpp", W.DWORD), ("width", W.DWORD),
        ("height", W.DWORD), ("flags", W.DWORD), ("frequency", W.DWORD),
        ("icm_method", W.DWORD), ("icm_intent", W.DWORD), ("media", W.DWORD),
        ("dither", W.DWORD), ("reserved1", W.DWORD), ("reserved2", W.DWORD),
        ("panningwidth", W.DWORD), ("panningheight", W.DWORD),
    ]


def run(receipt):
    if sys.platform != "win32" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("Only the existing disposable GitHub-hosted Windows runner is eligible")
    if C.sizeof(DevMode) != 220:
        raise RuntimeError("Unexpected DEVMODEW layout")
    u = C.WinDLL("user32", use_last_error=True)
    u.SetProcessDpiAwarenessContext.argtypes = [W.HANDLE]
    u.SetProcessDpiAwarenessContext.restype = W.BOOL
    u.GetThreadDpiAwarenessContext.restype = W.HANDLE
    u.GetAwarenessFromDpiAwarenessContext.argtypes = [W.HANDLE]
    u.GetAwarenessFromDpiAwarenessContext.restype = C.c_int
    u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
    if u.GetAwarenessFromDpiAwarenessContext(u.GetThreadDpiAwarenessContext()) != 2:
        raise RuntimeError("Per-monitor DPI awareness unavailable")
    u.EnumDisplaySettingsW.argtypes = [W.LPCWSTR, W.DWORD, C.POINTER(DevMode)]
    u.EnumDisplaySettingsW.restype = W.BOOL
    u.ChangeDisplaySettingsW.argtypes = [C.POINTER(DevMode), W.DWORD]
    u.ChangeDisplaySettingsW.restype = W.LONG
    u.SystemParametersInfoW.argtypes = [W.UINT, W.UINT, C.c_void_p, W.UINT]
    u.SystemParametersInfoW.restype = W.BOOL

    def read_mode(index):
        d = DevMode()
        d.size = C.sizeof(d)
        return d if u.EnumDisplaySettingsW(None, index, C.byref(d)) else None

    def key(d):
        return (d.width, d.height, d.bpp, d.frequency)

    def measure():
        rc = W.RECT()
        if not u.SystemParametersInfoW(0x0030, 0, C.byref(rc), 0):
            raise RuntimeError("SPI_GETWORKAREA failed")
        return {"virtual": [u.GetSystemMetrics(i) for i in (76, 77, 78, 79)],
                "work": [rc.left, rc.top, rc.right, rc.bottom]}

    def sufficient(m):
        x, y, w, h = m["virtual"]
        l, t, r, b = m["work"]
        return fits((w, h), MIN_MODE) and fits((r-l, b-t), MIN_WORK) and (
            x <= l < r <= x+w and y <= t < b <= y+h)

    original = read_mode(0xFFFFFFFF)
    if original is None:
        raise RuntimeError("No current primary display mode")
    receipt["original_mode"] = key(original)
    receipt["before"] = measure()
    receipt["attempts"] = []
    if sufficient(receipt["before"]):
        receipt["after"] = receipt["before"]
        return
    modes = {}
    for i in range(512):
        d = read_mode(i)
        if d is None:
            break
        modes.setdefault(key(d), d)
    else:
        raise RuntimeError("Display enumeration exceeded bound")
    receipt["eligible_modes"] = choose_modes(modes, key(original))
    # Test advertised modes only, then apply temporarily (flags=0, never UPDATE_REGISTRY).
    # One successful change at most; if geometry is still inadequate, restore and block.
    for k in receipt["eligible_modes"]:
        d = modes[k]
        trial = {"mode": k, "test_result": int(u.ChangeDisplaySettingsW(C.byref(d), 2))}
        receipt["attempts"].append(trial)
        if trial["test_result"] != 0:
            continue
        trial["apply_result"] = int(u.ChangeDisplaySettingsW(C.byref(d), 0))
        if trial["apply_result"] != 0:
            continue
        try:
            for _ in range(20):
                receipt["after"] = measure()
                if sufficient(receipt["after"]):
                    receipt["temporary_mode"] = k
                    return
                time.sleep(0.25)
        except BaseException:
            receipt["restore_result"] = int(u.ChangeDisplaySettingsW(C.byref(original), 0))
            raise
        receipt["restore_result"] = int(u.ChangeDisplaySettingsW(C.byref(original), 0))
        raise RuntimeError("Mode applied but measured desktop/work area is insufficient")
    receipt["after"] = measure()
    raise RuntimeError("No sufficient supported temporary display mode")


class SelectionTests(unittest.TestCase):
    def test_reject_original_and_small(self):
        self.assertEqual(choose_modes([(1024,768,32,60),(1280,800,32,60)], (1024,768,32,60)), [])
    def test_prefer_small_matching_depth_and_refresh(self):
        modes = [(1920,1080,32,60),(1280,1024,32,75),(1280,1024,32,60),(1280,900,16,60)]
        self.assertEqual(choose_modes(modes,(1024,768,32,60)),
                         [(1280,1024,32,60),(1280,1024,32,75),(1920,1080,32,60)])
    def test_both_axes(self):
        self.assertFalse(fits((1920,800),MIN_MODE))
        self.assertFalse(fits((1024,1080),MIN_MODE))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(SelectionTests)).wasSuccessful() else 1
    if args.output is None:
        parser.error("--output is required")
    receipt = {"status": "BLOCKED", "stage": "windows-editor-desktop-preflight",
               "native_cases_executed": 0, "minimum_virtual": MIN_MODE,
               "minimum_work_area": MIN_WORK, "registry_persistence": False}
    try:
        run(receipt)
        receipt["status"] = "PASS"
    except Exception as exc:
        receipt["reason"] = str(exc)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt))
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
