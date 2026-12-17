#!/usr/bin/env python3
"""Private synthetic capture reviewer adapter. Output contains unblinded truth."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import spoken_state_blind_packet as packet
import spoken_state_clock as clock
import spoken_state_deadline_witness as witness
import spoken_state_response_receipt as receipt


def join(bundle, secret, operator, reviewer, capture, admitted, trusted_receipt_sha):
    """trusted_receipt_sha must be recorded independently at receipt handoff."""
    packet.require(receipt.DEADLINE_US == 1000 * clock.LIMIT == 5_000_000
                   and witness.WINDOW == 2000, "protocol constants mismatch")
    base = operator.resolve()
    private = (bundle, secret, reviewer, capture, admitted)
    packet.require(all(not p.resolve().is_relative_to(base) for p in private)
                   and len({p.resolve() for p in private}) == len(private),
                   "private inputs must be distinct and outside operator directory")
    files, key = packet.prepare(bundle, receipt.read(secret, 32))
    packet.verify(operator, reviewer, files, key)
    key = receipt.load(key)
    manifest_raw = receipt.read(bundle / "manifest.json", 1 << 20)
    packet.require(sha256(manifest_raw).hexdigest() == key["manifest_sha256"],
                   "manifest changed")
    manifest = receipt.load(manifest_raw)
    packet.require(manifest["deadline_ms"] == clock.LIMIT, "fixture deadline mismatch")
    order_raw = files["order.json"]
    order_sha = sha256(order_raw).hexdigest()
    packet.require(order_sha == key["order_sha256"], "reviewer order mismatch")
    order = receipt.load(order_raw)
    hashes = [sha256(files[p["file"]]).hexdigest() for p in order]
    expected = dict(schema="spoken-state-response-capture-v1", order_sha256=order_sha,
                    packet_sha256=sha256(receipt.encoded([order_sha, hashes])).hexdigest(),
                    deadline_us=receipt.DEADLINE_US,
                    rows=[dict(token=p["token"], trigger_us=None, close_us=None, event=None)
                          for p in order])
    regenerated = receipt.admit(expected, receipt.read(capture, 32768))
    received = receipt.read(admitted, 32768)
    packet.require(received == receipt.encoded(regenerated), "receipt bytes mismatch")
    packet.require(sha256(received).hexdigest() == trusted_receipt_sha, "receipt custody digest mismatch")
    by_token = {r["token"]: r for r in key["rows"]}
    packet.require(len(by_token) == len(order) == 32
                   and set(by_token) == {p["token"] for p in order}
                   and {r["primary_index"] for r in by_token.values()} == set(range(32)),
                   "reviewer positions mismatch")
    rows = []
    for position, row in enumerate(regenerated["capture"]["rows"], start=1):
        k = by_token[row["token"]]
        trial = manifest["trials"][k["primary_index"]]
        clip = manifest["clips"][trial["clip"]]
        packet.require(k["trial"] == trial and k["pcm_sha256"] == clip["pcm_sha256"],
                       "reviewer trial/PCM mismatch")
        event = row["event"]
        kind = event["kind"] if event else None
        rt = F(event["at_us"], 1000) if event else None
        _, end = clock.times(clip)
        packet.require(0 < end < clock.LIMIT, "nominal source bounds mismatch")
        # Clock replay is hypothetical: return only nominal classification, not
        # its wav_start/source events, and never use delivered=False for unknown.
        decision = kind in {"forward", "inspect", "abstain"}
        nominal = clock.replay(clip, (rt, kind))["status"] if decision else None
        primary = ("no_event" if not event else "invalid_input" if not decision else nominal)
        correct = (kind == k["expected_action"]) if primary == "timely" and kind != "abstain" else None
        rows.append(dict(position=position, token=row["token"], primary_index=k["primary_index"],
                         delivery="unknown", event_kind=kind, primary_status=primary,
                         observed_through_ms_exact=str(F(row["close_us"]-row["trigger_us"],1000)),
                         within_trigger_deadline=None if rt is None else rt <= clock.LIMIT,
                         trigger_rt_ms_exact=None if rt is None else str(rt),
                         scheduled_padded_end_ms_exact=str(end),
                         scheduled_end_lag_ms_exact=None if rt is None else str(rt-end),
                         diagnostic_timely=None if not decision else end <= rt <= end + witness.WINDOW,
                         expected_action=k["expected_action"], timely_decision_matches=correct))
    return dict(schema="private-spoken-state-join-prototype-v1",
                source_head="1756761197fdf7aa5ec6e5ec195d67a3a0ee0ee1",
                mode="synthetic_only_nominal_clock", delivery="unknown",
                manifest_sha256=key["manifest_sha256"], order_sha256=order_sha,
                packet_sha256=expected["packet_sha256"], receipt_sha256=trusted_receipt_sha,
                primary_deadline_ms_exact=str(clock.LIMIT),
                diagnostic_budget_ms_exact=str(witness.WINDOW), rows=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "secret", "operator", "reviewer", "capture", "receipt"):
        p.add_argument(name, type=Path)
    p.add_argument("trusted_receipt_sha")
    a = p.parse_args()
    try:
        result = join(a.bundle, a.secret, a.operator, a.reviewer, a.capture, a.receipt, a.trusted_receipt_sha)
    except (ValueError, OSError, RecursionError) as e:
        p.exit(1, f"REFUSED: {e}\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
