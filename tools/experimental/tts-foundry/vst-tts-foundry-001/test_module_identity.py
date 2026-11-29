"""Focused failure-first and malformed metadata/receipt controls."""
import copy
import json
import re
import unittest
from module_identity import class_roles, parse_sdk_json, verify_factory_receipt

P = "5F86D4A1C7284A91B8C12F7DE09A6354"
C = "D21A8E9063CF4B109A287E5B4471C2DF"
NAME = "MHACArticulum"
META = {"Name": NAME, "Classes": [
    {"CID": P, "Category": "Audio Module Class", "Sub Categories": ["Instrument", "Synth"]},
    {"CID": C, "Category": "Component Controller Class"}], "Factory Info": {"Flags": {"Unicode": True}}}
# Original representative fixture with SDK trailing commas, not a copied SDK file.
SDK = '''{"Name":"MHACArticulum", "Factory Info":{"Flags":{"Unicode":true,},},
"Classes":[{"CID":"5F86D4A1C7284A91B8C12F7DE09A6354","Category":"Audio Module Class","Sub Categories":["Instrument","Synth",],},
{"CID":"D21A8E9063CF4B109A287E5B4471C2DF","Category":"Component Controller Class",},],}'''

class IdentityTests(unittest.TestCase):
    def check(self, raw):
        return class_roles(raw, NAME, P, C)

    def test_historical_failure_and_sdk_format(self):
        old = re.findall(r'"CID"\\s*:\\s*"([0-9A-Fa-f]{32})"', SDK)
        self.assertEqual(old, [])
        with self.assertRaises(json.JSONDecodeError):
            json.loads(SDK)
        for raw in (SDK, SDK.replace('\n', '\r\n'), json.dumps(META), json.dumps(META, separators=(',', ':'))):
            self.assertEqual(self.check(raw), (P, C))

    def test_role_order_independent(self):
        data = copy.deepcopy(META)
        data["Classes"].reverse()
        self.assertEqual(self.check(json.dumps(data)), (P, C))

    def test_wrong_role_cid_population(self):
        cases = [
            ("duplicate role", "duplicate class role", lambda d: d['Classes'][1].update(Category='Audio Module Class')),
            ("duplicate CID", "duplicate class CID", lambda d: d['Classes'][1].update(CID=P)),
            ("wrong CID", "identity mismatch by role", lambda d: d['Classes'][0].update(CID='0'*32)),
            ("missing class", "exactly two metadata classes", lambda d: d['Classes'].pop()),
            ("extra class", "exactly two metadata classes", lambda d: d['Classes'].append(d['Classes'][0])),
            ("foreign module", "unexpected module name", lambda d: d.update(Name='Foreign')),
            ("swapped roles", "identity mismatch by role", lambda d: (d['Classes'][0].update(CID=C), d['Classes'][1].update(CID=P))),
            ("missing CID", "invalid class CID", lambda d: d['Classes'][0].pop('CID')),
            ("missing classes", "exactly two metadata classes", lambda d: d.pop('Classes')),
            ("wrong category", "unexpected or duplicate class role", lambda d: d['Classes'][0].update(Category='Other')),
        ]
        for label, reason, mutate in cases:
            with self.subTest(label=label):
                data = copy.deepcopy(META)
                mutate(data)
                with self.assertRaisesRegex(ValueError, reason):
                    self.check(json.dumps(data))

    def test_syntax_and_duplicate_keys(self):
        for raw in ('{,}', '[,]', '[1,,]', '{"a":NaN}', '{"a":1,"a":2}', '{"a":1,', SDK + ' garbage'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_sdk_json(raw)
        self.assertEqual(parse_sdk_json(r'{"text":"comma,} and \"quoted\"",}'), {'text':'comma,} and "quoted"'})

    def test_factory_receipts(self):
        cid = f"FACTORY_CIDS {P} {C}\n"
        one = "VST_TTS_HOST_PASS name=MHAC ARTICULUM reload_pass=1 configs=4\n"
        two = one.replace('pass=1','pass=2')
        good = cid + one + cid + two
        verify_factory_receipt(good, P, C)
        for raw in ('', cid + one, good.replace(C, '0'*32), good + cid, good.replace(two, one), good.replace(cid, ''), one + cid + cid + two):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                verify_factory_receipt(raw, P, C)

if __name__ == '__main__':
    unittest.main(verbosity=2)
