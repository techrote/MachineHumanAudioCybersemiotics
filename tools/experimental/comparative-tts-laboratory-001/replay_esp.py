#!/usr/bin/env python3
"""Explicit owner-invoked Linux host replay, using the digest-pinned hosted renderer.
No device/USB access or firmware flashing. Do not execute unverified archives.
"""
import argparse, hashlib, json, os, subprocess, tempfile, zipfile
from pathlib import Path
from lab import ROOT, safe, sha, require, verify_payload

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
                actual=sha(out.read_bytes());expected=sha(z.read(name));rows.append(dict(engine=e,id=it['id'],sha256=actual,expected=expected,byte_identical=actual==expected))
    (a.out/'replay.json').write_text(json.dumps(dict(binary_sha256=sha(zipfile.ZipFile(a.archive).read('render_tts')),rows=rows),indent=2),encoding='utf-8');print(f'{sum(r["byte_identical"] for r in rows)}/{len(rows)} byte-identical hosted-renderer replays')
if __name__=='__main__':main()
