"""Read SDK JSON with narrowly permitted trailing commas; verify class roles."""
import json
import re

ROLES = ("Audio Module Class", "Component Controller Class")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate metadata key: {key}")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def parse_sdk_json(raw):
    # Only skip a comma before a closing delimiter, outside a JSON string.
    # Reject empty-container commas explicitly; strict JSON checks all else.
    tokens = re.compile(r'"(?:[^"\\]|\\.)*"|,(?=[ \t\r\n]*[}\]])')
    def trailing(match):
        if match.group() != ",":
            return match.group()
        before = raw[:match.start()].rstrip(" \t\r\n")
        if not before or before[-1] in "[{,:":
            raise ValueError("invalid trailing comma")
        return ""
    return json.loads(tokens.sub(trailing, raw), object_pairs_hook=_unique_pairs,
                      parse_constant=_constant)


def class_roles(raw, name, processor, controller):
    info = parse_sdk_json(raw)
    if not isinstance(info, dict) or info.get("Name") != name:
        raise ValueError("unexpected module name")
    classes = info.get("Classes")
    if not isinstance(classes, list) or len(classes) != 2:
        raise ValueError("exactly two metadata classes required")
    roles = {}
    for entry in classes:
        if not isinstance(entry, dict):
            raise ValueError("invalid class entry")
        role, cid = entry.get("Category"), entry.get("CID")
        if not isinstance(role, str) or role not in ROLES or role in roles:
            raise ValueError("unexpected or duplicate class role")
        if not isinstance(cid, str) or not re.fullmatch(r"[0-9A-Fa-f]{32}", cid):
            raise ValueError("invalid class CID")
        roles[role] = cid.upper()
    if len(set(roles.values())) != 2:
        raise ValueError("duplicate class CID")
    if roles != dict(zip(ROLES, (processor, controller))):
        raise ValueError("frozen class identity mismatch by role")
    return tuple(roles[role] for role in ROLES)


def verify_factory_receipt(raw, processor, controller):
    expected = f"FACTORY_CIDS {processor} {controller}"
    lines = raw.splitlines()
    factory = [line for line in lines if line.startswith("FACTORY_CIDS")]
    passes = [line for line in lines if line.startswith("VST_TTS_HOST_PASS ")]
    events = [line for line in lines if line.startswith(("FACTORY_CIDS", "VST_TTS_HOST_PASS "))]
    if factory != [expected, expected] or len(passes) != 2 or events != [expected, passes[0], expected, passes[1]]:
        raise ValueError("factory/reload receipt mismatch")
    for i, line in enumerate(passes, 1):
        if not re.search(rf"\breload_pass={i}\b", line):
            raise ValueError("factory/reload receipt order mismatch")
