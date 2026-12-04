#!/usr/bin/env python3
"""Exercise the exact candidate process body with local test doubles, not SDK qualification."""
import argparse, hashlib, pathlib, subprocess, tempfile
p=argparse.ArgumentParser();p.add_argument('generated',type=pathlib.Path);p.add_argument('--adapter',type=pathlib.Path);p.add_argument('--cxx',default='g++');p.add_argument('--ubsan',action='store_true');a=p.parse_args()
src=pathlib.Path(__file__).resolve().parent; adapter=a.adapter or src/'aperture_vst3.cpp'
raw=adapter.read_bytes();s=raw.decode();start='    tresult PLUGIN_API process(ProcessData& d) override {';end='\n};\nclass Controller final:'
if s.count(start)!=1 or s.count(end)!=1:raise ValueError('unexpected process-body anchors')
body=s.split(start,1)[1].split(end,1)[0];assert body.rstrip().endswith('}')
print('adapter_sha256',hashlib.sha256(raw).hexdigest(),flush=True)
with tempfile.TemporaryDirectory() as tmp:
    d=pathlib.Path(tmp);(d/'process_body.inc').write_text('int process(ProcessData& d) {'+body)
    binary=d/'probe';flags=['-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Wpedantic','-Werror','-pthread']
    if a.ubsan:flags+=['-fsanitize=undefined','-fno-sanitize-recover=undefined']
    subprocess.run([a.cxx,*flags,'-I'+str(d),'-I'+str(a.generated.resolve()/'vst-tts-foundry-003'),str(src/'flush_probe.cpp'),'-o',str(binary)],check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
