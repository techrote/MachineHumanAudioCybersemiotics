"""Expression-level historical replay. Disposable #861 source only; no diagnostic binaries shipped."""
import hashlib, json, pathlib, re, sys
import fp_isolation as f
import paired_replay as p

BASE = f.EXPR
HEADER = "b3af81e29419411aaa7d11f5d44fcc6f6853b561"
REFS = {"Original": "3d9deef9e53e4c2102cac1b10c32cd794132db78b6374e71ce40fd97eee87d83",
        "Performance": "41e7baf81321c6129d77c54edf1f70ed7365e3ef67bffb2738c53b717ef1da38"}

def replace_once(s, old, new):
    p.need(s.count(old)==1, "unique source anchor: "+old)
    return s.replace(old,new)

def variant(original, aspiration, phase):
    # Semantic-specific only; do not change POLYPHONEME's noise or common math.
    prefix, sep, semantic = original.partition("class SemanticVoices {")
    p.need(sep and semantic.count("double render(Speaking& v)")==1, "semantic render anchor")
    if aspiration:
        # Archived PE: uint32->binary64; MULSD 0x1.66666667cccccp-33;
        # SUBSD 0.35; then multiply hiss. Preserve the exact PRNG advancement.
        semantic=replace_once(semantic,"const double aspiration=noise(v.seed);",
            "(void)noise(v.seed);\n        const double aspiration=double(v.seed)*0x1.66666667cccccp-33-.35;")
        semantic=replace_once(semantic,"+.35*aspiration*std::max(","+aspiration*std::max(")
    if phase:
        semantic=replace_once(semantic,"const double progress=double(v.frame)/u.frames;",
            "const double invFrames=1.0/u.frames;\n        const double invSr=1.0/sr;\n        const double progress=v.frame*invFrames;")
        semantic=replace_once(semantic,"utterance.pitchHz*blend(u.ratio,following.ratio,glide)*(1+trajectory)*transpose_",
            "(utterance.pitchHz*blend(u.ratio,following.ratio,glide))*((1+trajectory)*transpose_)")
        semantic=replace_once(semantic,"3*speed_/u.frames","(3*speed_)*invFrames")
        semantic=replace_once(semantic,"v.phase+pitch/sr","v.phase+pitch*invSr")
        semantic=replace_once(semantic,"v.modalPhase[i]+frequency/sr","v.modalPhase[i]+frequency*invSr")
    return prefix+sep+semantic

# ACCEL-106: prior #863 exact-head native experiment (46839183202) showed
# phase-only restores Original and reduces Performance to seven frames;
# aspiration-only was byte-identical to strict baseline, combined to phase-only.
# Do not rerun those variants. Historical PE 0x18008b1c0 multiplies by
# 0x1.5555555555555p-4 before calling exp2 via IAT 0x1802ee920.
def transpose_variant(original, render_order=False):
    phase = variant(original, False, True)
    raw = phase.encode("utf8")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    p.need(blob == "9029df5bfa7f08ee582f1c7161392156c2bc3c58",
           "exact prior phase-only candidate")
    prefix, sep, semantic = phase.partition("class SemanticVoices {")
    p.need(sep, "semantic-only scope")
    semantic = replace_once(semantic, "transpose_=std::exp2(semitones/12);",
        "transpose_=std::exp2(semitones*0x1.5555555555555p-4);")
    if render_order:
        # Archived render 0x18008866b/679 groups sr*speed before .004.
        # Keep the shared POLYPHONEME transition helper unchanged.
        semantic = replace_once(semantic, "const double glide=final?0:transition(v.frame,u.frames,sr,speed_);",
            "const double span=std::min(u.frames*.2,(sr*speed_)*declickSeconds);\n"
            "        const double t=std::clamp(1-(u.frames-v.frame)/span,0.0,1.0);\n"
            "        const double glide=final?0:t*t*(3-2*t);")
        semantic = replace_once(semantic, "double gate=.5+.5*std::cos(tau*v.phase);",
            "double gate=(1+std::cos(tau*v.phase))*.5;")
    return prefix+sep+semantic

# ACCEL-107: Mergedown independently authenticated artifact 15586754430:
# transpose-only Original exact, Performance two frames / three samples;
# transpose+render-order was identical. Keep the transpose-only source pin.
# Near-zero residual at frame 1307334 suggests cancellation; historical PE
# 0x180088acd..0x180088ae6 explicitly folds noise scale before addition.
# This was tested before the transpose fix, but never in combination with it.
# A separate off-thread compilation variant reproduces exp2 argument ordering
# observed at 0x18007b6f8 and 0x18007bbd0. Shared header edits in that variant
# are disposable; only SEMANTIC VOICES is built, no change to POLYPHONEME.
def residual_variant(original, aspiration, compiled_ratios):
    corrected = transpose_variant(original, False)
    raw = corrected.encode("utf8")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    p.need(blob == "e7dc6bbe8b11312a3c60f9aba5a25819ae1cdc84",
           "exact prior transpose-only candidate")
    prefix, sep, semantic = corrected.partition("class SemanticVoices {")
    p.need(sep, "semantic-only render scope")
    if aspiration:
        semantic = replace_once(semantic, "const double aspiration=noise(v.seed);",
            "(void)noise(v.seed);\n        const double aspiration=double(v.seed)*0x1.66666667cccccp-33-.35;")
        semantic = replace_once(semantic, "+.35*aspiration*std::max(", "+aspiration*std::max(")
    if compiled_ratios:
        prefix = replace_once(prefix, "u.pitchHz=hz(role.note+role.patch.pitch);",
            "u.pitchHz=440*std::exp2((role.note+role.patch.pitch-69)*0x1.5555555555555p-4);")
        prefix = replace_once(prefix, "u.ratio=std::exp2(q.pitchCents/1200.0);",
            "u.ratio=std::exp2(q.pitchCents*0x1.b4e81b4e81b4fp-11);")
    return prefix+sep+semantic

def main(root,sdk,inputs,out):
    p.need(sys.platform=="win32","native Windows only")
    p.need(f.git(root,"rev-parse","HEAD")==BASE and not f.git(root,"status","--porcelain"),"immutable expressive checkout")
    src=root/f.REL; header=src/"foundry.hpp"
    p.need(f.git(root,"hash-object",str(header))==HEADER,"exact source blob")
    original=header.read_text(encoding="utf8")
    out.mkdir(); work=out/"private-work";work.mkdir()
    f.run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk.log")
    hist=f.get_historical(inputs/"rev10.zip")
    host=p.load(inputs/"historical.zip","historical")
    renderer=p.write(work,"mhac_collection_render.exe",host["Utilities/mhac_collection_render.exe"])
    preset=hist[f.PREFIX+"Qualification/TTS/CompositionInputs/Presets/"+f.TRACK+"/"+f.PRESET]
    p.need(p.sha(preset)==f.PRESET_SHA and preset==host["Composition/Presets/"+f.PRESET],"historical preset")
    state=p.comp(preset,f.CID); preset_path=p.write(work,f.PRESET,preset)
    refs={}; schedules={}
    for e in p.EDITIONS:
        s=hist[f.PREFIX+"Qualification/TTS/CompositionInputs/"+e+"/"+f.TRACK+".csv"]
        p.need(s==host["Composition/"+e+"/"+f.TRACK+".csv"],"schedule drift")
        schedules[e]=p.write(work,e+".csv",s)
        ref=hist[f.PREFIX+"Qualification/TTS/CompositionReplay/"+e+"/"+f.TRACK+".wav"]
        p.need(p.sha(ref)==REFS[e],"historical exact WAV pin")
        refs[e]=p.write(out,"reference/"+e+".wav",ref)
        p.need(hist[f.PREFIX+"Qualification/TTS/CompositionReplay/"+e+"/"+f.TRACK+".bin"]==state,"historical stopped state")
    del hist,host
    receipt={"scope":"expression diagnostic; not production admission","base":BASE,"base_header":HEADER,
             "renderer_sha256":f.digest(renderer),"preset_sha256":f.digest(preset_path),"variants":{}}
    build=work/"build"
    receipt["prior_negative_artifact"]={"id":15582099835,"sha256":"d96da3795945f569377a5f58e2ecc1e00cf5003d26d7168553e8e4e9bffe7cde",
        "phase_only_frames":{"Original":0,"Performance":7}}
    receipt["prior_residual_artifact"]={"id":15586754430,"sha256":"8a407c1f2c454b9a737e3be30dd8860517a6324c955b516a41dc151a6176da59",
        "transpose_only_frames":{"Original":0,"Performance":2},"performance_frames":[1307334,1309530]}
    winner=None
    (out/"phase-only").mkdir()
    for name,aspiration,compiled_ratios in [
        ("phase-only/transpose-aspiration",True,False),
        ("phase-only/transpose-compiled-ratios",False,True),
        ("phase-only/transpose-aspiration-compiled-ratios",True,True)]:
        header.write_text(residual_variant(original,aspiration,compiled_ratios),encoding="utf8",newline="\n")
        p.need(f.git(root,"diff","--name-only")== (f.REL/"foundry.hpp").as_posix(),"unexpected tracked edit")
        mod=f.build_variant(src,sdk,build,out,name,False)
        dst=out/name
        flags=json.loads((dst/"flags.json").read_text())["fp_flags_in_command_log"]
        p.need(flags and flags[-1].lower()=="/fp:precise","effective finite-aware target compiler flag")
        (dst/"candidate-foundry.hpp").write_bytes(header.read_bytes())
        entry={"header_git_blob":f.git(root,"hash-object",str(header)),"fp_flags":flags,
               "module_sha256":f.digest(mod/"Contents/x86_64-win"/(f.BUNDLE+".vst3")),"renders":{}}
        receipt["variants"][name]=entry
        for e in p.EDITIONS:
            d=dst/e;d.mkdir()
            wav=d/"audio.wav";saved=d/"state.bin"
            f.run([renderer,mod,f.TRACK,schedules[e],preset_path,wav,saved,"load-exact"],d/"renderer.log")
            p.need("COLLECTION_TRACK_PASS "+f.TRACK in (d/"renderer.log").read_text(encoding="utf8"),"native renderer witness")
            p.need(saved.read_bytes()==state,"exact stopped state "+name+"/"+e)
            result=f.diff(p.wave(refs[e]),p.wave(wav))
            entry["renders"][e]={"wav_sha256":f.digest(wav),"reference_sha256":REFS[e],
              "state_sha256":f.digest(saved),"schedule_sha256":f.digest(schedules[e]),**result}
            (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
        if all(v["bit_differences"]==0 and v["wav_sha256"]==v["reference_sha256"] for v in entry["renders"].values()):
            winner=name
            break
    receipt["exact_historical_winner"]=winner
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    f.run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk-after.log")
    p.need(winner is not None,"no tested finite-aware expression restores both exact historical WAVs")
    print("FP_EXPRESSION_EXACT",winner,"; producer qualification and independent admission remain required")
if __name__=="__main__":
    main(*(pathlib.Path(a).resolve() for a in sys.argv[1:]))
