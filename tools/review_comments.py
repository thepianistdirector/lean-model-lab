"""Trusted issue-comment reader for the repository's single review-bound status."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

if __package__:
    from tools import review_bound as rb
else:
    # -I excludes the working directory. Only load the sibling from this trusted checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import review_bound as rb

require, sha = rb.require, rb.sha
OPUS, ASTRA, REPO = rb.OPUS, rb.ASTRA, rb.REPO
POLICY = ".github/review-models.json"
FILES = [POLICY, rb.WORKFLOW, ".github/workflows/review-metadata.yml",
         "tools/review_bound.py", "tools/review_comments.py"]
MARKER = "<!-- review-bound v1 -->"
MISSING = "Need two independent cross-family approvals"
INVALID = (KeyError, TypeError, ValueError, OSError, IndexError, RecursionError)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def policy():
    data = json.loads((rb.ROOT / POLICY).read_text(), object_pairs_hook=unique)
    require(data["models"] == rb.FAMILIES)
    return data


def archive():
    return policy().get("groupedReviews", {})


def number(value):
    require(type(value) is int and value > 0)
    return value


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
    return value


def actor(model, effort):
    return rb.identity({"model": model, "effort": effort}, rb.FAMILIES)


def declaration(pr, owner):
    body = pr["body"] or ""
    names, efforts = [], []
    for line in body.splitlines():
        if re.match(r"^\s*built-by(?:-effort)?\s*:", line, re.I):
            require(line.startswith(("Built-by:", "Built-by-effort:")))
            (names if line.startswith("Built-by:") else efforts).append(line.split(":", 1)[1].strip())
    if not names and not efforts and number(pr["user"]["id"]) != owner:
        return "external", None, "external"
    require(len(names) == len(efforts) == 1)
    return names[0], efforts[0], actor(names[0], efforts[0])


def page(api, path):
    for index in range(1, 101):
        batch = api(f"{path}per_page=100&page={index}")
        require(type(batch) is list)
        yield from batch
        if len(batch) < 100:
            return
    raise ValueError("Incomplete pagination")


def comments(api, n, owner):
    rows = {}
    for item in page(api, f"issues/{n}/comments?"):
        user = item.get("user") or {}
        if user.get("id") != owner["id"] or user.get("login") != owner["login"]:
            continue
        body = (item["body"] or "").strip()
        if not body.startswith(MARKER):
            continue
        key = number(item["id"])
        require(key > max(rows, default=0) and item["created_at"] and
                item["created_at"] == item["updated_at"], "Edited or ambiguous record")
        match = re.fullmatch(re.escape(MARKER) + r"\s*```json\s+([^\x60]+)\s*```", body)
        row = json.loads(match[1], object_pairs_hook=unique) if match else None
        require(type(row) is dict and row, "Malformed owner comment")
        rows[key] = row
    return rows


def removed_record(api, event):
    """Capture a destructive event even if the original vote never reached a run."""
    if event.get("action") not in ("edited", "deleted"):
        return False
    item = event["comment"]
    owner = api("")["owner"]
    if item["user"]["id"] != owner["id"]:
        return False
    if event["action"] == "deleted":
        previous = item["body"]
    else:
        # A missing previous body cannot establish that the edit was harmless.
        previous = event.get("changes", {}).get("body", {}).get("from")
    return not isinstance(previous, str) or previous.strip().startswith(MARKER)


def compact_hash(value):
    # Keep both full SHA-256 digests within GitHub's 140-character description.
    raw = bytes.fromhex(rb.fingerprint(value))
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def receipt(binding, rows, result):
    reason = result or ("Correction pending" if result == "" else MISSING)
    prefix = (f"rb1:{binding['pull_number']}:{len(rows)}:"
              f"{compact_hash(list(rows.items()))}:{compact_hash(binding)} ")
    require(len(prefix) < 140)
    return (prefix + reason)[:140]


def history(api, binding, rows):
    """Old statuses can veto a pass, never supply a vote or a missing record."""
    head = binding["head_sha"]
    prefix = f"rb1:{binding['pull_number']}:"
    path = f"commits/{head}/statuses?per_page=100"
    entries = list(rows.items())
    latest = None
    checked = {}
    for index in range(1, 101):
        batch = api(path if index == 1 else f"{path}&page={index}")
        require(type(batch) is list)
        for status in batch:
            if status["context"] != "review-bound":
                continue
            if latest is None:
                latest = status
            description = status["description"]
            require(status["creator"]["login"] == "github-actions[bot]"
                    and description.startswith(prefix), "Unknown review history")
            # A failed read is not proof of a deletion. It still blocks preflight
            # as the latest status until a complete new read succeeds.
            if description == prefix + "unavailable" and status["state"] == "failure":
                continue
            checkpoint = re.fullmatch(r"(\d+):([\w-]{43}):[\w-]{43} .*",
                                      description[len(prefix):], re.ASCII)
            require(checkpoint, "Owner record removed or history unavailable")
            count = int(checkpoint[1])
            require(count <= len(entries), "Missing owner records")
            if count not in checked:
                checked[count] = compact_hash(entries[:count])
            require(checked[count] == checkpoint[2], "Owner record changed")
        if len(batch) < 100:
            return latest
    raise ValueError("Incomplete status history")


def snapshot(api, n, revision, expected):
    repo = api("")
    require(repo["full_name"] == REPO and repo["default_branch"] == rb.DEFAULT
            and repo["owner"]["login"] == REPO.split("/")[0]
            and api("branches/main")["commit"]["sha"] == sha(revision))
    pr = api(f"pulls/{n}")
    require(pr["number"] == n and pr["state"] == "open" and not pr["merged"]
            and pr["base"]["repo"]["full_name"] == REPO and pr["head"]["sha"] == expected)
    target = sha(api("branches/" + quote(pr["base"]["ref"], safe=""))["commit"]["sha"])
    base = rb.common(api, target, expected)
    require(base != expected)
    model, effort, family = declaration(pr, number(repo["owner"]["id"]))
    binding = dict(head_sha=expected, base_sha=base, target_sha=target, pull_number=n,
                   repo=REPO, author_model=model, author_effort=effort,
                   pr_body_sha256=hashlib.sha256((pr["body"] or "").strip().encode()).hexdigest())
    records = comments(api, n, repo["owner"])
    if any(row.get("mode") == "neon-quota-outage" and row.get("head_sha") == expected
           for row in records.values()):
        require(n != 118 and pr["user"]["id"] == repo["owner"]["id"]
                and pr["head"]["repo"]["full_name"] == REPO)
    return binding, family, records, pr["body"], pr["base"]["ref"], pr["user"]["id"]


def bound(row, binding, *, final=False):
    keys = binding if final else ("head_sha", "base_sha", "author_model", "author_effort", "pr_body_sha256")
    return (type(row.get("round")) is int and 1 <= row["round"] <= 3
            and all(row.get(k) == binding[k] for k in keys)
            and (not final or type(row["pull_number"]) is int)
            and row.get("target_sha", binding["target_sha"]) == binding["target_sha"])


def proof(row):
    return digest(row["review_id"] if "review_id" in row else row["evidence_sha256"])


def source_pair(rows, step, binding, registry):
    result = []
    for role, model in [("technical", OPUS), ("supplementary", ASTRA)]:
        row = rows[number(step[role])]
        require(row["reviewer_model"] == model and actor(model, row["effort"])
                and type(row["round"]) is int and row["round"] == step["round"]
                and row["head_sha"] == step["head_sha"] and row["base_sha"] == step["base_sha"]
                and row["author_model"] == binding["author_model"]
                and row.get("author_effort") == binding["author_effort"])
        digest(row["pr_body_sha256"])
        if registry is not None:
            key = "opus" if model == OPUS else "astra"
            require(digest(row["review_id"]) == registry["sources"][str(step["round"])][key])
        ids = row["findings"]
        require(type(ids) is list and len(set(ids)) == len(ids))
        if row["verdict"] in ("APPROVE", "CLEAR"):
            require(not ids)
        else:
            require(ids and row["verdict"] != "UNVERIFIED")
        result.append(dict(model=model, effort=row["effort"], verdict=row["verdict"], evidence=proof(row)))
    require(rows[step["technical"]]["pr_body_sha256"] == rows[step["supplementary"]]["pr_body_sha256"])
    return result


def correction(api, rows, binding, record, registry):
    steps = record["rounds"]
    require(record["round"] == 3 and type(steps) is list and len(steps) == 3)
    rounds = []
    for i, step in enumerate(steps, 1):
        require(type(step["round"]) is int and step["round"] == i)
        technical, extra = source_pair(rows, step, binding, registry)
        findings = sorted(set(rows[step["technical"]]["findings"] + rows[step["supplementary"]]["findings"]))
        rounds.append(dict(round=i, head=step["head_sha"], merge_base=step["base_sha"],
                           technical=technical, supplementary=extra, findings=findings))
    fixes = {}
    require(type(record["fixes"]) is list)
    for item in record["fixes"]:
        require(item["id"] not in fixes)
        fixes[item["id"]] = {k: v for k, v in item.items() if k != "id"}
    plan = dict(head=binding["head_sha"], builder=dict(model=binding["author_model"],
                                                       effort=binding["author_effort"]))
    rb.corrected(api, dict(plan=plan, rounds=rounds, fixes=fixes),
                 binding["target_sha"], rb.FAMILIES, {digest(record["evidence_sha256"])})


def check_ci(api, binding, reviewed, record):
    head = binding["head_sha"]
    require(record["reviewed_parent"] == reviewed and type(record["checks"]) is str
            and record["checks"].strip())
    commit = api("commits/" + head)
    require(commit["sha"] == head and [p["sha"] for p in commit["parents"]] == [reviewed])
    run_id = number(record["check_run_id"])
    run = api(f"actions/runs/{run_id}")
    require(run["id"] == run_id and run["event"] == "pull_request"
            and run["path"] == ".github/workflows/ci.yml" and run["head_sha"] == head
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPO
            and run["status"] == "completed" and run["conclusion"] == "success"
            and any(p["number"] == binding["pull_number"] for p in run["pull_requests"]))

    response = api(f"actions/runs/{run_id}/jobs?filter=latest&per_page=100")
    require(response["total_count"] == len(response["jobs"]))
    jobs = [job for job in response["jobs"] if job["name"] == "verify"]
    require(len(jobs) == 1 and jobs[0]["head_sha"] == head
            and jobs[0]["status"] == "completed" and jobs[0]["conclusion"] == "success")


def historical(api, rows, binding, record):
    registry = archive()
    n = binding["pull_number"]
    require(n != 118 and registry["repository"] == REPO and binding["author_model"] == ASTRA
            and record["mode"] == "neon-quota-outage" and bound(record, binding, final=True)
            and "reviewer_model" not in record)
    pinned = registry["pulls"][str(n)]
    require(pinned["candidate"] == binding["head_sha"] and pinned["base"] == binding["base_sha"]
            and pinned["round"] == record["round"] and pinned["opus"] == "APPROVE"
            and pinned["digest"] == digest(record["evidence_sha256"])
            and registry["quotaEvidence"] == digest(record["quota_evidence_sha256"])
            and pinned["digest"] != registry["quotaEvidence"])
    fixed = record["kind"] == "builder_correction"
    steps = record["rounds"] if fixed else [record]
    # No skipped owner records, including objections between the two results.
    keys = [number(s[k]) for s in steps for k in ("technical", "supplementary")]
    require(keys == list(rows)[:-1] and record == rows[max(rows)])
    last = steps[-1]
    require(last["head_sha"] == pinned["reviewed"] and last["base_sha"] == pinned["base"])
    primary, extra = source_pair(rows, last, binding, registry)
    require(primary["verdict"] == pinned["opus"] and extra["verdict"] == pinned["astra"]
            and primary["evidence"] != extra["evidence"])
    for key in keys:
        if "evidence_sha256" in rows[key]:
            require(rows[key]["evidence_sha256"] == pinned["digest"])
    if not fixed:
        require(record["kind"] == "grouped_review" and record["verdict"] == "RECORDED"
                and pinned["astra"] == "CLEAR")
        for key in keys:
            require(bound(rows[key], binding) and rows[key]["evidence_sha256"] == pinned["digest"])
        return "Verified archived Opus approval and supplemental Astra clearance"
    require(record["verdict"] == "BUILDER_FIXED" and pinned["astra"] in ("FINDINGS", "CLEAR"))
    trusted = policy()
    # Pairwise agreement cannot authenticate a past description. Only an
    # independently pinned per-round hash can bind both original comments.
    bodies = trusted.get("reviewedBodies", {}).get(str(n), {})
    rb.fields(bodies, "1 2 3")
    for step in steps:
        expected = digest(bodies[str(step["round"])])
        for role in ("technical", "supplementary"):
            require(rows[step[role]]["pr_body_sha256"] == expected, "Wrong reviewed body")
    prior = trusted["priorRounds"][str(n)]
    require([[s["head_sha"], rows[s["technical"]]["verdict"], rows[s["supplementary"]]["verdict"]]
             for s in steps[:-1]] == prior)
    correction(api, rows, binding, record, registry)
    check_ci(api, binding, pinned["reviewed"], record)
    return "Verified archived BUILDER_FIXED evidence and corrected-head CI"


def decide(api, snapshot_data):
    binding, family, rows = snapshot_data[:3]
    votes = {}
    fixed = False
    for key, row in rows.items():
        if sha(row["head_sha"]) != binding["head_sha"]:
            continue
        if row.get("mode") == "neon-quota-outage":
            return historical(api, rows, binding, row)
        if row.get("verdict") == "BUILDER_FIXED":
            require(bound(row, binding) and "reviewer_model" not in row)
            keys = [number(s[k]) for s in row["rounds"] for k in ("technical", "supplementary")]
            require(keys == [i for i in rows if i < key])
            correction(api, rows, binding, row, None)
            fixed = True
            continue
        model = row.get("reviewer_model")
        reviewer = rb.FAMILIES.get(model)
        if not reviewer:
            votes.clear()
            continue
        votes.pop(reviewer, None)
        if (reviewer != family and bound(row, binding) and row.get("verdict") == "APPROVE"
                and row.get("findings", []) == []):
            actor(model, row["effort"])
            votes[reviewer] = proof(row)
    if len(votes) >= 2 and len(set(votes.values())) == len(votes):
        return "Independent cross-family approvals"
    return None if not fixed else ""


def open_heads(api, head):
    return [p["number"] for p in page(api, "pulls?state=open&") if p["head"]["sha"] == head]


def consume(api, event, revision, run_id):
    if "workflow_run" in event:
        run = event["workflow_run"]
        if run["event"] != "pull_request":
            return
        trigger = sha(run["head_sha"])
        matches = open_heads(api, trigger)
        if not matches:
            return
        n = number(matches[0])
    else:
        if "pull_request" not in event["issue"]:
            return
        n = number(event["issue"]["number"])
        trigger = None
    pr = api(f"pulls/{n}")
    head = sha(pr["head"]["sha"])
    if pr["state"] != "open" or pr["merged"] or trigger and trigger != head:
        return
    success = False
    description = f"rb1:{n}:removed"
    try:
        require(not removed_record(api, event), "Original record removed")
        description = f"rb1:{n}:unavailable"
        policy()
        initial = snapshot(api, n, revision, head)
        binding, rows = initial[0], initial[2]
        require(open_heads(api, head) == [n])
        history(api, binding, rows)
        description = receipt(binding, rows, "Invalid evidence")
        result = decide(api, initial)
        require(snapshot(api, n, revision, head) == initial)
        history(api, binding, rows)
        description = receipt(binding, rows, result)
        success = bool(result)
    except INVALID:
        success = False
    current = api(f"pulls/{n}")
    if current["state"] != "open" or current["merged"] or current["head"]["sha"] != head:
        return
    if any(current[key] != pr[key] for key in ("body", "user", "base")):
        success = False
        if description != f"rb1:{n}:removed":
            description = f"rb1:{n}:unavailable"
    api("statuses/" + head, dict(context="review-bound", state="success" if success else "failure",
                                 description=description[:140], target_url=rb.RUN_URL + str(run_id)))
    return success


def preflight(api, n, roles, user_id, *, verify=False):
    repo = api("")
    require(user_id == repo["owner"]["id"] and repo["permissions"]["push"])
    revision = api("branches/main")["commit"]["sha"]
    pr = api(f"pulls/{n}")
    head = sha(pr["head"]["sha"])
    require(not pr["locked"] and open_heads(api, head) == [n])
    for name in FILES:
        remote = api(f"contents/{name}?ref={revision}")
        require(base64.b64decode(remote["content"]) == (rb.ROOT / name).read_bytes())
    policy()
    original = snapshot(api, n, revision, head)
    binding, family, rows = original[:3]
    require(len(roles) == 3)
    if not verify:
        require(not any(row.get("round") == 3 for row in rows.values()))
    expected = "external" if family == "external" else binding["author_model"] + "@" + binding["author_effort"]
    require(roles[0] == expected)
    families = {family}
    for role in roles[1:]:
        model, effort = role.split("@")
        families.add(actor(model, effort))
    require(len(families) == 3)
    workflow = api("actions/workflows/review-bound.yml")
    require(workflow["state"] == "active" and workflow["path"] == rb.WORKFLOW)
    match = history(api, binding, rows)
    result = decide(api, original)
    if verify:
        require(result)
    else:
        require(result is None)
    require(match and match["state"] == ("success" if verify else "failure")
            and match["creator"]["login"] == "github-actions[bot]"
            and match["description"] == receipt(binding, rows, result))
    link = re.fullmatch(re.escape(rb.RUN_URL) + r"([1-9][0-9]*)", match["target_url"])
    require(link)
    run = api("actions/runs/" + link[1])
    require(str(run["id"]) == link[1] and run["path"] == rb.WORKFLOW and run["workflow_id"] == workflow["id"]
            and run["event"] in ("workflow_run", "issue_comment") and run["head_sha"] == revision
            and run["status"] == "completed" and run["conclusion"] == match["state"])
    require(snapshot(api, n, revision, head) == original and not api(f"pulls/{n}")["locked"])
    require(history(api, binding, rows) == match)
    return head


def read(route):
    data = subprocess.check_output(["gh", "api", "--method", "GET", route],
                                   timeout=20, stderr=subprocess.DEVNULL)
    return json.loads(data)


def main():
    if len(sys.argv) == 6 and sys.argv[1] in ("preflight", "verify"):
        def api(path):
            return read(f"repos/{REPO}" + ("/" + path if path else ""))
        print(sys.argv[1], "passed for", preflight(api, number(int(sys.argv[2])), sys.argv[3:],
                                                  read("user")["id"], verify=sys.argv[1] == "verify"))
        return
    require(sys.argv[1:] == ["consume"] and os.environ["GITHUB_REPOSITORY"] == REPO
            and os.environ["GITHUB_REF"] == "refs/heads/main"
            and os.environ["GITHUB_EVENT_NAME"] in ("issue_comment", "workflow_run"))
    result = consume(rb.github(os.environ["GH_TOKEN"]), json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()),
                     os.environ["GITHUB_SHA"], number(int(os.environ["GITHUB_RUN_ID"])))
    if result is False:
        sys.exit("Review evidence incomplete or invalid.")


if __name__ == "__main__":
    try:
        main()
    except INVALID + (subprocess.SubprocessError,):
        sys.exit("Review blocked. Check the deployed policy, current revision and original owner records.")
