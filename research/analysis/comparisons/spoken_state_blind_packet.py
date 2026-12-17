#!/usr/bin/env python3
"""Prepare or verify a metadata-blind playback packet, not a human result.

  python3 spoken_state_blind_packet.py BUNDLE SECRET OPERATOR_DIR REVIEWER_KEY
  python3 spoken_state_blind_packet.py BUNDLE SECRET OPERATOR_DIR REVIEWER_KEY --verify

SECRET is a private file containing exactly 32 random bytes. Keep it and the
reviewer key away from listeners/operators. Share only OPERATOR_DIR. Reuse
the same secret and exact manifest for reproducibility; use a fresh secret
for a new independently ordered packet. Use a private staging workspace
and distribute only after verification. No training/supplemental trials.
Explicit cues are spoken; delay and repeated audio can also be perceived.
Ambiguous matched clips are PCM-identical despite opposite reviewer truth.
This removes metadata labels only, not information in audio or collusion.
"""
import argparse
from hashlib import sha256
import hmac
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import wave

FIXTURE_SHA = "fb77ef27ecfbb2e3dcd479feaccb42d5332ec443c446c7217acfe786c057e17c"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def prepare(bundle, secret):
    require(len(secret) == 32, "secret must be exactly 32 private random bytes")
    fixture = Path(__file__).with_name("spoken_state_fixture.py")
    require(sha256(fixture.read_bytes()).hexdigest() == FIXTURE_SHA, "wrong fixture source")
    manifest_path = bundle / "manifest.json"
    raw = manifest_path.read_bytes()
    subprocess.run([sys.executable, "-B", str(fixture), str(bundle), "--verify"],
                   check=True, stdout=sys.stderr)
    require(raw == manifest_path.read_bytes(), "manifest changed during verification")
    manifest = json.loads(raw)
    digest = sha256(raw).digest()
    require(len(manifest["trials"]) == 32, "expected exactly 32 primary trials")
    order = []
    files, key_rows = {}, []
    for index, trial in enumerate(manifest["trials"]):
        def mac(domain):
            return hmac.digest(secret, domain + digest + index.to_bytes(4, "big"), "sha256")

        token = mac(b"spoken-state-v1/token/")[:16].hex()
        clip = manifest["clips"][trial["clip"]]
        wav = (bundle / clip["file"]).read_bytes()
        require(sha256(wav).hexdigest() == clip["wav_sha256"], "verified WAV changed")
        with wave.open(io.BytesIO(wav), "rb") as source:
            pcm = source.readframes(source.getnframes())
            rate = source.getframerate()
        require(sha256(pcm).hexdigest() == clip["pcm_sha256"], "verified PCM changed")
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as target:
            target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            target.writeframes(pcm)
        filename = token + ".wav"
        require(filename not in files, "duplicate opaque token")
        files[filename] = buffer.getvalue()
        order.append((mac(b"spoken-state-v1/order/"), token, filename))
        key_rows.append(dict(token=token, primary_index=index, trial=trial,
                             pcm_sha256=clip["pcm_sha256"],
                             expected_action={"confirmed": "forward",
                                              "provisional": "inspect"}[trial["true_state"]]))
    files["order.json"] = encoded([dict(token=token, file=name)
                                    for _, token, name in sorted(order)])
    key = encoded(dict(schema="spoken-state-reviewer-v1", manifest_sha256=digest.hex(),
                       order_sha256=sha256(files["order.json"]).hexdigest(), rows=key_rows))
    return files, key


def verify(operator, reviewer, files, key):
    require(operator.is_dir() and not operator.is_symlink(), "invalid operator directory")
    require({entry.name for entry in operator.iterdir()} == files.keys(),
            "operator inventory mismatch")
    for filename, expected in files.items():
        path = operator / filename
        require(path.is_file() and not path.is_symlink() and path.read_bytes() == expected,
                "operator bytes or order mismatch")
    require(reviewer.is_file() and not reviewer.is_symlink() and reviewer.read_bytes() == key,
            "reviewer key mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("bundle", "secret", "operator", "reviewer"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    # Resolve to check custody boundaries, but keep original paths for symlink checks.
    operator = args.operator.resolve()
    require(not any(p.resolve().is_relative_to(operator)
                    for p in (args.bundle, args.reviewer, args.secret)),
            "fixture, secret and reviewer key must be outside operator directory")
    require(args.reviewer.resolve() != args.secret.resolve(), "reviewer would replace secret")
    files, key = prepare(args.bundle, args.secret.read_bytes())
    if not args.verify:
        args.operator.mkdir(mode=0o700)
        with os.fdopen(os.open(args.reviewer, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            out.write(key)
        for filename, data in files.items():
            with (args.operator / filename).open("xb") as out:
                out.write(data)
    verify(args.operator, args.reviewer, files, key)
    print("PASS: 32 primary playback positions; separate reviewer key verified.")


if __name__ == "__main__":
    main()
