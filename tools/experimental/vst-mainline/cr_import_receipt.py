"""Fail-closed release admission for the actual SDK preset import transcript."""
import math
import re
from pathlib import PurePosixPath


def require_import_receipt(log, expected):
    names = {PurePosixPath(n).name for n in expected}
    if len(names) != 8 or "SDK_CR_IMPORT_FAIL" in log:
        raise ValueError("canonical import inventory or failed native probe")
    seen = set()
    for line in log.splitlines():
        if "SDK_CR_IMPORT_PASS" not in line:
            continue
        m = re.fullmatch(r"SDK_CR_IMPORT_PASS file=(.+?\.vstpreset) component=12 controller=8 negative=2 stereo_frames=1024 delta=([^\s]+)", line.strip())
        if m is None:
            raise ValueError("malformed import witness")
        name, value = m.groups()
        delta = float(value)
        if name not in names or name in seen or not math.isfinite(delta) or not 0 <= delta <= 1e-6:
            raise ValueError("invalid or duplicated native import witness")
        seen.add(name)
    if seen != names:
        raise ValueError("missing native import witness")
