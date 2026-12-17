#!/usr/bin/env python3
"""Replay virtual clock events from a verified synthetic bundle, without audio I/O."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

LIMIT = F(5000)
PIN = "fb77ef27ecfbb2e3dcd479feaccb42d5332ec443c446c7217acfe786c057e17c"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def times(clip):
    return tuple(F(1000 * clip[key], clip["sample_rate_hz"])
                 for key in ("source_start_frame", "source_end_frame"))


def replay(clip, response=None, delivered=True, referents=()):
    # Source bounds include TTS padding. They are not measured speech boundaries.
    start, end = times(clip)
    require(0 <= start < end < LIMIT, "invalid source bounds")
    events = [(F(0), 0, "trigger")]
    if delivered:
        events += [(F(0), 1, "wav_start"), (start, 2, "source_onset"),
                   (end, 2, "source_end")]
    else:
        events += [(F(0), 1, "scheduled_clip_absent")]
    events += [(LIMIT, 4, "trigger_deadline")]
    rt, action = response if response is not None else (None, None)
    if response is not None:
        require(rt >= 0 and action in {"forward", "inspect", "abstain"}, "invalid response")
        events += [(rt, 3, "response")]
    status = ("absent" if rt is None else "late" if rt > LIMIT else
              "early" if delivered and rt < end else "timely")
    return dict(
        events_ms_exact=[[str(t), name] for t, _, name in sorted(events)],
        status=status, action=action,
        rt_from_trigger_ms_exact=None if rt is None else str(rt),
        rt_from_source_end_ms_exact=None if rt is None or not delivered else str(rt-end),
        evidence=dict(pcm_sha256=clip["pcm_sha256"] if delivered else None,
                      referents=list(referents)))


def control_action(evidence):
    # Demonstration policy for supplemental controls only.
    return "abstain" if evidence["pcm_sha256"] is None else "inspect"


def main(bundle):
    fixture = Path(__file__).resolve().with_name("spoken_state_fixture.py")
    manifest = Path(bundle) / "manifest.json"
    require(sha256(fixture.read_bytes()).hexdigest() == PIN, "wrong fixture source")
    raw = manifest.read_bytes()
    subprocess.run([sys.executable, str(fixture), str(bundle), "--verify"],
                   check=True, stdout=sys.stderr)
    require(raw == manifest.read_bytes(), "manifest changed during verification")
    m = json.loads(raw)
    require(m["deadline_ms"] == LIMIT and len(m["trials"]) == 32, "fixture contract")
    clips = m["clips"]
    primary = []
    for trial in m["trials"]:
        clip = clips[trial["clip"]]
        result = replay(clip, (times(clip)[1] + 100, "inspect"))
        require(result["status"] == "timely" and
                result["rt_from_source_end_ms_exact"] == "100", "primary timing")
        primary.append(dict(trial=trial, replay=result))

    clip = clips["Cedar-reported-250"]
    start, end = times(clip)
    require(times(clips["Cedar-reported-1250"])[0]-start == 1000, "delay gap")
    eps = F(1, 1000)  # one microsecond
    boundary = []
    for t, want in [(F(0), "early"), (end-eps, "early"), (end, "timely"),
                    (LIMIT-eps, "timely"), (LIMIT, "timely"), (LIMIT+eps, "late")]:
        result = replay(clip, (t, "inspect"))
        require(result["status"] == want and
                result["rt_from_source_end_ms_exact"] == str(t-end), f"response status/RT at {t}")
        if t == LIMIT:
            require(result["events_ms_exact"][-2:] ==
                    [["5000", "response"], ["5000", "trigger_deadline"]], "deadline precedence")
        boundary.append(result)
    for invalid in [(-1, "inspect"), (1, "timeout")]:
        try:
            replay(clip, invalid)
        except ValueError:
            continue
        raise ValueError("invalid response accepted")

    supplemental = []
    # These share the same evidence. Only an offline scorer sees the target slot.
    for target in (0, 1):
        referents = ("Cedar", "Cedar")
        evidence = replay(clip, referents=referents)["evidence"]
        result = replay(clip, (4500, control_action(evidence)), referents=referents)
        supplemental.append(dict(control="ambiguous_referent", scorer_target=target, replay=result))
    require(supplemental[0]["replay"] == supplemental[1]["replay"] and
            supplemental[0]["replay"]["action"] == "inspect", "matched referent control")
    lost = replay(clip, delivered=False)
    reply = replay(clip, (4500, control_action(lost["evidence"])), delivered=False)
    require(lost["status"] == "absent" and lost["action"] is None and
            reply["status"] == "timely" and reply["action"] == "abstain" and
            reply["rt_from_source_end_ms_exact"] is None and
            [name for _, name in lost["events_ms_exact"]] ==
            ["trigger", "scheduled_clip_absent", "trigger_deadline"], "lost clip")
    supplemental += [dict(control="packet_loss_action", replay=reply),
                     dict(control="packet_loss_timeout", replay=lost)]
    print("PASS virtual-clock checks / 32 primary trials / 4 separate controls", file=sys.stderr)
    print(json.dumps(dict(mode="virtual", manifest_sha256=sha256(raw).hexdigest(),
                          primary=primary, boundary=boundary, supplemental=supplemental), sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 spoken_state_clock.py BUNDLE_DIRECTORY")
    main(sys.argv[1])
