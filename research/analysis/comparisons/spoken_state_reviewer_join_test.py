#!/usr/bin/env python3
"""End-to-end synthetic tones only; real pinned helpers, no listening."""
import copy
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import wave

import spoken_state_fixture as fixture
import spoken_state_response_receipt as neutral

here = Path(__file__).resolve().parent
run = lambda name, *args: subprocess.run(
    [sys.executable, "-B", str(here/f"spoken_state_{name}.py"), *map(str,args)],
    capture_output=True)
def ok(name, *args):
    p = run(name, *args)
    assert p.returncode == 0, p.stderr.decode()
    return p.stdout
def bad(message, name, *args):
    p = run(name, *args)
    assert p.returncode != 0 and message.encode() in p.stderr, (message,p.stderr)
    assert not p.stdout
def wav(path, raw):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,8000,0,"NONE","not compressed"))
        w.writeframes(raw)

with tempfile.TemporaryDirectory(prefix="spoken-join-") as root:
    root = Path(root)
    bundle, secret, op, key, cap, rec = map(lambda n: root/n,
        ("bundle","seed","operator","key.json","capture.json","receipt.json"))
    (bundle/"source").mkdir(parents=True)
    (bundle/"stimuli").mkdir()
    for i,(chute,cue) in enumerate(product(fixture.CHUTES,fixture.CUES),1):
        raw = struct.pack("<hh", 100*i,-100*i)*12000  # 3 s synthetic, never played
        stem = f"{chute}-{cue}"
        wav(bundle/"source"/f"{stem}.wav", raw)
        for delay in fixture.DELAYS:
            wav(bundle/"stimuli"/f"{stem}-{delay}.wav", bytes(16*delay)+raw)
    d = fixture.inventory(bundle)
    durations = [c["duration_ms"] for c in d["clips"].values()]
    receipt = dict(checks=fixture.contracts(d), duration_ms_range=[min(durations),max(durations)],
                   clipped_samples=0)
    (bundle/"manifest.json").write_text(json.dumps(dict(
        schema=1,draft_head=fixture.DRAFT_HEAD,deadline_ms=5000,
        provenance={"engine":"test-only synthetic tones, not speech"},
        receipt=receipt,**d),sort_keys=True,indent=2)+"\n")
    secret.write_bytes(bytes(range(32))) # deterministic public test seed; never reuse
    ok("blind_packet",bundle,secret,op,key)
    d = json.loads(ok("response_receipt",op,"--describe"))
    expected_by_token = {r["token"]:r for r in json.loads(key.read_bytes())["rows"]}
    chosen = next(i for i,r in enumerate(d["rows"])
                  if expected_by_token[r["token"]]["trial"]["delay_ms"] == 1250)
    indices = [chosen]+[i for i in range(32) if i!=chosen][:7]
    for i,r in enumerate(d["rows"]):
        r.update(trigger_us=i*7_000_000,close_us=i*7_000_000+6_000_000)
    for idx,kind,at in zip(indices,["inspect","forward","invalid_input","abstain","forward","forward","inspect"],
                           [5000001,5000000,5000001,5000000,100,4999999,5000000]):
        d["rows"][idx]["event"] = dict(kind=kind,at_us=at)
    match = expected_by_token[d["rows"][indices[6]]["token"]]["expected_action"]
    d["rows"][indices[6]]["event"]["kind"] = match
    orig = neutral.encoded(d); cap.write_bytes(orig)
    rec_orig = ok("response_receipt",op,cap); rec.write_bytes(rec_orig)
    pin = sha256(rec_orig).hexdigest()
    args=(bundle,secret,op,key,cap,rec,pin)
    result=json.loads(ok("reviewer_join",*args)); r=result["rows"]
    assert [r[i]["primary_status"] for i in indices] == [
        "late","timely","invalid_input","timely","early","timely","timely","no_event"]
    assert r[chosen]["diagnostic_timely"] is True and r[chosen]["within_trigger_deadline"] is False
    assert r[indices[1]]["within_trigger_deadline"] is True
    assert r[indices[2]]["event_kind"]=="invalid_input" and r[indices[2]]["diagnostic_timely"] is None
    assert r[indices[3]]["event_kind"]=="abstain" and r[indices[3]]["timely_decision_matches"] is None
    assert r[indices[6]]["timely_decision_matches"] is True
    assert all(x["delivery"]=="unknown" and x["observed_through_ms_exact"]=="6000" for x in r)
    for mode in ("swapped_rows","duplicate_row","duplicate_event_key","bad_packet",
                 "rebound_swapped_event_payloads","missing_row"):
        mutated=copy.deepcopy(d)
        if mode=="duplicate_event_key":
            cap.write_bytes(orig.replace(b'"event":',b'"event":null,"event":',1))
            bad("duplicate JSON key","reviewer_join",*args); continue
        if mode=="swapped_rows":
            mutated["rows"][0],mutated["rows"][1]=mutated["rows"][1],mutated["rows"][0]
        elif mode=="duplicate_row":
            mutated["rows"][1]=mutated["rows"][0]
        elif mode=="bad_packet":
            mutated["packet_sha256"]="0"*64
        elif mode=="missing_row":
            mutated["rows"].pop()
        else:
            a,b=indices[:2]
            mutated["rows"][a]["event"],mutated["rows"][b]["event"]=mutated["rows"][b]["event"],mutated["rows"][a]["event"]
        cap.write_bytes(neutral.encoded(mutated))
        if mode=="rebound_swapped_event_payloads":
            rec.write_bytes(ok("response_receipt",op,cap))
            bad("receipt custody digest mismatch","reviewer_join",*args)
            rec.write_bytes(rec_orig)
        else:
            err = {"bad_packet":"capture metadata mismatch","missing_row":"expected 32 capture rows"}.get(mode,"wrong fields or token")
            bad(err,"reviewer_join",*args)
    cap.write_bytes(orig)
    rec.write_bytes(rec_orig+b" ")
    bad("receipt bytes mismatch","reviewer_join",*args); rec.write_bytes(rec_orig)
    for path, msg in ((key,"reviewer key mismatch"), (op/"order.json","operator bytes or order mismatch"),
                      (next(op.glob("*.wav")),"operator bytes or order mismatch")):
        before=path.read_bytes(); path.write_bytes(before+b" ")
        bad(msg,"reviewer_join",*args)
        path.write_bytes(before)
    print("PASS: 32-row synthetic join; 8 labeled boundary/control rows; 10 adverse mutations refused")
