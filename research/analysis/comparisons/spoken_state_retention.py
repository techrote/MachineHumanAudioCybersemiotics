#!/usr/bin/env python3
"""Dry-run a delayed slot-response scorer. No playback or measured retention."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

CLOCK_SHA = "e4a83caab0df3f79d00c06abae5e64540ae2c91cc0a11cc6c36fc3a0d1ad504d"
PROMPT = "Which displayed slot was the designated target?"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def observation(replay):
    at = Fraction(replay["rt_from_trigger_ms_exact"])
    if replay["status"] != "timely" or not 0 <= at <= 5000:
        raise ValueError("missing timely initial action")
    return dict(packet_present=replay["evidence"]["pcm_sha256"] is not None,
                labels=["Cedar", "Cedar"], action=replay["action"],
                action_at=str(at), prompt=PROMPT, prompt_at=str(at + 2000),
                deadline=str(at + 3000))


def scripted(public, injection):
    """Synthetic test responses only; this interface never receives a target key."""
    at = Fraction(public["prompt_at"])
    if injection == "missing":
        return None
    if injection == "cue":
        return {"kind": "cue", "text": "reported", "at": str(at)}
    if not public["packet_present"]:
        return {"kind": "abstain", "at": str(at)}
    at += {"normal": 0, "early": -1, "deadline": 1000, "late": 1001}[injection]
    return {"kind": "slot", "slot": 0, "at": str(at)}


def score(public, reply, target):
    if type(target) is not int or target not in (0, 1):
        raise ValueError("invalid target key")
    if reply is None:
        return "missing"
    if not isinstance(reply, dict) or type(reply.get("at")) is not str:
        return "invalid"
    kind, slot = reply.get("kind"), reply.get("slot")
    if kind == "slot":
        if set(reply) != {"kind", "at", "slot"} or type(slot) is not int or slot not in (0, 1):
            return "invalid"
    elif kind != "abstain" or set(reply) != {"kind", "at"}:
        return "invalid"  # Cue recall is not slot recall.
    try:
        at = Fraction(reply["at"])
    except (ValueError, ZeroDivisionError):
        return "invalid"
    if at < Fraction(public["prompt_at"]):
        return "early"
    if at > Fraction(public["deadline"]):
        return "late"
    if kind == "abstain":
        return "explicit_abstention"
    return "correct" if slot == target else "wrong"


def run(controls, manifest_sha256):
    a, b, loss, timeout = controls
    if ([x["control"] for x in controls] !=
            ["ambiguous_referent", "ambiguous_referent", "packet_loss_action", "packet_loss_timeout"]
            or [a["scorer_target"], b["scorer_target"]] != [0, 1]
            or a["replay"] != b["replay"]):
        raise ValueError("unmatched upstream controls")
    seen, lost, absent = (record["replay"] for record in (a, loss, timeout))
    if (seen["evidence"]["referents"] != ["Cedar", "Cedar"]
            or not seen["evidence"]["pcm_sha256"] or seen["action"] != "inspect"
            or lost["evidence"]["pcm_sha256"] is not None or lost["action"] != "abstain"
            or absent["evidence"]["pcm_sha256"] is not None or absent["status"] != "absent"
            or absent["action"] is not None):
        raise ValueError("upstream control contract")
    public, loss_public = observation(seen), observation(lost)
    rows = []
    for arm, obs, inject in (("identical_ambiguity", public, "normal"),
                             ("packet_loss", loss_public, "normal"),
                             ("missing", public, "missing"),
                             ("at_deadline", public, "deadline"),
                             ("late", public, "late"),
                             ("early", public, "early"),
                             ("cue_not_target", public, "cue")):
        answer = scripted(obs, inject)
        for target in (0, 1):
            rows.append(dict(arm=arm, observation=obs, synthetic_reply=answer,
                             scorer_slot=target, outcome=score(obs, answer, target)))
    receipt = dict(schema="synthetic-retention-plumbing-v1", manifest_sha256=manifest_sha256,
                   clock_sha256=CLOCK_SHA, rows=rows,
                   counts=dict(Counter(r["outcome"] for r in rows)))
    return dict(receipt=receipt, receipt_sha256=sha256(canonical(receipt)).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", help="existing synthetic fixture directory (read-only)")
    args = p.parse_args()
    clock = Path(__file__).with_name("spoken_state_clock.py")
    if sha256(clock.read_bytes()).hexdigest() != CLOCK_SHA:
        raise ValueError("wrong virtual-clock source")
    replay = json.loads(subprocess.check_output([sys.executable, "-B", str(clock), args.bundle]))
    if replay["mode"] != "virtual" or len(replay["primary"]) != 32:
        raise ValueError("expected verified virtual replay")
    sys.stdout.buffer.write(canonical(run(replay["supplemental"], replay["manifest_sha256"])) + b"\n")


if __name__ == "__main__":
    main()
