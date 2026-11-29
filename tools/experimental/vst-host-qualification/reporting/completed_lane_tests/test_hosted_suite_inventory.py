"""Exact hosted suite-inventory boundaries; no host execution or qualification."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inspect_artifacts as core
import inspect_completed_lane as lane


class HostedSuiteInventoryTests(unittest.TestCase):
    def test_historical_two_suite_requests_keep_their_exact_counts(self):
        for sequence, counts in ((7, [42, 7]), (8, [42, 9]), (9, [42, 11])):
            self.assertEqual(core.validate_hosted_test_inventory(counts, sequence), counts)
        with self.assertRaises(ValueError):
            core.validate_hosted_test_inventory([42, 11, 9], 9)

    def test_campaign10_and11_require_all_three_reviewed_suites_in_order(self):
        for sequence in (10, 11):
            self.assertEqual(core.validate_hosted_test_inventory([52, 11, 9], sequence), [52, 11, 9])
            for counts in ([52, 11], [52, 11, 6], [52, 9, 11], [42, 11, 9], [52, 11, 9, 1]):
                with self.subTest(counts=counts, sequence=sequence), self.assertRaises(ValueError):
                    core.validate_hosted_test_inventory(counts, sequence)

    def test_types_and_overflow_cannot_impersonate_counts_or_sequence(self):
        for counts, sequence in (([52, 11, True], 10), ([52, 11, 9.0], 10),
                                 ([52, 11, 9], True), ([52, 11, 9], 10.0),
                                 (None, 10), ([0, 11], 9), ([10001, 11], 9)):
            with self.subTest(counts=counts, sequence=sequence), self.assertRaises(ValueError):
                core.validate_hosted_test_inventory(counts, sequence)

    def test_actual_job_log_requires_exact_suites_and_preserves_skips(self):
        lines = ["2026-11-29T00:00:00Z ##[group]GITHUB_TOKEN Permissions",
                 "2026-11-29T00:00:00Z Actions: read",
                 "2026-11-29T00:00:00Z Contents: read",
                 "2026-11-29T00:00:00Z Metadata: read",
                 "2026-11-29T00:00:00Z ##[endgroup]"]
        for count, outcome in ((52, "OK"), (11, "OK"), (9, "OK (skipped=1)")):
            lines += ["2026-11-29T00:00:00Z Ran %d tests in 0.001s" % count,
                      "2026-11-29T00:00:00Z " + outcome]
        raw = ("\n".join(lines) + "\n").encode("utf-8")
        observed = core.inspect_job_log(raw, [52, 11, 9])
        self.assertEqual(observed["suites"][-1]["skipped"], 1)
        self.assertEqual(observed["suites"][-1]["executed_test_methods"], 8)
        with self.assertRaises(ValueError):
            core.inspect_job_log(raw, [52, 11])
        with self.assertRaises(ValueError):
            core.inspect_job_log(raw.replace(b"Contents: read", b"Contents: write"), [52, 11, 9])


    def test_graphical_selection_excludes_profiles_aliases_and_unrelated_files(self):
        names = {
            "startup-display/graphical-session.json", "startup-display/window-manager.log",
            "startup-display/probe-000.log", "startup-display/isolated/private.log",
            "startup-display/probe-000.log.extra", "other/probe-000.log",
            "campaign-display/command.log", "campaign-display/openbox-rc.xml",
            "campaign-display/probe-001.log", "campaign-display/isolated/home/file",
        }
        selected, counts = lane.graphical_diagnostic_members(dict.fromkeys(names, {}))
        self.assertEqual(set(selected), {
            "startup-display/graphical-session.json", "startup-display/window-manager.log",
            "startup-display/probe-000.log", "campaign-display/command.log",
            "campaign-display/openbox-rc.xml", "campaign-display/probe-001.log"})
        self.assertEqual(counts["startup-display"]["available_probe_logs"], 1)

    def test_graphical_probe_console_selection_is_bounded_and_explicit(self):
        names = {"campaign-display/probe-%03d.log" % number: {} for number in range(100)}
        selected, counts = lane.graphical_diagnostic_members(names)
        self.assertEqual(len(selected), 16)
        self.assertEqual(selected[:8], ["campaign-display/probe-%03d.log" % n for n in range(8)])
        self.assertEqual(selected[-8:], ["campaign-display/probe-%03d.log" % n for n in range(92, 100)])
        self.assertEqual(counts["campaign-display"]["available_probe_logs"], 100)
        self.assertEqual(counts["campaign-display"]["selected_probe_logs"], 16)


if __name__ == "__main__":
    unittest.main()
