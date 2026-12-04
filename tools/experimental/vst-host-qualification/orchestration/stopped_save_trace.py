"""Fail-closed receipt for the scoped zero-frame diagnostic (not native acceptance)."""
import math
import re


def verify_trace(log, requested):
    lines = [line.strip() for line in log.splitlines()]
    events = [line for line in lines if line.startswith(("MHAC_STOPPED_FLUSH_", "MHAC_STOPPED_SAVE_SCOPE_"))]
    if not requested:
        if events:
            raise ValueError("unexpected stopped-save diagnostic activity")
        return None
    if len(events) < 7 or events[0] != "MHAC_STOPPED_SAVE_SCOPE_BEGIN" or events[-1] != "MHAC_STOPPED_SAVE_SCOPE_END":
        raise ValueError("missing or incomplete stopped-save scope")
    params = []
    for line in events[1:]:
        if not line.startswith("MHAC_STOPPED_FLUSH_PARAM "):
            break
        match = re.fullmatch(r"MHAC_STOPPED_FLUSH_PARAM id=(\d+) value=(\S+) offset=0", line)
        if not match:
            raise ValueError("malformed stopped-save queue entry")
        param_id, value = int(match[1]), float(match[2])
        if not 0 <= param_id <= 0xffffffff or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("invalid stopped-save parameter")
        params.append({"id": param_id, "value": value})
    if not params or len({p["id"] for p in params}) != len(params):
        raise ValueError("empty or duplicate stopped-save queue")
    tail = events[1 + len(params):]
    if len(tail) != 5 or tail[1] != f"MHAC_STOPPED_FLUSH_CALL samples=0 inputs=0 outputs=0 events=0 queues={len(params)}" or tail[2] != "MHAC_STOPPED_FLUSH_RESULT 0":
        raise ValueError("zero-frame call missing, duplicated, or rejected")
    for prefix, line in (("MHAC_STOPPED_FLUSH_PRE ", tail[0]), ("MHAC_STOPPED_FLUSH_POST ", tail[3])):
        if not line.startswith(prefix) or not re.fullmatch(r"\d+\.[A-Za-z0-9+.]+", line[len(prefix):]):
            raise ValueError("missing or malformed JUCE state specimen")
    if tail[0].split(" ", 1)[1] == tail[3].split(" ", 1)[1]:
        raise ValueError("zero-frame call did not change serialized state")
    return {"scope": "one zero-frame parameter-only process call; not an audio callback",
            "parameters": params, "pre": tail[0].split(" ", 1)[1],
            "post": tail[3].split(" ", 1)[1], "result": 0}
