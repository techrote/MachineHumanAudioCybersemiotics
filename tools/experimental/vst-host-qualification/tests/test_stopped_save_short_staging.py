"""Exercise the #842 loading prerequisite without native execution credit."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
pair = importlib.import_module("check_stopped_save_pair")
staging = importlib.import_module("stage_stopped_save_pair")


class ShortStaging(unittest.TestCase):
    def test_arm_paths_are_distinct_and_equal_length(self):
        with tempfile.TemporaryDirectory() as d:
            _, arms = staging.staged_arms(d)
            self.assertNotEqual(arms[0][1], arms[1][1])
            self.assertEqual(staging.windows_units(arms[0][1]), staging.windows_units(arms[1][1]))

    def test_no_payload_or_isolated_preferences_export(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(set(staging.ignore_payload(d, ["distribution", "isolated", "outer",
                "actions-artifact.zip", "acquisition.json", "adapter.json"])), staging.EXCLUDED)

    def test_runtime_gate_accepts_matched_identity_and_refuses_placeholders_and_long_paths(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            case = next(iter(pair.CASES))
            cid = pair.CASES[case][1]
            folder = base / "campaign" / case
            (folder / "input").mkdir(parents=True)
            (folder / "save").mkdir()
            stage = r"D:\a\_temp\m842-a1\of"
            bundle = stage + r"\campaign\a.vst3"
            binary = bundle + r"\Contents\x86_64-win\a.vst3"
            plugin = {"class_id": cid, "controller_id": "controller", "name": "Golden Receipt",
                      "type": "instrument"}
            acq = {"status":"PASS", "case_id":case, "module_path":bundle, "module_binary":binary,
                   "module_binary_sha256":"e" * 64,
                   "identity":{"artifact_id":15341395096,"run_id":46338168411,"source_sha":pair.SOURCE,
                               "github_digest":"sha256:" + pair.ARTIFACT}}
            report = {"case_id":case,"invocation_id":"1","host":"element","phase":"save",
                      "plugin":plugin,"loaded_module_path":binary,"checks":{"identity":{"status":"PASS"}}}
            def put(rel, value):
                (folder / rel).write_text(json.dumps(value),encoding="utf-8")
            put("input/acquisition.json",acq)
            put("save/case.json",{"case_id":case,"invocation_id":"1","plugin":plugin})
            put("save/adapter.json",report)
            self.assertEqual(pair.classify_load(base,case,stage)["status"],"PASS")
            report["checks"]["identity"]["status"] = "BLOCKED"
            report["error"] = "Element substituted a missing-plugin placeholder"
            put("save/adapter.json",report)
            self.assertIn("placeholder",pair.classify_load(base,case,stage)["reason"])
            acq["module_binary"] = stage + "\\" + "a" * 220
            put("input/acquisition.json",acq)
            self.assertIn("short staging path",pair.classify_load(base,case,stage)["reason"])

if __name__ == "__main__":
    unittest.main()
