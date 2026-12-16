#!/usr/bin/env python3
"""Synthetic PCM bench fixture only. Render: ./spoken_state_fixture.py OUTPUT.
Verify existing bundle: ./spoken_state_fixture.py OUTPUT --verify.
Use --engine espeak explicitly if eSpeak NG is unavailable. The manifest is for
evaluation, not a blinded player. No timing or perceptual validation implied.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import wave

CHUTES = ("Cedar", "Maple", "Birch", "Willow")
STATES = ("confirmed", "provisional")
CUES = (*STATES, "reported")
DELAYS = (250, 1250)
RECIPE = ["-v", "en-us", "-s", "150", "-a", "100", "-p", "50"]
DRAFT_HEAD = "1b679dcfdc4b3312d3839545a2087357a21ecee6"


def require(condition, description):
    if not condition:
        raise ValueError(description)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    with wave.open(str(path), "rb") as w:
        require((w.getnchannels(), w.getsampwidth(), w.getcomptype()) ==
                (1, 2, "NONE"), f"Not 16-bit mono PCM: {path}")
        frames = w.readframes(w.getnframes())
        require(len(frames) == w.getnframes() * 2, f"Truncated WAV: {path}")
        return w.getframerate(), frames


def measure(path, onset=0):
    rate, pcm = read(path)
    samples = [x[0] for x in struct.iter_unpack("<h", pcm)]
    active = samples[onset:]
    rms = math.sqrt(sum(x*x for x in active) / len(active)) / 32768
    peak = max(map(abs, samples))
    require(rms > 0, f"Silent fixture: {path}")
    return dict(sample_rate_hz=rate, frames=len(samples),
                duration_ms=round(1000*len(samples)/rate, 6),
                duration_within_deadline=len(samples) < 5 * rate,
                pcm_sha256=digest(pcm), wav_sha256=digest(path.read_bytes()),
                clipped_samples=sum(x in (-32768, 32767) for x in samples),
                peak_dbfs=round(20*math.log10(peak/32768), 4),
                source_segment_rms_dbfs=round(20*math.log10(rms), 4),
                full_rms_dbfs=round(20*math.log10(rms*math.sqrt(len(active)/len(samples))), 4))


def inventory(out, render=False, engine=None):
    sources, clips, trials = {}, {}, []
    for chute, cue in product(CHUTES, CUES):
        stem = f"{chute}-{cue}"
        speech = f"Chute {chute}. Status {cue}."
        source = out / "source" / f"{stem}.wav"
        if render:
            subprocess.run([engine, *RECIPE, "-w", str(source), speech], check=True)
        rate, pcm = read(source)
        sources[stem] = dict(file=f"source/{stem}.wav", transcript=speech, **measure(source))
        for delay in DELAYS:
            clip = f"{stem}-{delay}"
            path = out / "stimuli" / f"{clip}.wav"
            n = rate * delay // 1000  # matches the draft's floor convention
            expected = bytes(2*n) + pcm
            if render:
                with wave.open(str(path), "wb") as w:
                    w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                    w.writeframes(expected)
            require(read(path) == (rate, expected), f"Silence/source mismatch: {clip}")
            stats = measure(path, n)
            require(stats["clipped_samples"] == 0 and stats["duration_within_deadline"],
                    f"Clipping or deadline failure: {clip}")
            clips[clip] = dict(file=f"stimuli/{clip}.wav", source=stem, delay_ms=delay,
                               source_start_frame=n, source_end_frame=stats["frames"],
                               actual_source_offset_ms=round(n/rate*1000, 6), **stats)
            for state in STATES if cue == "reported" else (cue,):
                trials.append(dict(chute=chute, true_state=state, speech_cue=cue,
                                   explicitness="ambiguous" if cue == "reported" else "explicit",
                                   delay_ms=delay, clip=clip))
    return dict(sources=sources, clips=clips, trials=trials)


def action(state):
    return {"confirmed": "forward", "provisional": "inspect"}[state]


def balanced_accuracy(trials, policy):
    return sum(sum(policy(t) == action(state) for t in trials if t["true_state"] == state)
               / sum(t["true_state"] == state for t in trials) for state in STATES) / 2


def contracts(data):
    trials, clips = data["trials"], data["clips"]
    require(len(trials) == 32 and len(clips) == 24 and len(data["sources"]) == 12, "Cardinality")
    counts = Counter((t["chute"], t["explicitness"], t["delay_ms"], t["true_state"]) for t in trials)
    require(counts == Counter(product(CHUTES, ("explicit", "ambiguous"), DELAYS, STATES)),
            "Factorial completeness")
    require(len({v["sample_rate_hz"] for v in clips.values()}) == 1, "Mixed sample rates")
    checks = {}
    for delay in DELAYS:
        explicit = [t for t in trials if t["explicitness"] == "explicit" and t["delay_ms"] == delay]
        ambiguous = [t for t in trials if t["explicitness"] == "ambiguous" and t["delay_ms"] == delay]
        by_observation = {}
        for t in ambiguous:
            h = clips[t["clip"]]["pcm_sha256"]
            by_observation.setdefault(h, Counter())[t["true_state"]] += 1
        require(len(by_observation) == 4 and all(
            counts == Counter(confirmed=1, provisional=1)
            for counts in by_observation.values()), "Ambiguous PCM does not balance true states")
        checks[delay] = dict(
            always_forward=balanced_accuracy(explicit+ambiguous, lambda _: "forward"),
            always_inspect=balanced_accuracy(explicit+ambiguous, lambda _: "inspect"),
            explicit_cue_oracle=balanced_accuracy(explicit, lambda t: action(t["speech_cue"])),
            ambiguous_pcm_lookup_ceiling=sum(max(c.values()) for c in by_observation.values()) / len(ambiguous),
            timeout=balanced_accuracy(explicit+ambiguous, lambda _: None))
        require(list(checks[delay].values()) == [.5, .5, 1., .5, 0.], "Policy invariant")
    require(len({c["pcm_sha256"] for c in clips.values()}) == 24, "Unexpected cross-clip alias")
    return checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--engine", choices=["espeak-ng", "espeak"], default="espeak-ng")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    out = args.output.resolve()
    manifest = out / "manifest.json"
    if args.verify:
        previous = json.loads(manifest.read_text())
        provenance = previous["provenance"]
    else:
        engine = shutil.which(args.engine)
        if not engine:
            p.error(f"{args.engine} unavailable; no automatic substitution")
        provenance = dict(engine=args.engine, args=RECIPE,
                          version=subprocess.check_output([engine, "--version"], text=True).strip(),
                          executable_sha256=digest(Path(engine).read_bytes()))
        out.mkdir(parents=True)
        (out / "source").mkdir()
        (out / "stimuli").mkdir()
    data = inventory(out, render=not args.verify, engine=None if args.verify else engine)
    checks = contracts(data)
    stats = list(data["clips"].values())
    receipt = dict(checks=checks, duration_ms_range=[min(x["duration_ms"] for x in stats),
                                                    max(x["duration_ms"] for x in stats)],
                   clipped_samples=sum(x["clipped_samples"] for x in stats))
    serialized = json.dumps(dict(schema=1, draft_head=DRAFT_HEAD, deadline_ms=5000,
                                 provenance=provenance, receipt=receipt, **data),
                            sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(manifest.read_text() == serialized, "Manifest differs from verified fixture")
    else:
        manifest.write_text(serialized)
    print(json.dumps(receipt, sort_keys=True))
    print(f"PASS 12 source WAVs, 24 unique stimulus WAVs, 32 logical trials; manifest SHA-256 {digest(serialized.encode())}")


if __name__ == "__main__":
    main()
