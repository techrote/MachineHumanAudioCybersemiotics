"""Frozen CR01 bank delivery guard; no change to DSP or historical audit."""
import hashlib

BUNDLE = "MHACCounterfactualResonator.vst3"
VERSION = "0.2.0"
EXPECTED = {
    "Presets/01 Reference 250.vstpreset": "a6fc9d0f03c433f8018a62affbbb4cd5e6161d2b7c61e5b429a0e46fe8fa7837",
    "Presets/02 Persistent 250.vstpreset": "d50876712d44802a821f2418759871fdeec6e655ce14941fe28ef5cd39d8dc72",
    "Presets/03 Residual 250.vstpreset": "4c9fb10308710bfc1f4afc47887688b64190dc0a5ef0e17f8ccd1ed2f3bbe8d5",
    "Presets/04 Erase 250.vstpreset": "f396a31fb3a080c57bfd8b062963e35f3f624630dd985c92634469a4e15ab709",
    "Presets/05 Low Memory.vstpreset": "1d256b3fa4bf34c38e98384282636618466b345fc906abe5a2910c8e6f8e1051",
    "Presets/06 Octave Glint.vstpreset": "d0677f170654aab602df6689287f93901aa8e9228be9ee197ec59f5c711c54a0",
    "Presets/07 Transient Spark.vstpreset": "914c4395ff0f2f1a466271a96204a0e0fee04a514ac84a155f98579f865fbc13",
    "Presets/08 Dry Reference.vstpreset": "23eba8ebc5f0d90183ce606648d8b564f5cbd0270e321730333824b4753790bf",
}


def require_bank(version, names, read):
    if version != VERSION:
        raise ValueError("Counterfactual preset bank: unreviewed version")
    actual = [n for n in names if n.lower().endswith(".vstpreset")]
    if len(actual) != len(EXPECTED) or set(actual) != set(EXPECTED):
        raise ValueError("Counterfactual preset bank: exact member inventory required")
    for name, digest in EXPECTED.items():
        data = read(name)
        if len(data) != 88 or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Counterfactual preset bank: wrong payload " + name)
