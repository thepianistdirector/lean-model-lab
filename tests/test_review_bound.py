"""Offline owner dispatch, preflight and verdict controls. All records are synthetic."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import review_bound as rb

ROOT = Path(__file__).resolve().parents[1]
HEAD, BASE, TIP, OLD, FIRST, SECOND = [c * 40 for c in "abcdef"]
REPO = "thepianistdirector/lean-model-lab"
OWNER = {"id": 29, "type": "User"}
OPUS, GEMINI, ASTRA = "claude-opus-5-5", "gemini-4-neon", "gpt-6.3-astra"


def identity(model):
    return {"model": model, "effort": "high"}


def plan():
    return {"pr": 8, "author_id": 44, "target": "main", "head": HEAD,
            "merge_base": BASE, "builder": identity(ASTRA),
            "reviewers": [identity(OPUS), identity(GEMINI)]}


def review(model, verdict, evidence):
    return {**identity(model), "verdict": verdict, "evidence": evidence * 64}


def approvals():
    return [{**review(m, "APPROVE", key), "head": HEAD, "merge_base": BASE}
            for m, key in [(OPUS, "1"), (GEMINI, "2")]]


def correction():
    history = []
    for n, (sha, primary, extra) in enumerate([
        (FIRST, "CHANGES", "FINDINGS"), (SECOND, "NEEDS_EVIDENCE", "CLEAR"),
        (OLD, "APPROVE", "FINDINGS")
    ], 1):
        history.append({"round": n, "head": sha, "merge_base": BASE,
                        "technical": review(OPUS, primary, str(n + 2)),
                        "supplementary": review(ASTRA, extra, str(n + 5)),
                        "findings": ["F1"]})
    return {"plan": plan(), "kind": "BUILDER_FIXED", "rounds": history, "approvals": [],
            "fixes": {"F1": {"finding": "Missing peak treated as eligible",
                             "correction": "Keep missing peak unverified",
                             "test": "test_missing_peak",
                             "before": {"head": OLD, "result": "FAIL", "evidence": "9" * 64},
                             "after": {"head": HEAD, "result": "PASS", "evidence": "a" * 64}}}}


class FakeGitHub:
    """Only recorded API shapes, never contacts GitHub or starts a workflow."""

    def __init__(self):
        self.pull = {"number": 8, "state": "open", "user": {"id": 44},
                     "base": {"ref": "main", "repo": {"full_name": REPO}},
                     "head": {"sha": HEAD}, "body": "APPROVE"}
        self.statuses = []
        self.active = True
        self.run = {"id": 15, "path": ".github/workflows/review-bound.yml",
                    "head_sha": TIP, "event": "repository_dispatch", "actor": OWNER,
                    "head_branch": "main", "conclusion": "success"}
        self.tip = TIP
        self.base = BASE

    def __call__(self, path, data=None):
        if data is not None:
            assert path == f"statuses/{HEAD}"
            self.statuses.insert(0, {**data, "creator": {"login": "github-actions[bot]"}})
            return {}
        if path.startswith("compare/"):
            a, b = path.split("/")[1].split("?")[0].split("...")
            chain = [FIRST, SECOND, OLD, HEAD]
            if a == self.tip:
                common = self.base
            else:
                common = a if chain.index(a) <= chain.index(b) else b
            return {"merge_base_commit": {"sha": common}}
        return {"": {"owner": OWNER, "default_branch": "main", "full_name": REPO},
                "pulls/8": self.pull, "branches/main": {"commit": {"sha": self.tip}},
                f"commits/{HEAD}/statuses?per_page=100": self.statuses,
                "actions/workflows/review-bound.yml": {"state": "active" if self.active else "disabled_manually",
                                                        "path": self.run["path"]},
                "actions/runs/15": self.run}[path]


class ReviewBoundTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeGitHub()
        self.event = {"action": "review-bound-v1", "sender": OWNER,
                      "repository": self.api(""), "client_payload": {"kind": "PLAN", "plan": plan()}}
        self.models = json.loads((ROOT / ".github/review-models.json").read_text())["models"]

    def dispatch(self, payload=None):
        if payload is not None:
            self.event["client_payload"] = payload
        return rb.dispatch(self.api, self.event, TIP, 15, self.models)

    def ready(self):
        self.dispatch({"kind": "PLAN", "plan": plan()})
        self.assertEqual(self.api.statuses[0]["state"], "pending")
        rb.preflight(self.api, plan(), self.models)

    def receipt(self):
        return {"kind": "PAIRED", "plan": plan(), "approvals": approvals()}

    def test_workflow_boundary(self):
        yaml = (ROOT / ".github/workflows/review-bound.yml").read_text()
        self.assertIn("issue_comment:", yaml)
        self.assertIn("workflow_run:", yaml)
        self.assertNotIn("repository_dispatch:", yaml)
        metadata = (ROOT / ".github/workflows/review-metadata.yml").read_text()
        self.assertIn("permissions: {}", metadata)
        self.assertNotRegex(metadata, "checkout|script:|write")
        self.assertIn("ref: ${{ github.sha }}", yaml)
        self.assertIn("persist-credentials: false", yaml)
        self.assertNotRegex(yaml, "pull_request_target|head_sha|head_ref|download-artifact")
        self.assertNotIn("client_payload", yaml)
        self.assertEqual(yaml.count(": write"), 1)
        self.assertIn("statuses: write", yaml)
        self.assertIn("python3 -I tools/review_comments.py consume", yaml)
        self.assertIn("preflight", (ROOT / "AGENTS.md").read_text())

    def test_only_owner_dispatch_and_default_revision(self):
        for key, value in [("sender", {"id": 9, "type": "User"}),
                           ("action", "other"), ("sender", {"id": 29, "type": "Bot"})]:
            with self.subTest(key=key), patch.dict(self.event, {key: value}):
                with self.assertRaises(ValueError):
                    self.dispatch()
        self.api.tip = OLD
        with self.assertRaises(ValueError):
            self.dispatch()
        self.assertEqual(self.api.statuses, [])

    def test_missing_record_or_pr_body_never_approves(self):
        self.api.pull["body"] = json.dumps(self.receipt())
        for record in [{}, self.receipt(), {"kind": "PAIRED", "plan": plan(), "approvals": []}]:
            with self.assertRaises(ValueError):
                self.dispatch(record)
        self.assertNotIn("success", [x["state"] for x in self.api.statuses])

    def test_preflight_requires_installed_working_path_and_exact_plan(self):
        with self.assertRaises(ValueError):
            rb.preflight(self.api, plan(), self.models)
        self.ready()
        for key, value in [("event", "push"), ("conclusion", "startup_failure"),
                           ("head_sha", FIRST), ("actor", {"id": 41}), ("path", "untrusted")]:
            with patch.dict(self.api.run, {key: value}), self.assertRaises(ValueError):
                rb.preflight(self.api, plan(), self.models)
        for key, value in [("target_url", "https://invalid.example/15"), ("state", "success"),
                           ("creator", {"login": "other"}), ("description", "other")]:
            with patch.dict(self.api.statuses[0], {key: value}), self.assertRaises(ValueError):
                rb.preflight(self.api, plan(), self.models)
        self.api.active = False
        with self.assertRaises(ValueError):
            rb.preflight(self.api, plan(), self.models)

    def test_preflight_refuses_aliases_wrong_families_and_weak_effort(self):
        for first, second in [(ASTRA, GEMINI), (OPUS, OPUS), (GEMINI, "gemini-4-neon-high"),
                              ("claude-opus", GEMINI), (OPUS, "gemini-4-neon-medium")]:
            with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                self.dispatch({"kind": "PLAN", "plan": dict(plan(), reviewers=[
                    identity(first), identity(second)])})
        for value in ["medium", None, True, "HIGH", "high ", "automatic"]:
            bad = plan()
            bad["builder"]["effort"] = value
            with self.assertRaises(ValueError):
                self.dispatch({"kind": "PLAN", "plan": bad})

    def test_positive_current_independent_pair_and_no_replay(self):
        self.ready()
        self.dispatch(self.receipt())
        self.assertEqual(self.api.statuses[0]["state"], "success")
        with self.assertRaises(ValueError):
            self.dispatch(self.receipt())
        self.assertNotEqual(self.api.statuses[0]["state"], "success")

    def test_openai_reviewer_high_and_legacy_author_only(self):
        p = dict(plan(), builder=identity(OPUS), reviewers=[identity(ASTRA), identity(GEMINI)])
        self.dispatch({"kind": "PLAN", "plan": p})
        a = approvals()
        a[0]["model"] = ASTRA
        self.dispatch({"kind": "PAIRED", "plan": p, "approvals": a})
        self.assertEqual(self.api.statuses[0]["state"], "success")
        for change in [{"model": "gpt-6.2-astra"}, {"effort": "medium"}, {"effort": None}]:
            with patch.dict(p["reviewers"][0], change), self.assertRaises(ValueError):
                self.dispatch({"kind": "PLAN", "plan": p})
        prior = dict(plan(), builder=identity("gpt-6.2-astra"))
        self.dispatch({"kind": "PLAN", "plan": prior})
        with self.assertRaises(ValueError):
            rb.preflight(self.api, plan(), self.models)
        rb.preflight(self.api, prior, self.models)

    def test_stale_mismatched_partial_and_self_approval(self):
        for changes in [{"head": OLD}, {"merge_base": TIP}, {"model": ASTRA}, {"effort": "medium"},
                        {"model": GEMINI}, {"model": "unknown"}, {"verdict": "CHANGES"},
                        {"evidence": "2"*64}, {"evidence": None}, {"extra": "approve"}]:
            self.ready()
            data = self.receipt()
            data["approvals"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.dispatch(data)
            self.assertEqual(self.api.statuses[0]["state"], "failure")
        self.ready()
        with self.assertRaises(ValueError):
            self.dispatch(dict(self.receipt(), approvals=approvals()[:1]))

    def test_wrong_pr_author_base_and_head_drift(self):
        self.ready()
        for key, bad in [("author_id", 77), ("merge_base", HEAD), ("target", "other"),
                         ("head", HEAD[:12]), ("pr", True), ("builder", identity(OPUS))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                rb.preflight(self.api, dict(plan(), **{key: bad}), self.models)
        self.api.base = OLD
        with self.assertRaises(ValueError):
            self.dispatch(self.receipt())
        self.api.base = BASE
        self.api.pull["head"]["sha"] = OLD
        with self.assertRaises(ValueError):
            self.dispatch(self.receipt())
        self.assertNotIn("success", [x["state"] for x in self.api.statuses])

    def test_receipt_readback_requires_same_plan_evidence_and_live_base(self):
        self.ready()
        receipt = self.receipt()
        self.dispatch(receipt)
        rb.verify(self.api, receipt, self.models)
        changed = self.receipt()
        changed["approvals"][1]["evidence"] = "b" * 64
        with self.assertRaises(ValueError):
            rb.verify(self.api, changed, self.models)
        self.api.base = OLD
        with self.assertRaises(ValueError):
            rb.verify(self.api, receipt, self.models)
        self.api.base = BASE
        self.api.pull["head"]["sha"] = SECOND
        with self.assertRaises(ValueError):
            rb.verify(self.api, receipt, self.models)
        self.assertEqual(len(self.api.statuses), 2)

    def test_stale_owner_plan_cannot_post_to_an_unrelated_commit(self):
        stale = dict(plan(), head=OLD)
        with self.assertRaises(ValueError):
            self.dispatch({"kind": "PLAN", "plan": stale})
        self.assertEqual(self.api.statuses, [])

    def test_status_cannot_follow_a_moving_target(self):
        self.ready()
        def race(path, data=None):
            result = self.api(path, data)
            if path == "actions/runs/15":
                self.api.base = OLD
            return result
        self.event["client_payload"] = self.receipt()
        with self.assertRaises(ValueError):
            rb.dispatch(race, self.event, TIP, 15, self.models)
        self.assertEqual(self.api.statuses[0]["state"], "failure")

    def test_reviewer_policy_cannot_be_supplied_by_the_pr(self):
        self.api.pull["body"] = json.dumps({"models": {"fake": "google"}})
        p = plan()
        p["reviewers"][1]["model"] = "fake"
        with self.assertRaises(ValueError):
            self.dispatch({"kind": "PLAN", "plan": p})
        with patch.dict(self.models, {"fake": "google"}), self.assertRaises(ValueError):
            self.dispatch({"kind": "PLAN", "plan": p})
        self.assertNotIn("success", [s["state"] for s in self.api.statuses])

    def test_no_success_readback_for_correction_alone(self):
        self.ready()
        self.dispatch(correction())
        with self.assertRaises(ValueError):
            rb.verify(self.api, correction(), self.models)

    def test_builder_fixed_records_evidence_without_granting_approval(self):
        self.ready()
        self.dispatch(correction())
        self.assertEqual(self.api.statuses[0]["state"], "pending")
        self.assertIn("BUILDER_FIXED", self.api.statuses[0]["description"])
        with self.assertRaises(ValueError):
            rb.preflight(self.api, plan(), self.models)
        self.ready()
        self.dispatch(dict(correction(), approvals=approvals()))
        self.assertEqual(self.api.statuses[0]["state"], "success")

    def test_reject_truncated_reordered_invented_or_unbound_corrections(self):
        def cases():
            yield lambda p: p["rounds"].pop()
            yield lambda p: p["rounds"].reverse()
            yield lambda p: p["rounds"][0].update(round=True)
            yield lambda p: p["rounds"][1].update(head=HEAD)
            yield lambda p: p["rounds"][1].update(merge_base=HEAD)
            yield lambda p: p["rounds"][0]["technical"].update(model=ASTRA)
            yield lambda p: p["rounds"][1]["supplementary"].update(verdict="APPROVE")
            yield lambda p: p["rounds"][1]["technical"].update(verdict="PASS")
            yield lambda p: p["rounds"][2].update(findings=[])
            yield lambda p: p["fixes"].clear()
            yield lambda p: p["fixes"]["F1"].update(correction=" ")
            yield lambda p: p["fixes"]["F1"].update(test="")
            yield lambda p: p["fixes"]["F1"]["before"].update(result="PASS")
            yield lambda p: p["fixes"]["F1"]["before"].update(head=HEAD)
            yield lambda p: p["fixes"]["F1"]["after"].update(head=OLD)
            yield lambda p: p["fixes"]["F1"]["after"].update(evidence="9"*64)
            yield lambda p: p.update(approvals=approvals()[:1])
        for mutate in cases():
            self.ready()
            data = correction()
            mutate(data)
            with self.subTest(line=mutate.__code__.co_firstlineno), self.assertRaises(ValueError):
                self.dispatch(data)
            self.assertEqual(self.api.statuses[0]["state"], "failure")
