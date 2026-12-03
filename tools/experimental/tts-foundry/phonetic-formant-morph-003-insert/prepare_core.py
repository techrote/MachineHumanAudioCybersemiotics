from pathlib import Path
import hashlib
import sys

source = Path(sys.argv[1]).read_bytes()
blob = hashlib.sha1(b'blob ' + str(len(source)).encode() + b'\0' + source).hexdigest()
if blob != '688968b965009896b377595ed3656be6b774ab20':
    raise SystemExit('unexpected donor blob')
with Path('formant_core.hpp').open('xb') as output:
    output.write(b'#pragma once\n' + source[:source.index(b'void require(')])
