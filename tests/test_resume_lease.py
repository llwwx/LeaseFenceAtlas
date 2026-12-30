"""Regressions for resume lease."""

import json
import unittest
from pathlib import Path

from leasefenceatlas import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"


def example(name="resume_lease"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


class ResumeLeaseTests(unittest.TestCase):
    def test_published_report_and_input_stability(self):
        data = example()
        self.assertEqual(analyze(data, ROOT), example("resume_lease.report"))
        self.assertEqual(data, example())

    def test_stale_acquire_cannot_reset_high_water_mark(self):
        data = example()
        result = analyze(data, ROOT)
        self.assertEqual(result["details"]["violations"][0]["reason"], "nonincreasing_fence")
        self.assertEqual(result["details"]["checkpoint"]["resources"][0]["token"], 8)
        self.assertEqual(data, example())

    def test_every_split_matches_continuous_replay(self):
        initial = {"as_of": 0, "resources": []}
        for name in ("clean", "flagged"):
            events = example(name)["events"]
            whole = analyze({"events": events, "checkpoint": initial}, ROOT)
            for split in range(1, len(events)):
                first = analyze({"checkpoint": initial, "events": events[:split]}, ROOT)
                last = analyze(
                    {"checkpoint": first["details"]["checkpoint"], "events": events[split:]}, ROOT
                )
                self.assertEqual(last["details"]["checkpoint"], whole["details"]["checkpoint"])
                trace = first["details"]["trace"] + last["details"]["trace"]
                self.assertEqual(
                    [v["pass"] for v in trace], [v["pass"] for v in whole["details"]["trace"]]
                )

    def test_release_and_expiry_keep_token_without_owner(self):
        for time, kind in [(2, "release"), (4, "use")]:
            start = example("clean")["events"][0]
            events = [
                start,
                {"time": time, "resource": "r", "owner": "a", "token": 1, "kind": kind},
            ]
            result = analyze({"checkpoint": {"as_of": 0, "resources": []}, "events": events}, ROOT)
            self.assertEqual(
                result["details"]["checkpoint"]["resources"], [{"resource": "r", "token": 1}]
            )

    def test_invalid_or_out_of_order_checkpoints(self):
        start = example()["checkpoint"]
        r = start["resources"][0]
        for snapshot in [
            None,
            {},
            dict(start, as_of=6),
            dict(start, resources=[r, r]),
            dict(start, resources=[dict(r, owner="a")]),
            dict(start, resources=[dict(r, owner="a", expires=4)]),
        ]:
            with self.assertRaises(ValueError):
                analyze(dict(example(), checkpoint=snapshot), ROOT)
