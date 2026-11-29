from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent
rows=(root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
seen=set()
for line in rows:
    h,p=line.split('  ',1)
    target=(root/p).resolve()
    if p in seen or not target.is_relative_to(root) or len(h)!=64 or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest()!=h:
        raise SystemExit('FAIL: '+p)
    seen.add(p)
actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.relative_to(root).parts[0] not in ('Runs','__pycache__') and p.name!='SHA256SUMS.txt'}
if seen!=actual: raise SystemExit('FAIL: inventory mismatch: '+str(sorted(seen^actual)))
print(f'PASS: {len(seen)} immutable package files')
