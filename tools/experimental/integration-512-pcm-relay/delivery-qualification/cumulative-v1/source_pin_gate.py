"""Cumulative source pin gate. Historical 59-placement gate remains unchanged."""
import hashlib,json,re
from pathlib import Path
MANIFEST_SHA256='b1b7409af864b75e84337d5fd79a0dbecad1f66fb15e47456d38721552a00377'
def verify_sources(manifest,integration,interaction):
    raw=Path(manifest).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA256: raise ValueError('manifest mismatch')
    rows=json.loads(raw); result={};counts={'integration':0,'interaction':0}
    for name,expected in rows.items():
        m=re.fullmatch(r'source/(integration|interaction)/([A-Za-z0-9_-]+\.(?:cjs|html))',name)
        if not m or not re.fullmatch('[0-9a-f]{40}',expected): raise ValueError('invalid pin '+name)
        kind,n=m.groups()
        b=(Path(integration if kind=='integration' else interaction)/n).read_bytes()
        actual=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
        if actual!=expected: raise ValueError('pin mismatch '+name)
        counts[kind]+=1;result[name]={'git_blob':actual,'sha256':hashlib.sha256(b).hexdigest()}
    if counts!={'integration':52,'interaction':10}: raise ValueError('incomplete source placements')
    return {'manifest_sha256':MANIFEST_SHA256,'counts':counts,'files':result}
