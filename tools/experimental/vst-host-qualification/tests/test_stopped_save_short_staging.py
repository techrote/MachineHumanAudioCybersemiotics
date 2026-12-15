"""Exercise the #842 loading prerequisite without native execution credit."""
import importlib
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
pair = importlib.import_module("check_stopped_save_pair")
staging = importlib.import_module("stage_stopped_save_pair")


class ShortStaging(unittest.TestCase):
    def test_arm_paths_are_distinct_and_equal_length(self):
        # Exercise the same parent shape as run(), not a nested temporary root.
        parent = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()).resolve()
        root, arms = staging.staged_arms(parent)
        self.addCleanup(shutil.rmtree, root)
        self.assertNotEqual(arms[0][1], arms[1][1])
        self.assertEqual(staging.windows_units(arms[0][1]), staging.windows_units(arms[1][1]))
        # Fail before the expensive native build if the actual requested paths
        # cannot satisfy the existing comparator's UTF-16 binary-path limit.
        fixture_root = Path(__file__).resolve().parents[1]
        request = json.loads((fixture_root / "stopped-save-841-request.json").read_text(encoding="utf-8"))
        for rel in request["platforms"]["windows-x64"]["cases"]:
            manifest = json.loads((fixture_root / rel).read_text(encoding="utf-8"))
            lengths = []
            for label, arm, _ in arms:
                binary = (arm / "campaign" / manifest["case_id"] / "input" /
                          "distribution" / manifest["bundle_path"] / manifest["module_binary"])
                units = staging.windows_units(binary)
                lengths.append(units)
                self.assertLessEqual(units, staging.MAX_BINARY_PATH, f"{label}: {binary} ({units} UTF-16 units)")
            self.assertEqual(*lengths)

    def test_overlong_staging_root_is_refused(self):
        parent = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()).resolve()
        with tempfile.TemporaryDirectory(dir=parent) as d:
            long_parent = Path(d) / ("x" * 56)
            long_parent.mkdir()
            with self.assertRaisesRegex(ValueError, "runner temp root is too long"):
                staging.staged_arms(long_parent)

    def test_no_payload_or_isolated_preferences_export(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(set(staging.ignore_payload(d, ["distribution", "isolated", "outer",
                "actions-artifact.zip", "acquisition.json", "adapter.json"])), staging.EXCLUDED)

    def test_runtime_gate_accepts_matched_identity_and_refuses_placeholders_and_long_paths(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            case = next(iter(pair.CASES))
            fixture_root = Path(__file__).resolve().parents[1]
            request = json.loads((fixture_root / "stopped-save-841-request.json").read_text(encoding="utf-8"))
            manifests = [json.loads((fixture_root / rel).read_text(encoding="utf-8"))
                         for rel in request["platforms"]["windows-x64"]["cases"]]
            manifest = next(m for m in manifests if m["case_id"] == case)
            folder = base / "campaign" / case
            (folder / "input").mkdir(parents=True)
            (folder / "save").mkdir()
            stage = r"D:\a\_temp\m842-a1\of"
            bundle = stage + r"\campaign\a.vst3"
            binary = bundle + r"\Contents\x86_64-win\a.vst3"
            plugin = manifest["plugin"]
            acq = {"status":"PASS", "case_id":case, "module_path":bundle, "module_binary":binary,
                   "module_binary_sha256":manifest["payload"][manifest["module_binary"]],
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
