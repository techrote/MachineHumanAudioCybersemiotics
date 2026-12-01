"""Strict SDK metadata admission for the cumulative release collector."""
import json
import re


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON member: '+key)
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError('nonfinite JSON constant: '+value)


def read_moduleinfo(data):
    # SDK moduleinfo permits trailing commas. Preserve strings byte-for-byte
    # at the lexical level; only remove commas outside quoted strings.
    text = data.decode('utf-8-sig')
    text = re.sub(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])',
                  lambda m: '' if m.group() == ',' else m.group(), text)
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_constant)


def read_source_receipt(data):
    rows = []
    for line in data.decode('utf-8-sig').splitlines():
        if line:
            key, value = line.split('=', 1)
            rows.append((key, value))
    return unique(rows)
