"""Exercise the actual comment reader with synthetic, in-memory GitHub responses."""
import base64
import copy
import hashlib
import json
import unittest
from unittest.mock import patch

from tools import review_comments as rc
from tools.review_bound import ASTRA, OPUS, REPO, ROOT, RUN_URL, WORKFLOW

HEAD, BASE, TIP, FIRST, SECOND, OLD = [c * 40 for c in "abcdef"]
OWNER = {"id": 10, "login": REPO.split("/")[0], "type": "User"}
NEON = "gemini-4-neon"
BODY = f"Built-by: {ASTRA}\nBuilt-by-effort: high"
QUOTA, DIGEST = "7"*64, "8"*64
SOURCES = {str(i): {"opus": str(2*i-1)*64, "astra": str(2*i)*64} for i in range(1, 4)}


def vote(model, verdict="APPROVE", **changes):
    return {"author_model": ASTRA, "author_effort": "high", "head_sha": HEAD,
            "pr_body_sha256": hashlib.sha256(BODY.encode()).hexdigest(), "base_sha": BASE,
            "reviewer_model": model, "effort": "high", "round": 3,
            "review_id": hashlib.sha256(model.encode()).hexdigest(),
            "verdict": verdict, "findings": [], **changes}


def comment(n, row):
    return dict(id=n, user=OWNER, created_at="2026-12-11T11:00:00Z",
                updated_at="2026-12-11T11:00:00Z",
                body="<!-- review-bound v1 -->\n```json\n"+json.dumps(row)+"\n```")


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.pr = dict(number=7, state="open", locked=False, merged=False, user=OWNER,
                       head={"sha": HEAD, "repo": {"full_name": REPO}}, body=BODY,
                       base={"ref": "topic", "sha": BASE, "repo": {"full_name": REPO}})
        self.rows = [vote(OPUS), vote(NEON)]
        self.archive = {}
        self.bodies = {"7": {str(i): hashlib.sha256(BODY.encode()).hexdigest()
                             for i in range(1, 4)}}
        self.ci = dict(id=45, path=".github/workflows/ci.yml", event="pull_request",
                       head_sha=HEAD, conclusion="success", status="completed",
                       repository={"full_name": REPO}, head_repository={"full_name": REPO},
                       pull_requests=[{"number": 7}])
        self.parents = [OLD]
        self.jobs = [dict(name="verify", head_sha=HEAD, status="completed", conclusion="success")]
        self.writes = []
        self.statuses = []
        self.modify = lambda comments: None
        self.open = [self.pr]
        self.target = "9"*40
        self.owner_access = True
        self.workflow = dict(id=20, state="active", path=WORKFLOW)
        self.run = dict(id=15, workflow_id=20, event="issue_comment", path=WORKFLOW,
                        head_sha=TIP, status="completed", conclusion="failure")

    def api(self, path, data=None):
        if data is not None:
            self.assertEqual(path, "statuses/"+HEAD)
            self.assertEqual(data["context"], "review-bound")
            self.writes.append(data)
            return
        if path.startswith("issues/7/comments?"):
            comments = [comment(i*10, r) for i,r in enumerate(self.rows, 1)]
            self.modify(comments)
            return comments
        if path == "actions/runs/45/jobs?filter=latest&per_page=100":
            return {"total_count":len(self.jobs), "jobs":self.jobs}
        if path.startswith("compare/"):
            left, right = path.split("/")[1].split("?")[0].split("...")
            chain = [FIRST, SECOND, OLD, HEAD]
            common = BASE if left == self.target else min((left, right), key=chain.index)
            return {"merge_base_commit": {"sha": common}}
        if path.startswith("contents/"):
            name, ref = path[9:].split("?ref=")
            self.assertEqual(ref, TIP)
            return {"content": base64.b64encode((ROOT/name).read_bytes()).decode()}
        return {"": dict(owner=OWNER, full_name=REPO, default_branch="main",
                         permissions={"push": self.owner_access}),
                "pulls/7": copy.deepcopy(self.pr), "pulls?state=open&per_page=100&page=1": self.open,
                "branches/main": {"commit": {"sha": TIP}},
                "branches/topic": {"commit": {"sha": self.target}},
                "commits/"+HEAD: {"sha": HEAD, "parents": [{"sha": p} for p in self.parents]},
                "actions/runs/45": self.ci, "actions/runs/15": self.run,
                "actions/workflows/review-bound.yml": self.workflow,
                "commits/"+HEAD+"/statuses?per_page=100": self.statuses}[path]

    def check(self, expected, **opts):
        self.writes.clear()
        event = {"issue": {"number": 7, "pull_request": {}}, "action": "created"}
        if opts.get("run"):
            event = {"workflow_run": {"event": "pull_request", "head_sha": HEAD}}
        event = opts.get("event", event)
        with patch.object(rc, "archive", return_value=self.archive), patch.object(
                rc, "policy", return_value={"reviewedBodies": self.bodies, "priorRounds":{"7":[[FIRST,"CHANGES","FINDINGS"],
                                                               [SECOND,"CHANGES","FINDINGS"]]}}):
            rc.consume(self.api, event, TIP, 15)
        self.assertEqual([w["state"] for w in self.writes], [] if not expected else [expected])

    def remember(self):
        self.statuses.insert(0, dict(self.writes[0], creator={"login": "github-actions[bot]"}))

    def test_deleted_objection_does_not_restore_approval(self):
        self.rows.append(vote(OPUS, "CHANGES", effort=None))
        self.check("failure")
        self.remember()
        self.rows.pop()
        self.check("failure", run=True)

    def test_marker_removal_does_not_restore_approval(self):
        self.rows.append(vote(OPUS, "CHANGES"))
        self.check("failure")
        self.remember()
        self.modify = lambda c: c[2].update(body="withdrawn", updated_at="later")
        self.check("failure", run=True)

    def test_removal_event_persists_without_a_prior_reader_run(self):
        for action in ("deleted", "edited"):
            with self.subTest(action=action):
                self.statuses.clear()
                old = comment(30, vote(OPUS, "CHANGES"))
                event = {"issue": {"number": 7, "pull_request": {}},
                         "action": action, "comment": old}
                if action == "edited":
                    event.update(comment=dict(old, body="plain"), changes={"body":{"from":old["body"]}})
                self.check("failure", event=event)
                self.remember()
                self.check("failure", run=True)

    def test_replacing_objection_with_equal_count_is_detected(self):
        self.rows.append(vote(OPUS, "CHANGES"))
        self.check("failure")
        self.remember()
        self.rows[-1] = vote(OPUS)
        self.modify = lambda c: c[2].update(id=40)
        self.check("failure", run=True)

    def test_unrelated_deletion_cannot_revoke_reviews(self):
        event = {"issue":{"number":7, "pull_request":{}}, "action":"deleted",
                 "comment":dict(comment(30, vote(OPUS)), user=dict(OWNER, id=99))}
        self.check("success", event=event)

    def test_verify_rechecks_prior_objections_beyond_latest_status(self):
        self.rows.append(vote(OPUS, "CHANGES"))
        self.check("failure")
        objection = dict(self.writes[0], creator={"login":"github-actions[bot]"})
        self.rows.pop()
        self.check("success")
        self.remember()
        self.statuses.append(objection)
        self.run["conclusion"] = "success"
        roles = [ASTRA+"@high",OPUS+"@high",NEON+"@high"]
        with self.assertRaises(ValueError):
            rc.preflight(self.api,7,roles,10,verify=True)

    def test_intact_objection_permits_new_independent_vote(self):
        self.rows.append(vote(OPUS, "CHANGES"))
        self.check("failure")
        self.remember()
        self.rows.append(vote(OPUS))
        self.check("success")

    def test_matched_forged_description_pair_fails_each_round(self):
        self.group(True)
        for i in range(3):
            with self.subTest(round=i+1), patch.dict(self.rows[2*i], pr_body_sha256="1"*64), \
                    patch.dict(self.rows[2*i+1], pr_body_sha256="1"*64):
                self.check("failure")

    def test_missing_reviewed_description_cannot_be_inferred(self):
        self.group(True)
        self.bodies.clear()
        self.check("failure")

    def test_archived_descriptions_can_differ_by_round(self):
        self.group(True)
        for i in range(3):
            body = hashlib.sha256(f"reviewed draft {i}".encode()).hexdigest()
            self.bodies["7"][str(i+1)] = body
            self.rows[2*i]["pr_body_sha256"] = self.rows[2*i+1]["pr_body_sha256"] = body
        self.check("success")

    def test_truncated_observation_digest_is_not_proof(self):
        self.group(True)
        for side in ("before", "after"):
            proof = self.rows[-1]["fixes"][0][side]
            with self.subTest(side=side), patch.dict(proof, evidence=proof["evidence"][:16]):
                self.check("failure")

    def test_ordinary_and_subsequent_objection(self):
        self.check("success", run=True)
        self.rows.append(vote(OPUS, "CHANGES", effort=None))
        self.check("failure")
        self.rows.append(vote(OPUS))
        self.check("success")
        self.rows.append(None)
        self.check("failure")

    def test_missing_untrusted_edited_or_changed(self):
        for change in ({"user": dict(OWNER,id=80)}, {"user": dict(OWNER,login="other")},
                       {"updated_at": "later"}, {"body": "<!-- review-bound v1 -->\n{}"}):
            self.modify = lambda c: c[0].update(change)
            self.check("failure")
        self.modify = lambda c: None
        self.rows.clear()
        self.check("failure")
        self.pr["state"] = "closed"
        self.check(None)

    def test_wrong_author_model_effort_head_and_merge_base(self):
        for change in [dict(head_sha=BASE),dict(base_sha=TIP),dict(pr_body_sha256="c"*64),
                       dict(reviewer_model=ASTRA),dict(reviewer_model=NEON+"-high"),
                       dict(reviewer_model="gpt-6.2-astra"),dict(reviewer_model=["unknown"]),
                       dict(author_model="codex"),dict(effort="medium"),dict(effort=["high"]),
                       dict(author_effort="low"),dict(round=True),dict(findings=["F1"])]:
            with self.subTest(change=change):
                self.rows[0] = vote(OPUS, **change)
                self.check("failure")
        self.rows = [vote(OPUS), vote(NEON+"-medium")]
        self.check("failure")
        self.rows = [vote(OPUS), vote(NEON)]
        for body in [BODY+"\nBuilt-by: codex",BODY.replace(ASTRA,"gpt-6.2-astra"),
                     BODY.replace("high","medium"),BODY+"\nmore"]:
            self.pr["body"] = body
            self.check("failure")

    def test_external_needs_two_votes_and_no_impersonation(self):
        self.pr.update(user={"id": 30}, body="external contribution")
        for r in self.rows:
            r.update(author_model="external",pr_body_sha256=hashlib.sha256(self.pr["body"].encode()).hexdigest())
            del r["author_effort"]
        self.check("success")
        self.rows.pop()
        self.check("failure")
        self.pr["user"] = OWNER
        self.check("failure")

    def group(self, fixed):
        self.archive = {"repository": REPO, "sources": SOURCES, "quotaEvidence": QUOTA, "pulls": {
            "7": dict(reviewed=OLD if fixed else HEAD, base=BASE, digest=DIGEST, opus="APPROVE",
                      astra="FINDINGS" if fixed else "CLEAR", round=3, candidate=HEAD)}}
        last = vote(ASTRA, "BUILDER_FIXED" if fixed else "RECORDED",
                    kind="builder_correction" if fixed else "grouped_review", repo=REPO,
                    pull_number=7, target_sha=self.target, quota_evidence_sha256=QUOTA,
                    mode="neon-quota-outage", evidence_sha256=DIGEST)
        for key in ["reviewer_model","effort","review_id","findings"]:
            del last[key]
        self.rows = []
        steps = []
        for n, h in (enumerate([FIRST, SECOND, OLD],1) if fixed else [(3,HEAD)]):
            steps.append(dict(round=n, head_sha=h, base_sha=BASE, technical=10*len(self.rows)+10,
                              supplementary=10*len(self.rows)+20))
            for m, role in [(OPUS,"opus"),(ASTRA,"astra")]:
                v = ("APPROVE" if n==3 else "CHANGES") if m==OPUS else ("FINDINGS" if fixed else "CLEAR")
                self.rows.append(vote(m,v,head_sha=h,round=n,evidence_sha256=DIGEST,
                                      review_id=SOURCES[str(n)][role],
                                      findings=[] if v in ("CLEAR","APPROVE") else ["F1"]))
        if fixed:
            last.update(rounds=steps, reviewed_parent=OLD, check_run_id=45, checks="unittest",
                        fixes=[dict(id="F1", finding="Missing memory accepted", correction="Reject it",
                                    test="test_missing",before=dict(head=OLD,result="FAIL",evidence="b"*64),
                                    after=dict(head=HEAD,result="PASS",evidence="c"*64))])
        else:
            last.update(technical=10,supplementary=20)
        self.rows.append(last)

    def test_pinned_direct_only_and_withdrawal_between_votes(self):
        self.group(False)
        self.check("success")
        for key in ["pulls","sources","quotaEvidence"]:
            with patch.dict(self.archive,{key: {}}):
                self.check("failure")
        for index, change in [(0,dict(verdict="CHANGES")), (1,dict(verdict="APPROVE")),
                              (1,dict(review_id="a"*64)),(0,dict(findings=["F2"])),
                              (2,dict(target_sha=TIP)),(2,dict(repo="other")),
                              (2,dict(evidence_sha256=DIGEST[:16]))]:
            with patch.dict(self.rows[index],change):
                self.check("failure")
        self.modify = lambda c:c.insert(1,comment(15,vote(OPUS,"CHANGES")))
        self.check("failure")
        self.modify = lambda c:None
        self.rows.append(vote(NEON,"CHANGES"))
        self.check("failure")

    def test_archived_path_requires_original_owner_and_successful_job(self):
        self.group(True)
        with patch.dict(self.pr, user={"id":11}):
            self.check("failure")
        with patch.dict(self.pr["head"], repo={"full_name":"other/fork"}):
            self.check("failure")
        with patch.dict(self.jobs[0], conclusion="skipped"):
            self.check("failure")
        self.jobs.clear()
        self.check("failure")

    def test_archived_path_checks_every_round_and_exact_evidence(self):
        self.group(True)
        for index,change in [(0,dict(verdict="NEEDS_EVIDENCE")),
                             (1,dict(pr_body_sha256="f"*64)),
                             (4,dict(evidence_sha256="3"*64)),
                             (5,dict(author_effort="low")),
                             (6,dict(reviewed_parent=HEAD))]:
            with self.subTest(change=change), patch.dict(self.rows[index],change):
                self.check("failure")
        for extra in (None, vote(OPUS,"CHANGES",head_sha=OLD)):
            self.modify = lambda c: c.append(comment(75,extra))
            self.check("failure")

    def test_workflow_cannot_approve_changed_target_or_reused_records(self):
        self.group(False)
        self.modify = lambda c: c.append(c[-1])
        self.check("failure")
        self.modify = lambda c: None
        self.target = TIP
        self.check("failure")

    def test_corrected_head_and_ci(self):
        self.group(True)
        self.check("success")
        for key,value in [("id",77),("event","push"),("path","other"),("head_sha",OLD),
                          ("repository",dict(full_name="other")),("head_repository",dict(full_name="fork")),
                          ("conclusion","failure"),("pull_requests",[])]:
            with patch.dict(self.ci,{key:value}):
                self.check("failure")
        for self.parents in [[OLD, FIRST],[FIRST],[]]:
            self.check("failure")

    def test_correction_needs_all_proof_and_original_records(self):
        self.group(True)
        for index,change in [(0,dict(findings=["F2"])), (1,dict(review_id="0"*64)),
                             (2,dict(effort="medium")), (3,dict(round=2.0)),
                             (4,dict(verdict="CHANGES")), (5,dict(verdict="UNVERIFIED")),
                             (6,dict(fixes=[])), (6,dict(rounds=[])), (6,dict(checks=""))]:
            with patch.dict(self.rows[index],change):
                self.check("failure")
        for key in ["before","after","finding","correction","test"]:
            with patch.dict(self.rows[-1]["fixes"][0],{key:""}):
                self.check("failure")
        for extra in [None, vote(OPUS,"CHANGES",head_sha=OLD)]:
            self.modify = lambda c:c.insert(5,comment(55,extra))
            self.check("failure")
        self.modify = lambda c:None
        self.archive["pulls"]["7"]["candidate"]=OLD
        self.check("failure")

    def test_recheck_evidence_and_unique_head(self):
        self.open.append(dict(self.pr,number=8))
        self.check("failure")
        self.open.pop()
        self.modify = lambda c: self.pr.update(body="changed")
        self.check("failure")

    def test_readback_requires_current_status_and_revalidated_comments(self):
        self.check("success")
        self.statuses = [dict(self.writes[0],creator={"login":"github-actions[bot]"})]
        self.run["conclusion"] = "success"
        roles = [ASTRA+"@high",OPUS+"@high",NEON+"@high"]
        self.assertEqual(rc.preflight(self.api,7,roles,10,verify=True),HEAD)
        with self.assertRaises(ValueError):
            rc.preflight(self.api,7,roles,10)
        self.rows.append(vote(OPUS,"CHANGES"))
        with self.assertRaises(ValueError):
            rc.preflight(self.api,7,roles,10,verify=True)

    def test_actual_scope_is_closed_and_requires_corrections(self):
        policy = rc.policy()
        group = policy["groupedReviews"]
        self.assertEqual(group["repository"],REPO)
        self.assertEqual(set(group["pulls"]),{"110","111","116","117"})
        self.assertEqual(set(policy["priorRounds"]),set(group["pulls"]))
        self.assertEqual(len({rc.digest(d) for row in group["sources"].values()
                              for d in row.values()}),6)
        for key, pin in group["pulls"].items():
            self.assertEqual((pin["opus"],pin["astra"],pin["round"]),("APPROVE","FINDINGS",3))
            self.assertNotEqual(rc.sha(pin["candidate"]),rc.sha(pin["reviewed"]))
            self.assertEqual(len(policy["priorRounds"][key]),2)

    def test_preflight_validates_deployed_path(self):
        self.check("success")
        self.rows = []
        self.check("failure")
        self.statuses = [dict(self.writes[0],creator={"login":"github-actions[bot]"})]
        roles = [ASTRA+"@high",OPUS+"@high",NEON+"@high"]
        def run(args=roles):
            rc.preflight(self.api,7,args,10)
        run()
        for args in [roles[:-1],roles[:2]+[ASTRA+"@high"],roles[:2]+[NEON+"@low"],
                     ["external"]+roles[1:]]:
            with self.assertRaises(ValueError):
                run(args)
        for obj, change in [(self.run,dict(conclusion="startup_failure")),
                            (self.workflow,dict(state="disabled")), (self.pr,dict(locked=True)),
                            (self.run,dict(path="other")), (self.statuses[0],dict(target_url=RUN_URL+"55/x"))]:
            with patch.dict(obj,change), self.assertRaises(ValueError):
                run()
        self.owner_access=False
        with self.assertRaises(ValueError):
            run()
