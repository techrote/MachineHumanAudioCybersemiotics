"""Adversarial selection of already authenticated native crash-text evidence."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inspect_artifacts as core
import inspect_completed_lane as lane

CASE = "reviewed-case"
NAME = "crash_2026-11-29_20-32.txt"

def document(scope="startup", *, platform="linux-x86_64", raw=b"native stack text\n", source_size=None):
    prefix = "/home/runner/work/repo/host-evidence/" if platform == "linux-x86_64" else "D:/a/repo/host-evidence/"
    source_size = len(raw) if source_size is None else source_size
    entry = {"source_name": NAME, "path": prefix+scope+"/native-crash/"+NAME,
             "retained_bytes": len(raw), "source_size": source_size,
             "sha256": hashlib.sha256(raw).hexdigest(), "status": "RETAINED",
             "truncated": source_size > len(raw),
             "sha256_scope": "retained-prefix" if source_size > len(raw) else "complete-file"}
    collection = {"schema_version": 1, "status": "PASS",
                  "source_directory": prefix+scope+"/isolated/bespoke",
                  "qualification_status_unchanged": True, "files": [entry], "retained_bytes": len(raw)}
    return collection, {scope+"/native-crash/"+NAME: raw}

def archive(collections, payload):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_STORED) as z:
        for scope, collection in collections.items():
            z.writestr(scope+"/native-crash/collection.json", json.dumps(collection).encode())
        for name, raw in payload.items():
            z.writestr(name, raw)
    data.seek(0)
    return zipfile.ZipFile(data)

class NativeCrashSelectionTests(unittest.TestCase):
    def setUp(self):
        core.END = time.monotonic()+60

    def select(self, collections, payload, platform="linux-x86_64", cases=None):
        with archive(collections, payload) as z:
            inventory = core.validate_archive(z)
            return lane.native_crash_diagnostic_members(
                z, inventory, [CASE] if cases is None else cases, platform)

    def test_actual_collector_shape_selects_exact_text_on_both_platforms(self):
        for platform in ("linux-x86_64", "windows-x64"):
            collection, payload = document(platform=platform)
            selected, observed = self.select({"startup": collection}, payload, platform)
            self.assertEqual(selected, ["startup/native-crash/"+NAME])
            self.assertEqual(observed["selected_bytes"], len(next(iter(payload.values()))))
            self.assertTrue(observed["qualification_status_unchanged"])
            self.assertEqual(observed["omitted"], [])

    def test_orphan_crash_files_and_profiles_are_not_selected(self):
        payload = {"startup/native-crash/"+NAME: b"text",
                   "campaign/foreign/save/native-crash/"+NAME: b"foreign"}
        selected, observed = self.select({}, payload)
        self.assertEqual(selected, [])
        self.assertEqual(observed["selected_file_count"], 0)
        # The unchanged archive boundary refuses excluded profiles even before
        # the narrower crash-text selector receives an authenticated inventory.
        payload["startup/isolated/bespoke/"+NAME] = b"private"
        with self.assertRaisesRegex(ValueError, "isolated profile unexpectedly present"):
            self.select({}, payload)

    def test_tampered_hash_size_or_absent_member_is_refused(self):
        original, payload = document()
        for mode in ("hash", "size", "missing"):
            changed = copy.deepcopy(original)
            altered_payload = dict(payload)
            if mode == "hash":
                changed["files"][0]["sha256"] = "a"*64
            elif mode == "size":
                changed["files"][0]["source_size"] += 1
                changed["files"][0]["retained_bytes"] += 1
            else:
                altered_payload = {}
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.select({"startup": changed}, altered_payload)

    def test_source_and_destination_cannot_cross_phase_or_escape(self):
        original, payload = document("campaign/"+CASE+"/save")
        for mode in ("source", "destination", "traversal"):
            changed = copy.deepcopy(original)
            if mode == "source":
                changed["source_directory"] = changed["source_directory"].replace("/save/", "/restore/")
            elif mode == "destination":
                changed["files"][0]["path"] = changed["files"][0]["path"].replace("/save/", "/restore/")
            else:
                changed["files"][0]["path"] = changed["files"][0]["path"].replace(
                    "/native-crash/", "/native-crash/../native-crash/")
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.select({"campaign/"+CASE+"/save": changed}, payload)

    def test_foreign_unsafe_and_duplicate_names_are_refused(self):
        original, payload = document()
        for name in ("private.txt", "crash_../../escape.txt", "crash_2026-11-29_20-32.txt.extra"):
            changed = copy.deepcopy(original)
            changed["files"][0]["source_name"] = name
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.select({"startup": changed}, payload)
        changed = copy.deepcopy(original)
        changed["files"].append(copy.deepcopy(changed["files"][0]))
        changed["retained_bytes"] *= 2
        with self.assertRaises(ValueError):
            self.select({"startup": changed}, payload)

    def test_prefix_is_labelled_and_false_truncation_types_are_refused(self):
        collection, payload = document(raw=b"bounded prefix", source_size=100)
        selected, observed = self.select({"startup": collection}, payload)
        self.assertEqual(len(selected), 1)
        self.assertEqual(observed["files"][0]["sha256_scope"], "retained-prefix")
        self.assertTrue(observed["files"][0]["truncated"])
        for key, value in (("truncated", 1), ("source_size", True), ("retained_bytes", False),
                           ("sha256_scope", "complete-file")):
            changed = copy.deepcopy(collection)
            changed["files"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.select({"startup": changed}, payload)

    def test_file_count_bound_preserves_explicit_omissions(self):
        collections, payload = {}, {}
        scopes = ["campaign/"+CASE+"/"+phase for phase in
                  ("save", "restore", "negative/missing-module", "negative/wrong-class",
                   "negative/malformed-state", "negative/no-signal")]
        for scope in scopes:
            collection, one = document(scope)
            entry = collection["files"][0]
            collection["files"] = []
            collection["retained_bytes"] = 0
            for i in range(8):
                name = "crash_2026-11-29_20-%02d.txt" % i
                altered = copy.deepcopy(entry)
                altered["source_name"] = name
                altered["path"] = altered["path"].replace(NAME, name)
                collection["files"].append(altered)
                collection["retained_bytes"] += altered["retained_bytes"]
                payload[scope+"/native-crash/"+name] = next(iter(one.values()))
            collections[scope] = collection
        selected, observed = self.select(collections, payload)
        self.assertEqual(len(selected), 32)
        self.assertEqual(len(observed["omitted"]), 16)
        self.assertTrue(all(item["preserved_in_authenticated_input"] for item in observed["omitted"]))

    def test_refused_collection_entries_never_select_a_file(self):
        collection, payload = document()
        collection["files"] = [{"source_name": NAME, "status": "REFUSED", "reason": "native source was a symlink"}]
        collection["retained_bytes"] = 0
        selected, observed = self.select({"startup": collection}, payload)
        self.assertEqual(selected, [])
        self.assertEqual(observed["files"][0]["retained_file_count"], 0)
        altered = copy.deepcopy(collection)
        altered["schema_version"] = True
        with self.assertRaises(ValueError):
            self.select({"startup": altered}, payload)

if __name__ == "__main__":
    unittest.main()
