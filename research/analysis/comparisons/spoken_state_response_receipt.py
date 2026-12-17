#!/usr/bin/env python3
"""Validate a neutral spoken-state capture; never read truth or score a listener.

  python3 spoken_state_response_receipt.py OPERATOR_DIR --describe
  python3 spoken_state_response_receipt.py OPERATOR_DIR CAPTURE.json > receipt.json

--describe emits the binding metadata and ordered tokens (not a completed
capture). Supply rows with token, trigger_us, close_us and event. All times are
integer microseconds. Trigger
and close are relative to a session-local monotonic origin; event.at_us is
relative to that row's trigger. Event is null for no event, otherwise
{"kind":"forward"|"inspect"|"abstain"|"invalid_input","at_us":1234}.
Capture the first input only, never include raw keys or participant metadata.
Use a window extending beyond 5,000,000 us if late inputs are to be observed.
5,000,000 us is inclusive; later events remain intact for the clock adapter.
This checks byte bindings and capture shape, not stimulus authenticity,
device delivery, timestamp accuracy, consent, or the origin of a capture.
Verify the prepared packet separately with spoken_state_blind_packet.py.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

COUNT = 32
DEADLINE_US = 5_000_000
MAX_WINDOW_US = 60_000_000  # Capture-format limit, not a protocol deadline.
MAX_SESSION_US = 86_400_000_000
KINDS = ("forward", "inspect", "abstain", "invalid_input")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def load(raw):
    def unique(pairs):
        data = {}
        for key, value in pairs:
            require(key not in data, "duplicate JSON key")
            data[key] = value
        return data
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def fields(obj, *names):
    return type(obj) is dict and obj.keys() == set(names)


def read(path, limit):
    require(path.is_file() and not path.is_symlink(), "expected regular file")
    with path.open("rb") as source:
        data = source.read(limit + 1)
    require(len(data) <= limit, "file too large")
    return data


def describe(operator):
    require(operator.is_dir() and not operator.is_symlink(), "invalid operator directory")
    raw = read(operator / "order.json", 8192)
    order = load(raw)
    require(type(order) is list and len(order) == COUNT, "expected 32 positions")
    names, tokens = {"order.json"}, []
    for row in order:
        require(fields(row, "token", "file"), "invalid order fields")
        token, name = row["token"], row["file"]
        require(type(token) is str and re.fullmatch("[0-9a-f]{32}", token)
                and name == token + ".wav" and name not in names, "invalid order entry")
        tokens.append(token)
        names.add(name)
    require({p.name for p in operator.iterdir()} == names, "operator inventory mismatch")
    order_sha = sha256(raw).hexdigest()
    clip_hashes = [sha256(read(operator / (token + ".wav"), 1 << 20)).hexdigest()
                   for token in tokens]
    digest = sha256(encoded([order_sha, clip_hashes])).hexdigest()
    return dict(schema="spoken-state-response-capture-v1", order_sha256=order_sha,
                packet_sha256=digest, deadline_us=DEADLINE_US,
                rows=[dict(token=t, trigger_us=None, close_us=None, event=None)
                      for t in tokens])


def valid_time(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def admit(expected, raw):
    cap = load(raw)
    require(fields(cap, *expected), "invalid capture fields")
    for key in expected.keys() - {"rows"}:
        require(type(cap[key]) is type(expected[key]) and cap[key] == expected[key],
                "capture metadata mismatch")
    rows = cap["rows"]
    require(type(rows) is list and len(rows) == COUNT, "expected 32 capture rows")
    prev_close = -1
    for index, (row, position) in enumerate(zip(rows, expected["rows"]), 1):
        require(fields(row, *position) and row["token"] == position["token"],
                f"row {index}: wrong fields or token")
        trigger, close = row["trigger_us"], row["close_us"]
        require(valid_time(trigger, MAX_SESSION_US) and valid_time(close, MAX_SESSION_US),
                f"row {index}: invalid trigger or close")
        require(trigger > prev_close and DEADLINE_US <= close - trigger <= MAX_WINDOW_US,
                f"row {index}: nonmonotonic trigger or invalid capture window")
        prev_close = close
        event = row["event"]
        if event is None:
            continue
        require(fields(event, "kind", "at_us") and event["kind"] in KINDS
                and valid_time(event["at_us"], close - trigger),
                f"row {index}: invalid event or event outside capture window")
    return dict(schema="spoken-state-response-receipt-v1",
                capture_sha256=sha256(raw).hexdigest(), capture=cap)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("operator", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--describe", action="store_true")
    mode.add_argument("capture", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        description = describe(args.operator)
        output = (description if args.describe else
                  admit(description, read(args.capture, 32768)))
    except (ValueError, OSError, RecursionError) as error:
        parser.exit(1, f"REFUSED: {error}\n")
    sys.stdout.buffer.write(encoded(output))


if __name__ == "__main__":
    main()
