"""Narrow adversarial #838 intake tests; no distribution module is executed."""
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import inspect_tts001_distribution as intake

REQUEST = ROOT.parent / "tts001-distribution-inspection-request.json"

class TTS001IntakeTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(REQUEST.read_text(encoding="utf-8"))
        self.plugin = self.request["plugins"][0]

    def receipt(self):
        identity = "FACTORY_CIDS "+self.plugin["class_id"]+" "+self.plugin["controller_id"]
        return ("\n".join((identity, "VST_TTS_HOST_PASS name=MHAC LOGOS reload_pass=1 configs=4 tail=4294967295 latency=0",
                           identity, "VST_TTS_HOST_PASS name=MHAC LOGOS reload_pass=2 configs=4 tail=4294967295 latency=0"))+"\n").encode()

    def test_request_accepts_only_the_reviewed_source_and_jobs(self):
        intake.validate_request(self.request)
        for key, value in (("source_sha", "a"*40), ("source_tree", "b"*40),
                            ("run_id", 46302923249), ("workflow_path", ".github/workflows/foreign.yml")):
            changed = copy.deepcopy(self.request)
            changed["expected"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                intake.validate_request(changed)
        changed = copy.deepcopy(self.request)
        changed["expected"]["jobs"][0]["id"] += 1
        with self.assertRaises(ValueError):
            intake.validate_request(changed)

    def test_request_rejects_bool_and_changed_parameters(self):
        for location, key in (((), "schema_version"), (("expected",), "run_attempt"),
                               (("artifacts", 0), "manifest_files")):
            changed = copy.deepcopy(self.request)
            target = changed
            for part in location:
                target = target[part]
            target[key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                intake.validate_request(changed)
        for change in ("name", "id"):
            changed = copy.deepcopy(self.request)
            changed["plugins"][0]["parameters"][0][change] = "wrong"
            with self.subTest(change=change), self.assertRaises(ValueError):
                intake.validate_request(changed)

    def test_manifest_requires_complete_membership_bytes_and_hash(self):
        index = {intake.MANIFEST: {"byte_size": 55, "sha256": "a"*64},
                 "MHACLogos.vst3/Contents/a": {"byte_size": 7, "sha256": "b"*64}}
        manifest = {"MHACLogos.vst3/Contents/a": {"bytes": 7, "sha256": "b"*64}}
        intake.compare_payload_manifest(index, manifest, 1)
        changes = [dict(), {"foreign": {"bytes": 7, "sha256": "b"*64}},
                   {"MHACLogos.vst3/Contents/a": {"bytes": 8, "sha256": "b"*64}},
                   {"MHACLogos.vst3/Contents/a": {"bytes": 7, "sha256": "c"*64}},
                   {"MHACLogos.vst3/Contents/a": {"bytes": True, "sha256": "b"*64}},
                   {"MHACLogos.vst3/Contents/a": {"bytes": 7, "sha256": "b"*64, "extra": 0}}]
        for changed in changes:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                intake.compare_payload_manifest(index, changed, 1)

    def test_manifest_rejects_unsafe_names(self):
        for path in ("../escape", "C:/file", "AUX.txt", "a\\b", "a/../b"):
            item = {path: {"bytes": 0, "sha256": "a"*64}}
            with self.subTest(path=path), self.assertRaises(ValueError):
                intake.compare_payload_manifest({}, item, 1)

    def test_actual_factory_receipt_retains_ids_and_both_reloads(self):
        observed = intake.factory_receipt(self.receipt(), self.plugin)
        self.assertEqual([p["reload_pass"] for p in observed["reloads"]], [1, 2])
        self.assertEqual(observed["parameter_ids_asserted_by_pinned_probe"], list(range(2100, 2107)))
        self.assertIn("Not printed", observed["parameter_name_observation"])
        self.assertEqual(observed["probe_source_blob"], intake.FIXED_SOURCE_FILES["tts_sdk_probe.cpp"])

    def test_factory_receipt_rejects_wrong_identity_name_or_order(self):
        raw = self.receipt()
        changes = [raw.replace(self.plugin["class_id"].encode(), b"0"*32),
                   raw.replace(b"name=MHAC LOGOS", b"name=MHAC ARTICULUM"),
                   raw.replace(b"reload_pass=2", b"reload_pass=1"),
                   raw.replace(b"configs=4", b"configs=5"),
                   raw.replace(b"latency=0", b"latency=4294967295")]
        for changed in changes:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                intake.factory_receipt(changed, self.plugin)

    def test_factory_receipt_rejects_extra_or_failed_evidence(self):
        for changed in (self.receipt()+self.receipt(), self.receipt()+b"VST_TTS_HOST_FAIL corrupted\n",
                        b"\n".join(self.receipt().splitlines()[1:])+b"\n"):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                intake.factory_receipt(changed, self.plugin)

    def test_moduleinfo_requires_distinct_correct_roles(self):
        info = {"Name": self.plugin["stem"], "Classes": [
            {"CID": self.plugin["class_id"], "Category": "Audio Module Class"},
            {"CID": self.plugin["controller_id"], "Category": "Component Controller Class"}]}
        intake.verify_metadata_roles(info, self.plugin)
        for mode in ("duplicate_role", "swapped", "wrong_name", "extra"):
            altered = copy.deepcopy(info)
            if mode == "duplicate_role":
                altered["Classes"][1]["Category"] = "Audio Module Class"
            elif mode == "swapped":
                altered["Classes"][0]["CID"], altered["Classes"][1]["CID"] = (
                    altered["Classes"][1]["CID"], altered["Classes"][0]["CID"])
            elif mode == "wrong_name":
                altered["Name"] = "foreign"
            else:
                altered["Classes"].append(copy.deepcopy(altered["Classes"][0]))
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                intake.verify_metadata_roles(altered, self.plugin)

    def test_recursive_sdk_status_refuses_dirty_missing_duplicate_or_foreign(self):
        pins = self.request["sdk_pins"]
        lines = [sha+" "+name+" (pinned)" for name, sha in pins.items() if name != "root"]
        value = "\n".join(lines)
        intake.verify_recursive_sdk(value, pins)
        for changed in ("+"+value, "\n".join(lines[1:]), value+"\n"+lines[0],
                        value.replace(lines[0][:40], "0"*40)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                intake.verify_recursive_sdk(changed, pins)

    def test_provenance_resource_hash_and_parameter_ids_are_actual(self):
        item = self.request["artifacts"][0]
        provenance = {"schema": 1, "source_sha": intake.SOURCE_SHA, "source_tree": intake.SOURCE_TREE,
                      "platform": "Linux", "frozen_predecessor": self.request["frozen_predecessor"],
                      "sdk_version": "3.8.0 build 66", "sdk_pins": self.request["sdk_pins"],
                      "sdk_recursive_status": "\n".join(sha+" "+name for name, sha in
                          self.request["sdk_pins"].items() if name != "root"), "components": {}}
        index = {}
        for plugin in self.request["plugins"]:
            resources = {name: "a"*64 for name in ("LICENSE.txt", "SDK-LOCK.txt", plugin["ui"])}
            provenance["components"][plugin["stem"]] = {
                "processor_cid": plugin["class_id"], "controller_cid": plugin["controller_id"],
                "original_parameter_ids": [int(p["id"]) for p in plugin["parameters"]], "resources": resources}
            for name, sha in resources.items():
                index[plugin["bundle"]+"/Contents/Resources/"+name] = {"byte_size": 5, "sha256": sha}
        intake.verify_provenance(provenance, self.request, item, index)
        for mutation in ("hash", "ids", "source", "platform"):
            altered = copy.deepcopy(provenance)
            component = altered["components"][self.plugin["stem"]]
            if mutation == "hash":
                component["resources"]["LICENSE.txt"] = "b"*64
            elif mutation == "ids":
                component["original_parameter_ids"][0] = True
            elif mutation == "source":
                altered["source_sha"] = "0"*40
            else:
                altered["platform"] = "Windows"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                intake.verify_provenance(altered, self.request, item, index)

    def test_outer_duplicate_names_have_fixed_inner_locations(self):
        self.assertEqual(intake.outer_duplicate_target("module-specimens/a.wav"), "ModuleSpecimens/a.wav")
        self.assertEqual(intake.outer_duplicate_target("preset-bank/a/b.vstpreset"), "Presets/a/b.vstpreset")
        self.assertEqual(intake.outer_duplicate_target("specimens/comparative-corpus.tsv"),
                         "Specimens/comparative-corpus.tsv")
        self.assertIsNone(intake.outer_duplicate_target("foreign/file.wav"))

    def test_expansion_is_refused_before_any_payload_read(self):
        fake = mock.Mock()
        fake.infolist.return_value = [mock.Mock(file_size=intake.MAX_EXPANDED+1)]
        with mock.patch.object(intake.package, "inventory") as decoder:
            with self.assertRaises(ValueError):
                intake.bounded_inventory(fake)
            decoder.assert_not_called()

if __name__ == "__main__":
    unittest.main()
