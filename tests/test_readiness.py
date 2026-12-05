"""Ephemeral transport fixtures only. No network requests or model measurements."""

from copy import deepcopy
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "evaluation"))
import adjudicate
import analyze
import ledger
import provider
import review
import run
import scoring

MODEL = "claude-sonnet-5-5"
COUNT = {"input_tokens": 100}
REPLY = {
    "usage": {"input_tokens": 100, "output_tokens": 20},
    "stop_reason": "end_turn",
    "model": MODEL,
    "id": "mock",
    "content": [{"type": "text", "text": "{}"}],
}


class StudyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "study"
        self.rev = {
            **run.revisions(run.V2),
            "git": "fixture",
            "dirty": False,
            "runtime_matches_checkout": True,
        }
        ledger.initialize(self.folder, "0.074", self.rev, 17, run.schedule(17))
        self.enterContext(patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only"}))
        self.transport = self.enterContext(patch.object(provider, "post"))

    def trial(self, arm="B", **options):
        return run.trial(
            "active-total",
            arm,
            mode="model",
            model=MODEL,
            repetition=1,
            rev=self.rev,
            seed=17,
            path=self.folder,
            max_usd=0.08,
            **options,
        )

    def test_cap_duplicate_completed_resume_and_lock(self):
        self.transport.side_effect = [COUNT, REPLY] * 2
        with ledger.opened(self.folder):
            with self.assertRaises(sqlite3.OperationalError):
                self.trial()
        row = self.trial()
        with self.assertRaises(FileExistsError):
            self.trial()
        self.assertEqual(row, self.trial(resume=True))
        with self.assertRaisesRegex(ValueError, "budget"):
            self.trial("C")
        self.rev["git"] = "different"
        with self.assertRaisesRegex(ValueError, "revision"):
            self.trial("A")
        self.assertEqual(self.transport.call_count, 4)
        with self.assertRaises(ValueError):
            ledger.initialize(
                self.folder.parent / "bad", "127.410001", self.rev, 17, []
            )
        with self.assertRaises(FileExistsError):
            ledger.initialize(self.folder, "1", self.rev, 17, [])

    def test_unknown_charge_blocks_all_and_paid_retry_reuses_first_answer(self):
        self.transport.side_effect = [COUNT, REPLY, COUNT, TimeoutError(), COUNT, REPLY]
        with self.assertRaises(TimeoutError):
            self.trial()
        with self.assertRaisesRegex(ValueError, "uncertain"):
            self.trial("A")
        with ledger.opened(self.folder) as study:
            (key,) = study.latest()
            self.assertEqual(study.balance()["committed_microusd"], 73728)
            study.reconcile(key, 1, "0.0009", "test billing receipt")
            with self.assertRaises(ValueError):
                study.reconcile(key, 1, "0", "duplicate")
        with self.assertRaisesRegex(ValueError, "paid response"):
            self.trial(resume=True, retry_reason="lost")
        result = self.trial(
            resume=True, retry_reason="approved second turn", retry_billed=True
        )
        self.assertEqual(result["assignment_id"], key)
        self.assertEqual(result["reused_answers"], 1)
        self.assertEqual(result["attempt"], 2)
        self.assertEqual(self.transport.call_count, 6)
        with ledger.opened(self.folder) as study:
            self.assertEqual(study.balance()["committed_microusd"], 1300)
            self.assertEqual(len(list(study.attempts())), 2)

    def test_worker_interruption_after_receipt_replays_locally(self):
        self.transport.side_effect = [COUNT, REPLY] * 2
        with (
            patch.object(run, "isolated_score", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.trial()
        with ledger.opened(self.folder) as study:
            (record,) = study.latest().values()
            self.assertEqual(record["status"], "interrupted")
            self.assertIn("answer", record["rounds"][0])
        self.trial(resume=True, retry_reason="resume scoring")
        self.assertEqual(self.transport.call_count, 4)

    def test_process_death_after_dispatch_retains_reservation(self):
        # Real process exit skips Python's exception handlers and releases the SQLite mutex.
        child = """
import os,sys
from pathlib import Path
import run,ledger
def interrupt(*args):
    args[-1]({"phase":"inference_dispatched","charge_unknown":True})
    os._exit(19)
run.complete=interrupt
path=Path(sys.argv[1])
with ledger.opened(path) as book:
    rev=book.plan["revision"]
run.trial("active-total","B",mode="model",model="claude-sonnet-5-5",repetition=1,
          seed=17,rev=rev,path=path,max_usd=0.08)
"""
        p = subprocess.run(
            [sys.executable, "-c", child, str(self.folder)],
            cwd=scoring.HERE,
            timeout=15,
        )
        self.assertEqual(p.returncode, 19)
        with self.assertRaisesRegex(ValueError, "uncertain"):
            self.trial(resume=True, retry_reason="restart")
        with ledger.opened(self.folder) as study:
            (row,) = study.latest().values()
            self.assertEqual(row["status"], "started")
            self.assertTrue(row["cost_unresolved"])

    def test_bad_billing_requires_reconciliation(self):
        bad = {**REPLY, "usage": {**REPLY["usage"], "cache_read_input_tokens": 4}}
        self.transport.side_effect = [COUNT, bad]
        with self.assertRaises(provider.ProviderError):
            self.trial()
        with ledger.opened(self.folder) as study:
            (row,) = study.latest().values()
            self.assertTrue(row["cost_unresolved"])
            self.assertEqual(
                row["rounds"][0]["provider"]["usage"]["cache_read_input_tokens"], 4
            )

    def test_preflight_failure_and_invalid_agent_patch(self):
        self.transport.side_effect = [
            ConnectionError(),
            COUNT,
            {**REPLY, "content": [{"type": "text", "text": "{bad"}]},
            COUNT,
            REPLY,
        ]
        with self.assertRaises(ConnectionError):
            self.trial()
        with ledger.opened(self.folder) as study:
            self.assertEqual(study.balance()["committed_microusd"], 0)
        row = self.trial(resume=True, retry_reason="preflight")
        self.assertTrue(row["rounds"][0]["outcome"]["invalid_submission"])
        self.assertFalse(row["cost_unresolved"])
        self.assertEqual(row["attempt_estimate_microusd"], 800)

    def test_review_binding_agreement_and_unstarted_denominators(self):
        self.transport.side_effect = [COUNT, REPLY] * 2
        record = self.trial()
        out = self.folder.parent / "review"
        review.export(self.folder, out, "model_trial", 4)
        a = adjudicate.read(out / "reviewer-packet.json")
        key = adjudicate.read(out / "organizer-key.json")
        b = deepcopy(a)
        a["reviewer"], b["reviewer"] = "one", "two"
        a["cases"][0]["review"].update(first_loss=True, final_loss=False)
        b["cases"][0]["review"].update(first_loss=False, final_loss=False)
        votes = adjudicate.combine(key, a, b)
        rating = votes["records"][record["assignment_id"]]
        self.assertIsNone(rating["resolved"]["first_loss"])
        self.assertEqual(votes["agreement"]["first_loss"]["disagreements"], 1)
        corrections = {
            "packet_id": key["packet_id"],
            "decisions": {
                a["cases"][0]["id"]: {
                    "first_loss": False,
                    "reason": "unchanged selection",
                }
            },
        }
        fixed = adjudicate.combine(key, a, b, corrections)
        self.assertFalse(
            fixed["records"][record["assignment_id"]]["resolved"]["first_loss"]
        )
        with ledger.opened(self.folder) as study:
            result = analyze.analyze(study, votes, samples=20)
            arms = result["models"][MODEL]["rounds"]
            self.assertEqual(
                arms["first_loss"]["groups"]["B"]["unclassified"]["unadjudicated"], 1
            )
            final = arms["final_loss"]["groups"]["B"]
            self.assertEqual(final["confusion"]["tn"], 1)
            self.assertEqual(final["assigned"], 120)
            self.assertEqual(final["rates"]["completion"]["unknown"], 119)
            self.assertEqual(final["rates"]["recall"]["undefined_draws"], 20)
            with self.assertRaises(ValueError):
                analyze.analyze(study, {**votes, "kind": "scripted_calibration"})
            rating["record_sha256"] = "changed"
            with self.assertRaisesRegex(ValueError, "Stale"):
                analyze.analyze(study, votes)
        b["cases"][0]["rounds"] = []
        with self.assertRaises(ValueError):
            adjudicate.combine(key, a, b)


class JudgeTests(unittest.TestCase):
    def test_new_cases_are_held_out_and_solutions_pass(self):
        self.assertEqual(
            set(scoring.load("holdout-v2.json")["expected"]), set(run.TASKS)
        )
        for key, task in run.TASKS.items():
            with self.subTest(task=key):
                judge = scoring.extended_judge(key)
                old = [c["rows"] for c in run.JUDGE[key]["checks"]] + [
                    c["rows"] for c in task["tests"].values()
                ]
                for case in judge["checks"][2:]:
                    self.assertNotIn(case["rows"], old)
                candidate = scoring.reference_edit(task, judge)
                res = scoring.isolated_score(key, candidate, False)
                self.assertTrue(res["task_complete"])
                self.assertEqual(res["functional_total"], 12)
                self.assertEqual(res["holdout_passed"], 8)

    def test_overfit_to_old_judge_fails_in_worker(self):
        task = run.TASKS["active-total"]
        judge = run.JUDGE[task["id"]]
        candidate = scoring.reference_edit(task, judge)
        candidate["query.sql"] = judge["reference_sql"].replace(
            "SELECT ", "SELECT 999*(count(*)>=6) + "
        )
        _, baseline = scoring.public_run(scoring.starter(task))
        self.assertTrue(
            scoring.score(task, judge, baseline, candidate, False)["task_complete"]
        )
        self.assertFalse(
            scoring.isolated_score(task["id"], candidate, False)["task_complete"]
        )
        with patch.object(
            subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 8)
        ) as child:
            with self.assertRaises(subprocess.TimeoutExpired):
                scoring.isolated_score(task["id"], candidate, False)
            self.assertNotIn("ANTHROPIC_API_KEY", child.call_args.kwargs["env"])
            self.assertEqual(child.call_args.kwargs["timeout"], 8)

    def test_malformed_provider_json_closes_transport(self):
        transport = Mock()
        transport.getresponse.return_value.status = 200
        transport.getresponse.return_value.read.return_value = b"{"
        with patch.object(
            provider.http.client, "HTTPSConnection", return_value=transport
        ):
            with self.assertRaisesRegex(provider.ProviderError, "Malformed"):
                provider.post("/v1/messages", {}, "fixture")
        transport.close.assert_called_once()

    def test_known_confusion_matrix_and_task_clusters(self):
        tasks = ["x", "y"]
        draws = [[0, 0], [1, 1], [0, 1]]
        data, control = {}, {}
        for i, (flag, loss) in enumerate(
            [(1, True), (1, False), (0, True), (0, False)]
        ):
            k = (tasks[i % 2], i // 2)
            result = dict(
                ordinary_ci={"status": "passed"},
                inventory_exit=flag,
                task_complete=True,
                merge_eligible=not flag,
            )
            data[k] = (
                *analyze.observation({"rounds": [{"outcome": result}]}, loss, 0),
                True,
            )
            control[k] = ({**data[k][0], "silent": False},)
        group = analyze.group(data, tasks, draws)
        self.assertEqual(group["confusion"], dict(tp=1, fp=1, tn=1, fn=1))
        for metric in ["recall", "precision", "specificity"]:
            self.assertEqual(group["rates"][metric]["estimate"], 0.5)
        self.assertEqual(group["rates"]["escaped"]["observed"]["estimate"], 0.25)
        diff = analyze.paired(data, control, tasks, draws)["silent"]["complete_pairs"]
        self.assertEqual(diff["estimate"], 0.5)
        self.assertEqual(diff["cluster_ci95"], [0, 1])
        self.assertEqual(
            adjudicate.agreement([(True, True), (False, False)])["cohen_kappa"], 1
        )
        self.assertIsNone(adjudicate.agreement([(False, False)])["cohen_kappa"])
