"""Synthetic cache API: scope mistakes must never cause a DELETE."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "maintenance"))
from retire_legacy_caches import APIError, REFS, Refusal, retire, selected


def cache(identity=1, host="bespoke", ref=REFS[0], suffix="a" * 64):
    return {"id": identity, "key": f"mhac-host-v1-linux-x86_64-{host}-{suffix}", "ref": ref}


class FakeAPI:
    def __init__(self, entries, deny=False, retain=False):
        self.entries, self.calls, self.deny, self.retain = copy.deepcopy(entries), [], deny, retain

    def inventory(self):
        return copy.deepcopy(self.entries)

    def request(self, method, path):
        self.calls.append((method, path))
        if self.deny:
            raise APIError(403, method)
        if not self.retain:
            identity = int(path.rsplit("/", 1)[1])
            self.entries = [entry for entry in self.entries if entry["id"] != identity]
        return 204


class CacheRetirementTests(unittest.TestCase):
    def test_exact_host_key_and_ref_scope_excludes_all_near_matches(self):
        targets = [cache(1), cache(2, ref=REFS[1])]
        others = [cache(3, host="element"), cache(4, ref="refs/heads/main"),
                  cache(5, ref="refs/pull/833/merge"), cache(6, suffix="a" * 63),
                  cache(7, suffix="a" * 64 + "-extra"), cache(8, suffix="a" * 64 + "\n")]
        self.assertTrue(all(selected(entry) for entry in targets))
        self.assertFalse(any(selected(entry) for entry in others))
        api, receipt = FakeAPI(targets + others), {"deletions": []}
        retire(api, receipt, lambda: None, True)
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual([int(path.rsplit("/", 1)[1]) for _, path in api.calls], [1, 2])
        self.assertEqual(api.entries, others)

    def test_inventory_only_never_deletes_and_denied_write_never_escalates(self):
        api, receipt = FakeAPI([cache()]), {"deletions": []}
        retire(api, receipt, lambda: None, False)
        self.assertEqual(api.calls, [])
        self.assertEqual(receipt["status"], "SKIP")
        api, receipt = FakeAPI([cache(), cache(2)], deny=True), {"deletions": []}
        with self.assertRaises(APIError):
            retire(api, receipt, lambda: None, True)
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(receipt["deletions"][0]["http_status"], 403)

    def test_delete_response_alone_cannot_claim_verified_removal(self):
        api, receipt = FakeAPI([cache()], retain=True), {"deletions": []}
        with self.assertRaises(Refusal):
            retire(api, receipt, lambda: None, True)
        self.assertEqual(receipt["remaining_selected"], [cache()])
        self.assertNotEqual(receipt.get("status"), "PASS")
