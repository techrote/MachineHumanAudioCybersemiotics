#!/usr/bin/env python3
"""M5 convergence: pinned artifact admission and cold extracted SDK replay."""
import argparse
import array
import math
import pathlib
import struct
import tempfile
from collection import (ROOT, MANIFEST, PLATFORMS, admit, check_catalogues,
                        encode, parse, payload_manifest, require, sha, unzip,
                        verify_collection, write_zip)
from render_collection import TRACKS, FRAMES, executable, extract, metrics, mix, read_wav, run

EDITION = {"Original": "WorkshopSession", "Performance": "WorkshopSessionRefined"}
PRESETS = {"logos": "logos-folded-light.vstpreset", "articulum": "articulum-folded-light.vstpreset",
           "polyphoneme": "paper-canon.vstpreset", "semantic-voices": "glass-door.vstpreset"}
MAGIC = {"logos": b"LG02", "articulum": b"AR03", "polyphoneme": b"FV01", "semantic-voices": b"FV01"}


def bundles(lock):
    return {b["track"]: b for w in lock["waves"] for b in w["bundles"]}


def preset_state(data, track, cid):
    # All 18 admitted standard presets use a single Comp chunk. No permissive
    # parser for other SDK variants: this is the exact pinned collection.
    require(76 <= len(data) < 131072 and data[:8] == b"VST3\x01\0\0\0",
            "invalid standard preset header")
    require(data[8:40] == cid.encode("ascii"), "preset processor CID mismatch")
    offset = struct.unpack_from("<Q", data, 40)[0]
    require(48 < offset and offset + 28 == len(data), "preset list bounds")
    require(data[offset:offset+8] == b"List\x01\0\0\0", "preset chunk inventory")
    tag, start, size = struct.unpack_from("<4sQQ", data, offset+8)
    require(tag == b"Comp" and start == 48 and size == offset-48, "preset component bounds")
    state = data[start:offset]
    require(state[:4] == MAGIC[track], "preset state format")
    if track in ("logos", "articulum"):
        require(len(state) == (876 if track == "logos" else 4744), "preset state size")
    else:
        require(len(state) >= 8 and struct.unpack_from("<I", state, 4)[0] == len(state)-8,
                "FV01 state size")
    return state


def wave_members(files, wave):
    prefix = "Upstream/" + wave["key"] + "/"
    roots = tuple(b["stem"]+".vst3/" for b in wave["bundles"])
    return {p[len(prefix):] if p.startswith(prefix) else p: data
            for p, data in files.items() if p.startswith(prefix) or p.startswith(roots)}


def verify_wave(files, wave, platform):
    m = wave["manifest"]
    pin = wave["platforms"][platform]
    require(sha(files[m]) == pin["manifest_sha256"], "upstream manifest anchor")
    declared = parse(files[m])
    require(len(declared) == pin["manifest_count"] and
            declared == payload_manifest(files, m, m == "PAYLOAD-MANIFEST.json"),
            "upstream exact manifest")


def composition_receipt(lock, platform):
    c = lock["composition"]
    pin = c["platforms"][platform]
    return {"source": c["source"], "tree": c["tree"], "run": c["run"], "job": pin["job"],
            "artifact": pin["id"], "outer_sha256": pin["outer"],
            "manifest_sha256": pin["manifest_sha256"]}


def verify_composition(files, second, lock, platform):
    c = lock["composition"]
    pin = c["platforms"][platform]
    require(sha(files["manifest.json"]) == pin["manifest_sha256"], "composition manifest anchor")
    m = parse(files["manifest.json"])
    require(len(m) == c["manifest_count"] and m == payload_manifest(files, "manifest.json", False),
            "composition manifest mismatch")
    require(files["evidence-head.txt"].decode().strip() == c["source"], "composition evidence head")
    receipt = parse(files["realization.json"])
    require(receipt["platform"] == ("Windows" if platform == PLATFORMS[0] else "Linux"),
            "composition platform")
    for name, wave in zip(("first_wave","second_wave"), lock["waves"], strict=True):
        p = wave["platforms"][platform]
        require(receipt[name] == {"artifact_id": p["id"], "outer_sha256": p["outer"],
                "inner_sha256": p["inner"], "manifest_count": p["manifest_count"],
                "application": wave["source"], "tree": wave["tree"]}, "composition input mismatch")
    require(set(receipt["editions"]) == set(EDITION), "composition edition inventory")
    b = bundles(lock)
    for t in TRACKS:
        data = files["Presets/"+PRESETS[t]]
        preset_state(data, t, b[t]["processor"])
        if t in TRACKS[2:]:
            require(data == second["ModuleSpecimens/Presets/"+PRESETS[t]], "M5 composition preset drift")
    for edition, source in EDITION.items():
        for n in ("folded-light.mid", "score.json", "session-frames.txt",
                  "workshop_session.py", *(t+".csv" for t in TRACKS)):
            require(files[edition+"/"+n] == second[source+"/"+n], "M5 session source drift: "+n)
        details = receipt["editions"][edition]
        require(details["frames"] == FRAMES and details["score_sha256"] == sha(files[edition+"/score.json"])
                and details["midi_sha256"] == sha(files[edition+"/folded-light.mid"]), "edition receipt mismatch")
        require(set(details["stem_hashes"]) == set(TRACKS), "edition track inventory")
        require(details["mix_gains"] == {"logos": .35, "articulum": .20,
                "polyphoneme": 1.2, "semantic-voices": .70}, "edition gain policy")
        for t in TRACKS:
            n = edition+"/Stems/"+t+".wav"
            expected = files["FirstWave/"+t+".wav"] if t in TRACKS[:2] else second[source+"/Stems/"+t+".wav"]
            require(files[n] == expected and sha(files[n]) == details["stem_hashes"][t], "edition stem drift: "+t)
        require(details["mix_peak"] == metrics(read_wav(files[edition+"/mix.wav"]))["peak"],
                "edition mix peak receipt")
    return receipt


def build_bank(waves, comp, lock):
    b = bundles(lock)
    result = {}
    index = []
    for number, w in enumerate(waves):
        for p,data in sorted(w.items()):
            if not p.endswith(".vstpreset"):
                continue
            cid = data[8:40].decode("ascii")
            tracks = [t for t,x in b.items() if x["processor"] == cid]
            require(len(tracks) == 1 and tracks[0] in TRACKS[number*2:number*2+2],
                    "preset wrong wave/processor")
            t = tracks[0]
            state = preset_state(data, t, cid)
            target = "Presets/"+t+"/"+p.rsplit("/",1)[1]
            require(target not in result, "preset path collision")
            result[target] = data
            index.append({"track": t, "path": target, "source": lock["waves"][number]["key"]+"/"+p,
                          "processor_cid": cid, "sha256": sha(data), "state_sha256": sha(state)})
    require(len(result) == 16, "original preset bank inventory")
    for t in TRACKS[:2]:
        p = "Presets/"+PRESETS[t]
        data = comp[p]
        state = preset_state(data, t, b[t]["processor"])
        target = "Presets/"+t+"/"+PRESETS[t]
        require(target not in result, "composition preset collision")
        result[target] = data
        index.append({"track":t, "path":target, "source":"Composition/"+p,
                      "processor_cid": b[t]["processor"], "sha256":sha(data), "state_sha256":sha(state)})
    require(len(result)==18, "unified preset inventory")
    result["Presets/index.json"] = encode(sorted(index, key=lambda x:x["path"]))
    return result


def verify(data, lock, platform):
    files = verify_collection(data, lock, platform)
    waves = [wave_members(files,w) for w in lock["waves"]]
    for wave, members in zip(lock["waves"],waves,strict=True):
        verify_wave(members,wave,platform)
    comp = {p[len("Composition/"):]:x for p,x in files.items() if p.startswith("Composition/")}
    verify_composition(comp,waves[1],lock,platform)
    require(parse(files["Admission/composition.json"]) == composition_receipt(lock,platform),
            "composition admission receipt mismatch")
    bank = build_bank(waves,comp,lock)
    require(bank == {p:x for p,x in files.items() if p.startswith("Presets/")}, "unified bank bytes mismatch")
    return files


def assemble(lock, platform, paths, composition, output):
    check_catalogues(lock)
    result = {}
    receipts = []
    wave_files = []
    for w,path in zip(lock["waves"],paths,strict=True):
        files, outer, receipt = admit(path.read_bytes(),w,platform,lock["sdk_lock"])
        verify_wave(files,w,platform)
        wave_files.append(files)
        receipts.append(receipt)
        for n,data in files.items():
            dest = n if n.split("/")[0].endswith(".vst3") else "Upstream/"+w["key"]+"/"+n
            require(dest not in result,"upstream collision")
            result[dest]=data
        for n,data in outer.items():
            dest="Evidence/"+w["key"]+"/"+n
            require(dest not in result,"outer receipt collision")
            result[dest]=data
    raw = composition.read_bytes()
    pin = lock["composition"]["platforms"][platform]
    require(len(raw)==pin["bytes"] and sha(raw)==pin["outer"], "composition outer pin mismatch")
    comp = unzip(raw)
    verify_composition(comp,wave_files[1],lock,platform)
    result.update({"Composition/"+n:x for n,x in comp.items()})
    result.update(build_bank(wave_files,comp,lock))
    result["Admission/input-lock.json"]=encode(lock)
    result["Admission/inputs.json"]=encode(receipts)
    result["Admission/composition.json"]=encode(composition_receipt(lock,platform))
    result["Admission/status.json"]=encode({"platform":platform,"disposition":"Draft/HOLD; assembly only",
        "actual_collection_module_replay":"NOT_RUN","independent_application_hosts":"PENDING",
        "owner_listening":"PENDING","catalogue_promotion":"NOT_AUTHORIZED"})
    result["README.md"]=(ROOT/"CONVERGENCE-GUIDE.md").read_bytes()
    result[MANIFEST]=encode(payload_manifest(result))
    output.parent.mkdir(parents=True,exist_ok=True)
    write_zip(result,output)
    require(verify(output.read_bytes(),lock,platform)==result,"assembly archive mismatch")
    print("M5_COLLECTION_ASSEMBLY_PASS",sha(output.read_bytes()),len(result)-1)


def compare_mix(generated, archived):
    # Preserve the donor byte stream. Differences limited to float32 rounding
    # between compensated/sequential sum implementations, never stem drift.
    a=read_wav(generated); b=read_wav(archived)
    delta=max(abs(x-y) for x,y in zip(a,b,strict=True))
    require(delta <= 2e-8, "donor fixed-gain mix mismatch")
    return delta


def replay(root, renderer, output, evidence, lock, tag):
    output.mkdir()
    b=bundles(lock)
    result={}
    receipt=parse((root/"Composition/realization.json").read_bytes())
    for edition in EDITION:
        edition_out=output/edition
        edition_out.mkdir()
        stems={}
        for t in TRACKS:
            preset=root/"Composition/Presets"/PRESETS[t]
            expected=preset_state(preset.read_bytes(),t,b[t]["processor"])
            wav=edition_out/(t+".wav"); state=edition_out/(t+".bin")
            run([renderer,root/(b[t]["stem"]+".vst3"),t,root/"Composition"/edition/(t+".csv"),
                 preset,wav,state,"load-exact"],evidence/(tag+"-"+edition+"-"+t+".txt"),
                "COLLECTION_TRACK_PASS "+t)
            require(state.read_bytes()==expected,"actual SDK component state differs from Comp: "+t)
            stems[t]=wav.read_bytes()
            require(stems[t]==(root/"Composition"/edition/"Stems"/(t+".wav")).read_bytes(),
                    "actual M5 composition stem mismatch: "+edition+" "+t)
        gains=receipt["editions"][edition]["mix_gains"]
        generated,stats,_=mix(stems,gains)
        delta=compare_mix(generated,(root/"Composition"/edition/"mix.wav").read_bytes())
        target=.015
        audition_gains={t:target/stats[t]["rms"] for t in TRACKS}
        bound=sum(stats[t]["peak"]*audition_gains[t] for t in TRACKS)
        trim=min(1.,.799999/bound)
        audition_gains={t:g*trim for t,g in audition_gains.items()}
        audition,_,audition_stats=mix(stems,audition_gains)
        result["Audition/"+edition+"/level-matched.wav"]=audition
        result["Replay/"+edition+"/state-and-mix.json"]=encode({"stem_hashes":{t:sha(stems[t]) for t in TRACKS},
            "state_hashes":{t:sha((edition_out/(t+".bin")).read_bytes()) for t in TRACKS},
            "donor_mix_max_sample_delta":delta,"donor_mix_sha256":sha((root/"Composition"/edition/"mix.wav").read_bytes()),
            "recomputed_mix_sha256":sha(generated),"audition_sha256":sha(audition),
            "audition_gains":audition_gains,"audition_target_rms":target,"audition_trim":trim,
            "audition_peak_bound":sum(stats[t]["peak"]*audition_gains[t] for t in TRACKS),
            "audition_metrics":audition_stats})
        for t in TRACKS:
            result["Replay/"+edition+"/AuthoredState/"+t+".bin"]=(edition_out/(t+".bin")).read_bytes()
    return result


def render(lock, platform, partial, build, output, source, tree):
    initial=verify(partial.read_bytes(),lock,platform)
    renderer=executable(build,"mhac_collection_render")
    validator=executable(build,"validator")
    output.parent.mkdir(parents=True,exist_ok=True)
    evidence=output.parent/"replay receipts"
    evidence.mkdir()
    with tempfile.TemporaryDirectory(prefix="mhac M5 convergence ") as tmp:
        work=pathlib.Path(tmp)
        root=work/"first extracted package"
        extract(initial,root)
        result=dict(initial)
        result.update(replay(root,renderer,work/"initial render",evidence,lock,"initial"))
        for path in sorted(evidence.glob("initial-*.txt")):
            result["Replay/Validation/"+path.name]=path.read_bytes()
        result["Utilities/"+renderer.name]=renderer.read_bytes()
        result["Admission/collection-source.json"]=encode({"source":source,"tree":tree,"platform":platform})
        status=parse(result["Admission/status.json"])
        status.update({"disposition":"Draft/HOLD; M5 collection candidate",
            "actual_collection_module_replay":"INITIAL_PASS; final receipts external",
            "editions":"Original and Performance; donor stems preserved",
            "combined_graphical_editor":"NOT_RUN"})
        result["Admission/status.json"]=encode(status)
        result[MANIFEST]=encode(payload_manifest(result))
        write_zip(result,output)
        final=verify(output.read_bytes(),lock,platform)
        require(final==result,"final ZIP bytes differ")
        dest=work/"final extracted package"
        extract(final,dest)
        b=bundles(lock)
        for t in TRACKS:
            run([validator,dest/(b[t]["stem"]+".vst3")],evidence/(t+"-validator.txt"),"0 tests failed")
        final_renderer=dest/"Utilities"/renderer.name
        replayed=replay(dest,final_renderer,work/"final render",evidence,lock,"final")
        require(all(result[n]==x for n,x in replayed.items()),"final exact state/mix/audition replay mismatch")
        bank=parse(final["Presets/index.json"])
        for i,entry in enumerate(bank):
            t=entry["track"]
            out=work/("bank-state-"+str(i)+".bin")
            run([final_renderer,dest/(b[t]["stem"]+".vst3"),t,"unused",dest/entry["path"],
                 "unused",out,"inspect"],evidence/("preset-"+str(i).zfill(2)+"-"+t+".txt"),
                "COLLECTION_PRESET_PASS "+t)
            require(out.read_bytes()==preset_state(final[entry["path"]],t,b[t]["processor"]),
                    "bank actual state mismatch: "+entry["path"])
        for n,x in final.items():
            require((dest/n).read_bytes()==x,"final extracted payload mutated: "+n)
        summary={"status":"M5_COLLECTION_SDK_PASS","source":source,"tree":tree,"platform":platform,
                 "sha256":sha(output.read_bytes()),"manifest_sha256":sha(final[MANIFEST]),
                 "manifest_count":len(final)-1,"actual_validators":4,"actual_edition_track_replays":16,
                 "final_preset_imports":len(bank),"final_exact_state_mix_replay":"PASS",
                 "independent_application_hosts":"PENDING","owner_listening":"PENDING",
                 "catalogue_promotion":"NOT_AUTHORIZED"}
        output.with_suffix(".receipt.json").write_bytes(encode(summary))
        print("M5_COLLECTION_SDK_PASS",summary)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("assemble","verify","render"))
    p.add_argument("--platform",choices=PLATFORMS,required=True)
    for name in ("first","second","composition","partial","build","output"):
        p.add_argument("--"+name,type=pathlib.Path)
    p.add_argument("--source");p.add_argument("--tree")
    a=p.parse_args()
    lock=parse((ROOT/"CONVERGENCE-LOCK.json").read_bytes())
    if a.action=="assemble":
        assemble(lock,a.platform,[a.first,a.second],a.composition,a.output)
    elif a.action=="verify":
        verify(a.partial.read_bytes(),lock,a.platform)
        print("M5_COLLECTION_BYTES_PASS",sha(a.partial.read_bytes()))
    else:
        render(lock,a.platform,a.partial,a.build,a.output,a.source,a.tree)


if __name__=="__main__":
    main()
