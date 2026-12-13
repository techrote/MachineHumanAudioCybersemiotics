#!/usr/bin/env python3
# Refs #512 #456. Local reconstruction only; not a distribution builder.
import hashlib,json,pathlib,shutil,sys
P=pathlib.Path
base,dest=(P(x).resolve() for x in sys.argv[1:3]);post=P(__file__).resolve().parent/'postimages'
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
expected={'pins.json':'4d0ebdd7029c574375a790d66a17c8945855407a','launch.cjs':'124e8f03357adaa4d38bb7d419398bf9b097786d','source/integration/build-live-v78.cjs':'a6cb3bc9abbc32424a93e10c3aacb249a715156e','source/integration/compare-v79.cjs':'16a17ca166bbf22a4f00bcf69a47202e0066c011','source/interaction/dialogue-072.cjs':'83eac0fe044b4c57c04cf98f81eb93e175dac96f'}
assert not dest.exists() and base not in dest.parents and not (base/'Runs').exists()
assert blob((base/'pins.json').read_bytes())=='cfebe09177ccdb8821911a6dc671120464107e6b'
assert blob((base/'launch.cjs').read_bytes())=='11bf37e2f17e3dbc09307dda53b8cd01e6893cfc'
pins=json.loads((base/'pins.json').read_bytes());assert len(pins)==63
for n,h in pins.items():assert blob((base/n).read_bytes())==h,n
for n,h in expected.items():assert blob((post/n).read_bytes())==h,n
shutil.copytree(base,dest)
for n in expected:shutil.copyfile(post/n,dest/n)
for n,h in json.loads((dest/'pins.json').read_bytes()).items():assert blob((dest/n).read_bytes())==h,n
print(json.dumps(expected,indent=2))
