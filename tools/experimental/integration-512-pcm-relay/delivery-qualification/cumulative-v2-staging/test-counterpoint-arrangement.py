"""Source-only synthetic boundary regression; not a native dialogue capture."""
import base64, json, pathlib, runpy, struct, subprocess
P = pathlib.Path
root = P(__file__).resolve().parent
mod = runpy.run_path(str(root/'session-counterpoint.py'))
arrange, SLOT = mod['arrange'], mod['SLOT']
# Small-amplitude alternating signal; 32 two-slot rows exercise the maximum event count.
wire = struct.pack('<hh',1000,-1000)*SLOT
cue = struct.pack('<hh',500,-500)*800
bank, trace = {}, []
for i in range(1,33):
    for role,raw in [('tx',wire),('rx',wire if i%2 else bytes(len(wire))),('cue',cue)]:
        bank[f'{i}-{role}'] = dict(action=i,role=role,frames=len(raw)//2,pcm=base64.b64encode(raw).decode())
    trace.append(dict(n=i,slots=2,wireSamples=2*SLOT,action={'type':'fixture'},result='fixture'))
scores, rows = arrange(bank,trace)
assert len(scores)==4 and len(rows)==32 and all(s['beats']==32 and len(s['events'])==72 for s in scores.values())
assert all(r['action']==i and r['beat']==((i-1)%8)*4 for i,r in enumerate(rows,1))
assert all(r['slots'][0]['captured_nonzero']==bool(i%2) for i,r in enumerate(rows,1))
trace[-1]['slots']=1
try: arrange(bank,trace)
except ValueError: pass
else: raise AssertionError('Bad slot count accepted')
print(json.dumps({'synthetic_actions':32,'movements':4,'events_per_movement':72,'bad_geometry_refused':True}))
