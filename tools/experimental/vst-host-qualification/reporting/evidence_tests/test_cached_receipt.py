"""Regression witnesses for the real merged Element cache receipt representation."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
SPEC=importlib.util.spec_from_file_location("inspect_artifacts",ROOT/"inspect_artifacts.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
INFRA="d"*40

def fixture():
    pin={"sha":"1"*40,"tree":"2"*40,"dependencies":{"juce":{"sha":"3"*40,"tree":"4"*40}}}
    reviewed={"infrastructure_sha":INFRA,"executable_sha256":"a"*64,"adapter_source_sha256":"b"*64,
              "cache_key":"c"*64,
              "adapter_files":{name:"e"*64 for name in ("README.md","build.py","inject.cmake","main.cpp","target.cmake")},
              "generated_overrides":{"mhac-overrides/datapath.cpp":"f"*64}}
    clean=lambda p:{"sha":p["sha"],"tree":p["tree"],"untracked_payload":{},"tracked_diff_sha256":MODULE.sha256(b'""')}
    build={key:copy.deepcopy(value) for key,value in reviewed.items() if key!="infrastructure_sha"}
    build.update({"host":"element","status":"PASS","cache_reused":True,"source_sha":pin["sha"],
                  "source_tree":pin["tree"],"dependencies":pin["dependencies"],
                  "build_process":{"returncode":0,"timed_out":False,"command":["python","build.py"],
                                   "elapsed_seconds":600.0,"log":"host-build.log"},
                  "source_checkout_verification":{"host":clean(pin),"dependencies":{"juce":clean(pin["dependencies"]["juce"])}}})
    return build,reviewed,pin

class CachedReceiptTests(unittest.TestCase):
    def test_complete_merged_receipt_is_explicitly_scoped_to_target(self):
        result=MODULE.verify_merged_cache_receipt(*fixture(),INFRA)
        self.assertEqual(result["kind"],"merged-cache")
        self.assertFalse(result["standalone_receipt_present"])
        self.assertEqual(result["target_infrastructure_sha"],INFRA)
        self.assertTrue(result["historical_build_process_retained"])

    def test_missing_digest_and_other_target_are_refused(self):
        build,reviewed,pin=fixture()
        build.pop("executable_sha256")
        with self.assertRaisesRegex(ValueError,"identity differs"):
            MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)
        with self.assertRaisesRegex(ValueError,"target differs"):
            MODULE.verify_merged_cache_receipt(*fixture(),"5"*40)

    def test_fresh_or_failed_build_cannot_claim_cached_representation(self):
        for changes in ({"cache_reused":False},{"status":"FAIL"},{"host":"bespoke"}):
            build,reviewed,pin=fixture();build.update(changes)
            with self.subTest(changes=changes),self.assertRaisesRegex(ValueError,"cache hit"):
                MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)

    def test_substituted_adapter_or_generated_input_is_refused(self):
        for field in ("adapter_files","generated_overrides"):
            build,reviewed,pin=fixture()
            build[field][next(iter(build[field]))]="0"*64
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,"identity differs"):
                MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)

    def test_dirty_missing_or_wrong_checkout_provenance_is_refused(self):
        for kind in ("dirty","untracked","wrong-pin","missing"):
            build,reviewed,pin=fixture()
            check=build["source_checkout_verification"]["dependencies"]["juce"]
            if kind=="dirty":check["tracked_diff_sha256"]="0"*64
            elif kind=="untracked":check["untracked_payload"]={"injected.cpp":"a"*64}
            elif kind=="wrong-pin":check["sha"]="0"*40
            else:build["source_checkout_verification"]["dependencies"].clear()
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)

    def test_cache_label_is_not_confused_with_the_receipt_digest(self):
        build,reviewed,pin=fixture()
        reviewed["cache_key"]="mhac-host-v1-linux-x86_64-element-"+reviewed["cache_key"]
        build["cache_key"]=reviewed["cache_key"]
        with self.assertRaisesRegex(ValueError,"cache key invalid"):
            MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)

    def test_missing_failed_or_unbounded_historical_process_is_refused(self):
        for changes in (None,{"returncode":1},{"timed_out":True},{"command":[]},
                        {"elapsed_seconds":float("inf")},{"elapsed_seconds":False},{"log":""}):
            build,reviewed,pin=fixture()
            if changes is None:build.pop("build_process")
            else:build["build_process"].update(changes)
            with self.subTest(changes=changes),self.assertRaisesRegex(ValueError,"historical"):
                MODULE.verify_merged_cache_receipt(build,reviewed,pin,INFRA)

if __name__=="__main__":
    unittest.main()
