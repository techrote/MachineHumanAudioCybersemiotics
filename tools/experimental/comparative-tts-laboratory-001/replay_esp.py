#!/usr/bin/env python3
"""Explicit owner-invoked Linux host replay, using the digest-pinned hosted renderer.
No device/USB access or firmware flashing. Do not execute unverified archives.
"""
import argparse, hashlib, json, os, subprocess, tempfile, zipfile
import numpy as np
from pathlib import Path
from lab import ROOT, safe, sha, require, verify_payload, decode

def main():
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('out',type=Path);p.add_argument('--execute-verified-host-binary',action='store_true');a=p.parse_args()
    require(a.execute_verified_host_binary and os.name=='posix','explicit Linux host execution required')
    cat=json.loads((ROOT/'catalogue.json').read_text());art=next(x for x in cat['artifacts'] if x['id']==15310697923);require(sha(a.archive.read_bytes())==art['sha256'],'archive SHA256 mismatch')
    a.out.mkdir(parents=True,exist_ok=False);a.out=a.out.resolve();rows=[]
    with zipfile.ZipFile(a.archive) as z, tempfile.TemporaryDirectory() as t:
        safe(z);verify_payload(z,art['id']);t=Path(t);cli=t/'render_tts';cli.write_bytes(z.read('render_tts'));cli.chmod(0o700)
        for it in json.loads((ROOT/'corpus-baseline.json').read_text())['items']:
            for e in ('microvox','lpc'):
                name=f'{e}-cmp-{it["id"]}.wav';out=a.out/name;cmd=[str(cli),'--engine',e,'--out',str(out),'--'+it['mode'],it['payload']]
                for k,v in it.get('controls',{}).items():cmd+=['--'+k,str(v)]
                subprocess.run(cmd,check=True,timeout=30,cwd=t,stdin=subprocess.DEVNULL,capture_output=True)
                actual_bytes=out.read_bytes();expected_bytes=z.read(name);actual=sha(actual_bytes);expected=sha(expected_bytes)
                sr_x,x=decode(expected_bytes);sr_y,y=decode(actual_bytes);compatible=sr_x==sr_y and x.shape==y.shape
                d=y.astype(np.int32)-x.astype(np.int32) if compatible else None
                rows.append(dict(engine=e,id=it['id'],sha256=actual,expected=expected,byte_identical=actual==expected,frames_expected=len(x),frames_replay=len(y),sample_rate_expected=sr_x,sample_rate_replay=sr_y,channels_expected=x.shape[1],channels_replay=y.shape[1],max_abs_lsb=int(np.max(np.abs(d))) if compatible else None,changed=int(np.count_nonzero(d)) if compatible else None,rmse_lsb=float(np.sqrt(np.mean(d.astype(float)**2))) if compatible else None))
    with zipfile.ZipFile(a.archive) as z: binary_sha256=sha(z.read('render_tts'))
    (a.out/'replay.json').write_text(json.dumps(dict(binary_sha256=binary_sha256,rows=rows),indent=2),encoding='utf-8');print(f'{sum(r["byte_identical"] for r in rows)}/{len(rows)} byte-identical hosted-renderer replays')
if __name__=='__main__':main()
