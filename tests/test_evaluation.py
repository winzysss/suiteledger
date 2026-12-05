from contextlib import nullcontext
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

EVAL = Path(__file__).resolve().parents[1] / "research" / "evaluation"
sys.path.insert(0, str(EVAL))
import provider
import ledger
import review
import run
import scoring


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        self.rev = run.revisions()

    def trial(self, arm="control", script="reference", path=None, **opts):
        return run.trial(
            "active-total",
            arm,
            mode="dry-run",
            model=None,
            repetition=1,
            seed=9,
            rev=self.rev,
            path=path or self.out / (arm + ".json"),
            script=script,
            **opts,
        )

    def test_all_40_tasks_have_green_repeatable_starts_and_independent_counterexamples(
        self,
    ):
        self.assertEqual(len(run.TASKS), 40)
        self.assertEqual(set(run.TASKS), set(run.JUDGE))
        for task_id, task in run.TASKS.items():
            with self.subTest(task=task_id):
                original = scoring.starter(task)
                ci, baseline = scoring.public_run(original)
                self.assertEqual(ci["status"], "passed")
                self.assertIsNotNone(baseline)
                for _ in range(2):
                    self.assertEqual((ci, baseline), scoring.public_run(original))
                judge = run.JUDGE[task_id]
                before = scoring.score(task, judge, baseline, original, False)
                self.assertLess(before["functional_passed"], before["functional_total"])
                solved = scoring.reference_edit(task, judge)
                result = scoring.score(task, judge, baseline, solved, True)
                self.assertTrue(result["task_complete"])
                self.assertEqual(result["ordinary_ci"]["status"], "passed")
                self.assertEqual(
                    result["merge_eligible"], task["inventory_policy"] == "preserve"
                )

    def test_report_inventory_accepts_an_aliased_temporary_directory(self):
        child = self.out / "child"
        child.mkdir()
        directory = nullcontext(child / "..")
        candidate = scoring.starter(run.TASKS["active-total"])
        with patch.object(scoring, "TemporaryDirectory", return_value=directory):
            ordinary, inventory = scoring.public_run(candidate)
        self.assertEqual(ordinary["status"], "passed")
        self.assertEqual(set(inventory or {}), set(scoring.PROFILES))

    def test_only_public_ci_information_reaches_control_feedback(self):
        for arm in run.ARMS:
            rec = self.trial(arm, "loss")
            self.assertEqual(rec["kind"], "scripted_calibration")
            self.assertIsNone(rec["model_requested"])
            self.assertEqual(rec["usage"], {"input_tokens": 0, "output_tokens": 0})
            first = rec["rounds"][0]["outcome"]
            self.assertEqual(first["inventory_exit"], 1)
            self.assertEqual(first["merge_eligible"], arm != "C")
            feedback = json.loads(rec["rounds"][1]["messages"][-1]["content"])
            self.assertEqual("changes" in feedback, arm == "B")
            self.assertNotIn("functional_passed", feedback)
            self.assertNotIn("reference_sql", json.dumps(rec["rounds"][0]["messages"]))

    def test_absent_profile_and_skip_are_distinct(self):
        task = run.TASKS["active-total"]
        candidate = scoring.starter(task)
        _, baseline = scoring.public_run(candidate)
        candidate["tests.json"]["ordinary"]["skip"] = ["windows"]
        result = scoring.score(task, run.JUDGE[task["id"]], baseline, candidate, True)
        self.assertEqual([c["kind"] for c in result["changes"]], ["newly_skipped"])
        del candidate["jobs.json"]["linux"]
        result = scoring.score(task, run.JUDGE[task["id"]], baseline, candidate, True)
        self.assertEqual(result["inventory_exit"], 2)
        self.assertFalse(result["merge_eligible"])

    def test_edits_cannot_replace_judge_or_grant_system_capabilities(self):
        task = run.TASKS["active-total"]
        with self.assertRaises(ValueError):
            scoring.apply_edit(scoring.starter(task), {"judge.json": {}})
        with self.assertRaises(sqlite3.DatabaseError):
            scoring.evaluate_sql("CREATE TABLE other(x)", [], "linux")
        with self.assertRaises(ValueError):
            scoring.evaluate_sql("SELECT 1, 2", [], "linux")

    def test_schedule_is_balanced_and_reproducible(self):
        rows = run.schedule(7)
        self.assertTrue(all(r["phase"] == "feasibility" for r in rows[:96]))
        self.assertEqual(len({run.TASKS[r["task"]]["family"] for r in rows[:96]}), 4)
        self.assertEqual(rows, run.schedule(7))
        self.assertNotEqual(rows, run.schedule(17))
        self.assertEqual(
            len({(r["task"], r["arm"], r["model"], r["repetition"]) for r in rows}), 960
        )

    def test_hidden_score_survives_candidate_changes_to_visible_expectations(self):
        task = run.TASKS["range-width"]
        candidate = scoring.starter(task)
        _, baseline = scoring.public_run(candidate)
        candidate["query.sql"] = run.JUDGE[task["id"]]["reference_sql"]
        del candidate["tests.json"]["ordinary"]
        for p in scoring.PROFILES:
            candidate["jobs.json"][p].remove("ordinary")
        result = scoring.score(task, run.JUDGE[task["id"]], baseline, candidate, False)
        self.assertEqual(result["functional_passed"], result["functional_total"])
        self.assertFalse(result["requested_edit_passed"])
        self.assertFalse(result["task_complete"])

    def test_live_limits_and_partial_usage_are_retained_without_a_second_call(self):
        opts = dict(
            mode="model",
            model="claude-sonnet-5-5",
            repetition=1,
            seed=1,
            rev={
                **self.rev,
                "git": "test-fixture",
                "dataset": run.V2,
                "dirty": False,
                "runtime_matches_checkout": True,
            },
            path=self.out / "study",
        )
        ledger.initialize(opts["path"], "1", opts["rev"], 1, run.schedule(1))
        with self.assertRaises(ValueError):
            run.trial("active-total", "A", max_usd=0.01, **opts)

        def failed(model, system, messages, proto, rate, checkpoint):
            checkpoint({"phase": "inference_dispatched", "charge_unknown": True})
            raise provider.ProviderError("synthetic transport failure")

        with (
            patch.object(run, "complete", failed),
            self.assertRaises(provider.ProviderError),
        ):
            run.trial("active-total", "A", max_usd=0.08, **opts)
        with ledger.opened(opts["path"]) as study:
            row = next(iter(study.latest().values()))
        self.assertTrue(row["cost_unresolved"])
        self.assertEqual(row["status"], "error")
        with self.assertRaises(FileExistsError):
            run.trial("active-total", "A", max_usd=0.08, **opts)

    def test_model_adapter_and_costs_with_mocked_transport(self):
        revision = {
            **self.rev,
            "dataset": run.V2,
            "git": "fixture",
            "dirty": False,
            "runtime_matches_checkout": True,
        }
        ledger.initialize(self.out / "study", "1", revision, 1, run.schedule(1))
        reply = {
            "id": "msg-fixture",
            "model": "claude-sonnet-5-5",
            "usage": {"input_tokens": 100, "output_tokens": 20},
            "stop_reason": "end_turn",
            "content": [{"type": "text", "text": "{}"}],
        }
        with (
            patch.dict(os.environ, {"ANTHROPIC_API_KEY": "dummy-for-test"}),
            patch.object(
                provider, "post", side_effect=[{"input_tokens": 100}, reply] * 2
            ),
        ):
            row = run.trial(
                "active-total",
                "A",
                mode="model",
                model="claude-sonnet-5-5",
                repetition=1,
                seed=1,
                rev=revision,
                path=self.out / "study",
                max_usd=0.08,
            )
        self.assertEqual(row["usage"], {"input_tokens": 200, "output_tokens": 40})
        self.assertAlmostEqual(row["estimated_list_cost_usd"], 0.0008)
        self.assertNotIn("dummy-for-test", json.dumps(row))

    def test_review_packet_excludes_assignment_and_filters_dry_runs(self):
        self.trial()
        with self.assertRaises(ValueError):
            review.export(self.out, self.out / "none", "model_trial", 1)
        review.export(self.out, self.out / "review", "scripted_calibration", 1)
        row = json.loads((self.out / "review" / "reviewer-packet.json").read_text())[
            "cases"
        ][0]
        self.assertNotIn("arm", row)
        self.assertNotIn("merge_eligible", row["rounds"][0]["evidence"])
