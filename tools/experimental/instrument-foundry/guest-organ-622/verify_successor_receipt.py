"""Strict Guest Organ successor SDK receipt gate (Refs #622)."""
import itertools
import re
import sys
from collections import Counter
from pathlib import Path

RATES = (44100, 48000, 96000)
BITS = (32, 64)
CASES = Counter((r, b, s, base, pressure, r * 8)
                for r, b, s, (base, pressure) in itertools.product(
                    RATES, BITS, (0, 1), ((1, 0), (0, 0), (0, 1))))
NARROW = Counter((r, b, 2) for r, b in itertools.product(RATES, BITS))
CASE_RE = re.compile(r'BORROWED_SDK_CASE rate=(\d+) bits=(\d+) stereo=(\d+) baseline=(\d+) pressure=(\d+) frames=(\d+)')
NARROW_RE = re.compile(r'GUEST_NARROW_AUX_PASS rate=(\d+) bits=(\d+) renders=(\d+)')


def verify(text):
    lines = [line.strip() for line in text.splitlines()]
    def rows(prefix, pattern):
        parsed = []
        for line in lines:
            if line.startswith(prefix):
                match = pattern.fullmatch(line)
                if not match:
                    raise ValueError('malformed row: ' + line)
                parsed.append(tuple(map(int, match.groups())))
        return Counter(parsed)
    if any('BORROWED_SDK_FAIL' in line for line in lines):
        raise ValueError('failure marker')
    if rows('BORROWED_SDK_CASE', CASE_RE) != CASES:
        raise ValueError('musical case matrix mismatch')
    if rows('GUEST_NARROW_AUX_PASS', NARROW_RE) != NARROW:
        raise ValueError('inactive auxiliary case matrix mismatch')
    for prefix, required in (
        ('GUEST_SDK_RESTORE_PASS', 'GUEST_SDK_RESTORE_PASS cases=48'),
        ('BORROWED_SDK_PASS', 'BORROWED_SDK_PASS cases=36 renders=72'),
    ):
        if [line for line in lines if line.startswith(prefix)] != [required]:
            raise ValueError('missing, malformed or duplicate ' + prefix)
    print('GUEST_SUCCESSOR_RECEIPT_PASS musical=72 narrow=12 restore=48')


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: verify_successor_receipt.py <borrowed-sdk.txt>')
    raw = Path(sys.argv[1]).read_bytes()
    encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
    try:
        verify(raw.decode(encoding))
    except (UnicodeError, ValueError) as exc:
        raise SystemExit('GUEST_SUCCESSOR_RECEIPT_FAIL: ' + str(exc))


if __name__ == '__main__':
    main()
