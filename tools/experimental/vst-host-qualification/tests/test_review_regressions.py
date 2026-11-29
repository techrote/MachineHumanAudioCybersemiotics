"""Principal-agent regressions for independently identified false-positive risks.

These synthetic report tests are not host execution or an audition witness.
"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
from common import QualificationError
from run import require_specific_negative_refusal


class IndependentReviewRegressions(unittest.TestCase):
    def test_same_stage_unrelated_failure_is_not_negative_control_success(self):
        for host in ("element", "bespoke"):
            for control in ("missing-module", "wrong-class", "malformed-state", "no-signal"):
                with self.subTest(host=host, control=control):
                    report = {"schema_version": 1, "status": "FAIL",
                              "error": "cannot write native session: disk full"}
                    with self.assertRaises(QualificationError):
                        require_specific_negative_refusal(report, host, control)

    def test_identity_refusal_cannot_satisfy_missing_module_control(self):
        report = {"schema_version": 1, "error": "runtime processor CID mismatch"}
        require_specific_negative_refusal(report, "bespoke", "wrong-class")
        with self.assertRaises(QualificationError):
            require_specific_negative_refusal(report, "bespoke", "missing-module")

    def test_error_substrings_cannot_forge_an_expected_refusal(self):
        report = {"schema_version": 1,
                  "error": "Unexpected error, ignoring runtime processor CID mismatch"}
        with self.assertRaises(QualificationError):
            require_specific_negative_refusal(report, "bespoke", "wrong-class")

    def test_missing_report_schema_is_not_accepted(self):
        with self.assertRaises(QualificationError):
            require_specific_negative_refusal(
                {"error": "Exact extracted module path does not exist"},
                "element", "missing-module")


if __name__ == "__main__":
    unittest.main()
