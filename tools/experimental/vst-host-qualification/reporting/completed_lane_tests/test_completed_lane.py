"""Adversarial identity/state checks for one completed-lane diagnostic."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inspect_completed_lane as reader

REQUEST_PATH = Path(__file__).resolve().parents[2] / "completed-lane-inspection-request.json"

def fixture():
    request = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
    response = {"total_count": 5, "jobs": []}
    for entry in request["reviewed_jobs"]:
        selected = entry["id"] == request["selected"]["job_id"]
        admission = entry["role"] == "admission"
        response["jobs"].append({"id": entry["id"], "name": entry["name"],
                                 "run_id": request["expected"]["run_id"],
                                 "status": "completed" if selected or admission else "in_progress",
                                 "conclusion": request["selected"]["conclusion"] if selected else
                                               "success" if admission else None})
    return request, response

class CompletedLaneTests(unittest.TestCase):
    def test_one_exact_completed_lane_does_not_finalize_other_jobs(self):
        request, response = fixture()
        observed = reader.verify_job_inventory(response, request)
        self.assertEqual(sum(item["artifact_inspected"] for item in observed), 1)
        self.assertEqual(sum(item["status"] == "in_progress" for item in observed), 3)
        self.assertTrue(next(item for item in observed if item["id"] == request["selected"]["job_id"])["artifact_inspected"])

    def test_selected_unfinished_or_changed_conclusion_is_refused(self):
        original, _ = fixture()
        opposite = "success" if original["selected"]["conclusion"] == "failure" else "failure"
        for status, conclusion in (("in_progress", None), ("completed", opposite)):
            request, response = fixture()
            selected = next(job for job in response["jobs"] if job["id"] == request["selected"]["job_id"])
            selected.update(status=status, conclusion=conclusion)
            with self.subTest(status=status), self.assertRaises(ValueError):
                reader.verify_job_inventory(response, request)

    def test_missing_extra_substituted_and_wrong_run_jobs_are_refused(self):
        for variant in ("missing", "extra", "name", "run"):
            request, response = fixture()
            if variant == "missing":
                response["jobs"].pop()
                response["total_count"] -= 1
            elif variant == "extra":
                response["jobs"].append(dict(response["jobs"][0], id=999))
                response["total_count"] += 1
            elif variant == "name":
                response["jobs"][0]["name"] = "unreviewed worker"
            else:
                response["jobs"][0]["run_id"] += 1
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                reader.verify_job_inventory(response, request)

    def test_admission_failure_and_contradictory_other_state_are_refused(self):
        for variant in ("admission", "unfinished-conclusion", "completed-no-conclusion"):
            request, response = fixture()
            if variant == "admission":
                response["jobs"][0]["conclusion"] = "failure"
            else:
                other = next(job for job in response["jobs"] if job["status"] == "in_progress")
                if variant == "unfinished-conclusion":
                    other["conclusion"] = "failure"
                else:
                    other["status"] = "completed"
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                reader.verify_job_inventory(response, request)

    def test_request_cannot_select_foreign_slot_artifact_name_or_unsafe_case(self):
        for variant in ("slot", "artifact-name", "case", "duplicate-id"):
            request, _ = fixture()
            if variant == "slot":
                request["selected"]["host"] = "bespoke" if request["selected"]["host"] == "element" else "element"
            elif variant == "artifact-name":
                request["selected"]["artifact_name"] += "-other"
            elif variant == "case":
                request["selected"]["case_ids"] = ["../profile"]
            else:
                request["reviewed_jobs"][1]["id"] = request["reviewed_jobs"][0]["id"]
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                reader.validate_request(request)

    def test_other_completed_failure_is_observed_without_inspection_credit(self):
        request, response = fixture()
        other = next(job for job in response["jobs"] if job["status"] == "in_progress")
        other.update(status="completed", conclusion="failure")
        observed = reader.verify_job_inventory(response, request)
        item = next(job for job in observed if job["id"] == other["id"])
        self.assertEqual(item["conclusion"], "failure")
        self.assertFalse(item["artifact_inspected"])

    def test_boolean_schema_and_attempt_cannot_impersonate_integer_identity(self):
        for location, key in (("request", "schema_version"), ("expected", "run_attempt")):
            request, _ = fixture()
            target = request if location == "request" else request["expected"]
            target[key] = True
            with self.subTest(location=location), self.assertRaises(ValueError):
                reader.validate_request(request)

if __name__ == "__main__":
    unittest.main()
