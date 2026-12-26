#!/usr/bin/env python3
"""The agent times of a lot: python3 skills/process/hooks/test_times.py"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
from test_hooks import HookCase  # noqa: E402


def at(clock):
    return f"2026-01-05T{clock}:00Z"


class Times(HookCase):
    script = HOOKS / "state.py"

    def setUp(self):
        super().setUp()
        self.state = self.tmp / "state.md"

    def lot(self, name):
        report = self.tmp / name
        report.mkdir()
        return report

    def write(self, *lines):
        L.write_text(self.state, "\n".join(("mode: run", "planned: 2 (+0)", *lines)) + "\n")

    def tick(self, *lines):
        self.write(*lines)
        self.expect("pass", self.script, args=["tick", str(self.state)])

    def count(self, *reports):
        """The lines printed after the counter."""
        self.expect("pass", self.script, args=["count", str(self.state), *map(str, reports)])
        return self.out.splitlines()[1:]

    def test_a_finished_issue_shows_each_role_and_the_total(self):
        report = self.lot("issue-7")
        for phase, agent, since, until in (
                ("contract", "builder", "08:00", "08:10"),
                ("contract-review", "contract-reviewer", "08:10", "08:15"),
                ("build-1", "builder", "08:15", "08:35"),
                ("pack-1", "shipper", "08:35", "08:36"),
                ("review-1", "reviewer", "08:36", "08:42"),
                ("ship-1", "builder", "08:42", "08:45"),
                ("review-2", "reviewer", "08:46", "08:50"),
                ("deliver", "shipper", "08:50", "08:52")):
            self.tick(f"slot 1: #7 {phase} skillead:loop-{agent} since {at(since)} until {at(until)} — {report}")
        self.write(f"queued: #7 !12 ab12cd3 merge skillead:loop-mechanic since {at('08:52')} until {at('09:01')} — {report}",
                   f"done: #7 ✅ merged (!12) — {report}")
        self.assertEqual(self.count(report), [
            "issue-7: agent time 1:00:00, pauses included",
            "- Builder: 0:33:00",
            "- Contract reviewer: 0:05:00",
            "- Shipper: 0:03:00",
            "- Reviewer: 0:10:00",
            "- Mechanic: 0:09:00"])

    def test_the_closing_shows_every_issue_with_its_last_phase(self):
        report, blocked, closing = self.lot("issue-7"), self.lot("issue-8"), self.lot("closing")
        self.tick(f"slot 1: #7 contract skillead:loop-builder since {at('08:00')} until {at('08:12')} — {report}")
        self.tick(f"slot 2: #8 contract skillead:loop-builder since {at('09:00')} until {at('09:20')} — {blocked}")
        self.write(f"slot 1: #closing pack skillead:loop-shipper since {at('11:00')} until {at('11:40')} — {closing}",
                   f"slot 2: #8 review-1 skillead:loop-reviewer since {at('09:20')} until {at('09:27')} — {blocked}",
                   f"done: #7 ✅ merged (!12) — {report}",
                   f"done: #8 ❌ failed → re-queued — {blocked}")
        self.assertEqual(self.count(report, blocked), [
            "issue-7: agent time 0:12:00, pauses included",
            "- Builder: 0:12:00",
            "issue-8: agent time 0:27:00, pauses included",
            "- Builder: 0:20:00",
            "- Reviewer: 0:07:00"])
        self.assertFalse((closing / "times.md").exists())

    def test_a_stopped_phase_stays_incomplete_after_the_resume(self):
        report = self.lot("issue-7")
        self.tick(f"slot 1: #7 contract skillead:loop-builder since {at('08:00')} until {at('08:10')} — {report}")
        self.write(f"slot 1: #7 build-1 skillead:loop-builder since {at('08:10')} — {report}")
        self.assertEqual(self.count(report), [
            "issue-7: agent time 0:10:00 (partial), pauses included",
            "- Builder: 0:10:00, incomplete"])
        self.write(f"slot 1: #7 build-1 skillead:loop-builder since {at('12:00')} until {at('12:25')} — {report}")
        self.assertEqual(self.count(report), [
            "issue-7: agent time 0:35:00 (partial), pauses included",
            "- Builder: 0:35:00, incomplete"])

    def test_the_record_lists_each_run_with_its_start_and_end(self):
        report, other = self.lot("issue-7"), self.lot("issue-8")
        tick = ["tick", str(self.state)]

        self.tick(f"slot 1: #7 build-1 skillead:loop-builder since {at('08:00')} — {report}")
        self.expect("pass", self.script, args=tick)
        self.assertIn("\U0001F422", L.read_text(self.state))
        L.write_text(self.state, L.read_text(self.state).replace(f" — {report}", f" until {at('09:00')} — {report}"))
        self.expect("pass", self.script, args=tick)
        L.write_text(self.state, L.read_text(self.state).replace(f" until {at('09:00')}", ""))
        self.expect("pass", self.script, args=tick)
        L.write_text(self.state, L.read_text(self.state).replace(f" — {report}", f" until {at('09:30')} — {report}"))
        self.expect("pass", self.script, args=tick)
        reviewed = f"slot 2: #8 review-1 skillead:loop-reviewer since {at('07:00')} until {at('07:07')} — {other}"
        L.append_line(self.state, reviewed)
        self.expect("pass", self.script, args=tick)
        self.expect("pass", self.script, args=tick)
        self.assertEqual(L.read_text(report / "times.md"),
                         "# Agent times of issue #7: start → end of each phase, UTC, pauses included\n"
                         f"- Builder, build-1: {at('08:00')} → {at('09:30')}\n")
        self.assertIn(f"- Reviewer, review-1: {at('07:00')} → {at('07:07')}", L.lines(other / "times.md"))
        self.assertIn(reviewed, L.lines(self.state))
        self.assertFalse((other / "slowness.md").exists())

    def test_missing_or_wrong_times_are_incomplete_never_zero(self):
        upgraded, wrong, unrecorded = self.lot("issue-7"), self.lot("issue-8"), self.lot("issue-9")
        gone = self.tmp / "issue-10"
        self.tick(f"slot 1: #7 contract skillead:loop-builder done — {upgraded}")
        self.tick(f"slot 1: #7 contract-2 skillead:loop-builder since {at('08:00')} until {at('08:10')} — {upgraded}")
        for phase, agent, since, until in (
                ("contract", "builder", at("09:00"), at("09:05")),
                ("review-1", "reviewer", at("09:05"), at("09:12")),
                ("review-2", "reviewer", at("09:12"), "soon"),
                ("build-1", "builder", at("10:00"), at("09:15"))):
            self.tick(f"slot 2: #8 {phase} skillead:loop-{agent} since {since} until {until} — {wrong}")
        self.assertEqual(self.count(upgraded, wrong, unrecorded, gone), [
            "issue-7: agent time 0:10:00 (partial), pauses included",
            "- Builder: 0:10:00",
            "- Earlier phases: incomplete",
            "issue-8: agent time 0:12:00 (partial), pauses included",
            "- Builder: 0:05:00, incomplete",
            "- Reviewer: 0:07:00, incomplete",
            "issue-9: agent time incomplete (partial), pauses included",
            "- Earlier phases: incomplete",
            "issue-10: agent time incomplete (partial), pauses included",
            "- Earlier phases: incomplete"])


if __name__ == "__main__":
    unittest.main()
