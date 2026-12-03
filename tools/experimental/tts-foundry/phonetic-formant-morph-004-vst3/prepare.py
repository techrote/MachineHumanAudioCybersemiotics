import hashlib
from pathlib import Path
import sys

def verified(path, expected):
    b = Path(path).read_bytes()
    if hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() != expected:
        raise SystemExit('donor blob mismatch: ' + path)
    return b

source = verified(sys.argv[1], '688968b965009896b377595ed3656be6b774ab20')
insert = verified(sys.argv[2], '5e792a920036990072f269b9481c4930a790448b')
out = Path(sys.argv[3])
(out / 'formant_core.hpp').write_bytes(b'#pragma once\n' + source[:source.index(b'void require(')])
(out / 'insert.hpp').write_bytes(insert)
