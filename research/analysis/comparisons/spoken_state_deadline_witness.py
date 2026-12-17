#!/usr/bin/env python3
"""Fixed-lag machine control; the matched window is diagnostic, not protocol."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import spoken_state_clock as clock

LAG, WINDOW = F(1250), F(2000)


def witness(bundle):
    fixture = Path(__file__).resolve().with_name("spoken_state_fixture.py")
    clock.require(sha256(fixture.read_bytes()).hexdigest() == clock.PIN, "wrong fixture source")
    manifest = bundle / "manifest.json"
    raw = manifest.read_bytes()
    subprocess.run([sys.executable, str(fixture), str(bundle), "--verify"],
                   check=True, stdout=sys.stderr)
    clock.require(raw == manifest.read_bytes(), "manifest changed during verification")
    data = json.loads(raw)
    clock.require(data["deadline_ms"] == clock.LIMIT == 5000, "unexpected primary deadline")
    counts = {d: {"trials": 0, "primary_timely": 0, "diagnostic_timely": 0}
              for d in (250, 1250)}
    rows = []
    for index, trial in enumerate(data["trials"]):
        clip = data["clips"][trial["clip"]]
        delay = trial["delay_ms"]
        clock.require(delay in counts and clip["delay_ms"] == delay, "unexpected delay")
        _, end = clock.times(clip)
        response = end + LAG
        primary = clock.replay(clip, (response, "inspect"))
        clock.require(primary["rt_from_source_end_ms_exact"] == str(LAG), "response lag changed")
        diagnostic_deadline = end + WINDOW
        diagnostic_timely = end <= response <= diagnostic_deadline
        group = counts[delay]
        group["trials"] += 1
        group["primary_timely"] += primary["status"] == "timely"
        group["diagnostic_timely"] += diagnostic_timely
        rows.append(dict(trial_index=index, clip=trial["clip"], delay_ms=delay,
                         padded_end_ms_exact=str(end), response_ms_exact=str(response),
                         primary_status=primary["status"],
                         diagnostic_deadline_ms_exact=str(diagnostic_deadline),
                         diagnostic_timely=diagnostic_timely))
    clock.require(all(g["trials"] == 16 for g in counts.values()), "unexpected trial counts")
    expected = counts == {
        250: {"trials": 16, "primary_timely": 16, "diagnostic_timely": 16},
        1250: {"trials": 16, "primary_timely": 0, "diagnostic_timely": 16},
    }
    return dict(mode="virtual_machine_only", manifest_sha256=sha256(raw).hexdigest(),
                primary_deadline_ms_exact=str(clock.LIMIT), response_lag_from_padded_end_ms_exact=str(LAG),
                diagnostic_budget_ms_exact=str(WINDOW), expected_witness_observed=expected,
                counts_by_delay_ms=counts, trials=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    result = witness(args.bundle.resolve())
    print(json.dumps(result, sort_keys=True))
    return 0 if result["expected_witness_observed"] else 1


if __name__ == "__main__":
    sys.exit(main())
