"""Consume owner attestations on the trusted default branch. Never import PR code."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote

REPO = "thepianistdirector/lean-model-lab"
WORKFLOW = ".github/workflows/review-bound.yml"
RUN_URL = f"https://github.com/{REPO}/actions/runs/"
DEFAULT = "main"
ROOT = Path(__file__).resolve().parents[1]
OPUS = "claude-opus-5-5"
ASTRA = "gpt-6.3-astra"
HISTORICAL = "gpt-6.2-astra"
FAMILIES = {OPUS: "anthropic", ASTRA: "openai", "gemini-4-neon": "google",
            "gemini-4-neon-high": "google", "gemini-4-neon-medium": "google"}


def require(ok, message="Invalid review record"):
    if not ok:
        raise ValueError(message)


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "Missing or unexpected fields")


def sha(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value), "Expected full SHA")
    return value


def fingerprint(obj):
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def identity(actor, models, *, builder=False):
    model, effort = actor["model"], actor["effort"]
    require(type(model) is str and effort in ("high", "xhigh"), "Unsupported identity or effort")
    if builder and model == HISTORICAL:
        return "openai"  # Preserve earlier authorship, never enable historical reviewers.
    require(model in models and model != "gemini-4-neon-medium", "Ineligible model")
    require(effort == "high" or models[model] == "openai", "Inconsistent effort")
    return models[model]


def check_plan(plan, models):
    fields(plan, "pr author_id target head merge_base builder reviewers")
    require(models == FAMILIES, "Trusted model policy is unavailable or inconsistent")
    for key in ("pr", "author_id"):
        require(type(plan[key]) is int and plan[key] > 0)
    require(type(plan["target"]) is str and plan["target"])
    require(sha(plan["head"]) != sha(plan["merge_base"]), "Empty candidate")
    fields(plan["builder"], "model effort")
    families = {identity(plan["builder"], models, builder=True)}
    require(type(plan["reviewers"]) is list and len(plan["reviewers"]) == 2)
    for actor in plan["reviewers"]:
        fields(actor, "model effort")
        families.add(identity(actor, models))
    require(len(families) == 3, "Two independent non-builder families required")


def common(api, base, head):
    response = api(f"compare/{sha(base)}...{sha(head)}?per_page=1")
    return sha(response["merge_base_commit"]["sha"])


def current_pull(api, plan):
    pull = api(f"pulls/{plan['pr']}")
    require(pull["number"] == plan["pr"] and pull["state"] == "open"
            and pull["base"]["repo"]["full_name"] == REPO
            and pull["user"]["id"] == plan["author_id"]
            and pull["base"]["ref"] == plan["target"]
            and pull["head"]["sha"] == plan["head"], "PR identity, target or head changed")
    return pull


def live(api, plan):
    pull = current_pull(api, plan)
    ref = quote(pull["base"]["ref"], safe="")
    tip = api(f"branches/{ref}")["commit"]["sha"]
    require(common(api, tip, plan["head"]) == plan["merge_base"], "Stale merge base")
    return tip


def trusted_default(api):
    repo = api("")
    require(repo["full_name"] == REPO and repo["default_branch"] == DEFAULT)
    return repo["owner"]["id"], sha(api(f"branches/{DEFAULT}")["commit"]["sha"])


def readback(api, plan, state, description):
    """A green job alone is insufficient. Require the exact receipt and trusted producer."""
    owner, default_sha = trusted_default(api)
    workflow = api("actions/workflows/review-bound.yml")
    require(workflow["state"] == "active" and workflow["path"] == WORKFLOW,
            "Default-branch consumer missing or disabled")
    statuses = api(f"commits/{plan['head']}/statuses?per_page=100")
    status = next((s for s in statuses if s["context"] == "review-bound"), None)
    require(status and status["state"] == state
            and status["description"] == description
            and status["creator"]["login"] == "github-actions[bot]", "No matching receipt")
    link = re.fullmatch(re.escape(RUN_URL) + r"([1-9][0-9]*)", status.get("target_url") or "")
    require(link, "Invalid receipt path")
    run = api(f"actions/runs/{link[1]}")
    require(str(run["id"]) == link[1] and run["path"] == WORKFLOW
            and run["event"] == "repository_dispatch" and run["conclusion"] == "success"
            and run["head_branch"] == DEFAULT and run["head_sha"] == default_sha
            and run["actor"]["id"] == owner, "Consumer run missing, failed or stale")


def preflight(api, plan, models):
    """Require a successful owner PLAN delivery to this exact consumer."""
    check_plan(plan, models)
    tip = live(api, plan)
    readback(api, plan, "pending", "PLAN " + fingerprint(plan))
    return tip


def evidence(record, seen):
    key = record["evidence"]
    require(type(key) is str and re.fullmatch(r"[a-f0-9]{16}(?:[a-f0-9]{48})?", key)
            and key not in seen, "Missing or reused evidence digest")
    seen.add(key)


def paired(receipt, models, seen):
    plan, approvals = receipt["plan"], receipt["approvals"]
    require(type(approvals) is list and len(approvals) == 2, "Incomplete approval pair")
    for actor, review in zip(plan["reviewers"], approvals, strict=True):
        fields(review, "model effort verdict evidence head merge_base")
        identity(review, models)
        require(all(review[k] == actor[k] for k in actor) and review["verdict"] == "APPROVE"
                and review["head"] == plan["head"] and review["merge_base"] == plan["merge_base"],
                "Stale or ineligible approval")
        evidence(review, seen)


def corrected(api, receipt, tip, models, seen):
    """Historical data has no vote on the corrected head."""
    plan, rounds, fixes = receipt["plan"], receipt["rounds"], receipt["fixes"]
    require(type(rounds) is list and len(rounds) == 3, "Three rounds required")
    builder = identity(plan["builder"], models, builder=True)
    prior = None
    findings = {}
    for index, row in enumerate(rounds, 1):
        fields(row, "round head merge_base technical supplementary findings")
        reviewed = sha(row["head"])
        require(type(row["round"]) is int and row["round"] == index
                and reviewed != plan["head"] and reviewed != row["merge_base"]
                and common(api, tip, reviewed) == sha(row["merge_base"]), "Invalid review revision")
        if prior is not None and prior != reviewed:
            require(common(api, prior, reviewed) == prior, "Unrelated reviewed revisions")
        prior = reviewed
        primary, extra = row["technical"], row["supplementary"]
        for review in (primary, extra):
            fields(review, "model effort verdict evidence")
            evidence(review, seen)
        require(primary["model"] == OPUS and identity(primary, models) != builder
                and primary["verdict"] in ("APPROVE", "CHANGES", "NEEDS_EVIDENCE"))
        require(extra["model"] == ASTRA and identity(extra, models) == "openai"
                and extra["verdict"] in ("CLEAR", "FINDINGS", "UNVERIFIED"))
        ids = row["findings"]
        require(type(ids) is list and (ids or (primary["verdict"], extra["verdict"])
                                              == ("APPROVE", "CLEAR")), "Missing findings")
        for key in ids:
            require(type(key) is str and re.fullmatch(r"[A-Z][A-Z0-9-]{0,39}", key))
            findings.setdefault(key, set()).add(reviewed)
        require(len(ids) == len(set(ids)))
    require(common(api, prior, plan["head"]) == prior, "Correction does not follow review")
    require(type(fixes) is dict and fixes and set(fixes) == set(findings), "Unresolved findings")
    for key, fix in fixes.items():
        fields(fix, "finding correction test before after")
        for field in ("finding", "correction", "test"):
            require(type(fix[field]) is str and fix[field].strip(), "Incomplete correction")
        for side, expected in (("before", "FAIL"), ("after", "PASS")):
            proof = fix[side]
            fields(proof, "head result evidence")
            require(proof["result"] == expected, "Missing failing or passing test")
            evidence(proof, seen)
        require(sha(fix["before"]["head"]) in findings[key]
                and fix["after"]["head"] == plan["head"], "Unbound correction test")


def validate_receipt(api, record, tip, models):
    seen = set()
    kind = record.get("kind")
    if kind == "BUILDER_FIXED":
        fields(record, "kind plan rounds fixes approvals")
        corrected(api, record, tip, models, seen)
        if record["approvals"] == []:
            return "pending"
    else:
        require(kind == "PAIRED", "Unsupported receipt type")
        fields(record, "kind plan approvals")
    paired(record, models, seen)
    return "success"


def verify(api, record, models):
    """Check the latest status against the retained evidence immediately before integration."""
    plan = record["plan"]
    check_plan(plan, models)
    tip = live(api, plan)
    require(validate_receipt(api, record, tip, models) == "success", "Approvals pending")
    readback(api, plan, "success", record["kind"] + " " + fingerprint(record))
    require(live(api, plan) == tip, "Target changed during verification")


def dispatch(api, event, revision, run_id, models):
    owner, current = trusted_default(api)
    require(event["action"] == "review-bound-v1" and event["repository"]["full_name"] == REPO
            and event["sender"]["type"] == "User" and event["sender"]["id"] == owner
            and current == revision, "Only the owner on the current default branch can attest")
    record = event["client_payload"]
    require(type(record) is dict and type(record.get("plan")) is dict)
    plan = record["plan"]
    require(type(plan.get("pr")) is int and plan["pr"] > 0)
    head = sha(plan["head"])
    current_pull(api, plan)  # Do not even send a failure to an unrelated SHA.

    def publish(state, description):
        api(f"statuses/{head}", {"state": state, "context": "review-bound",
                                 "target_url": RUN_URL + str(run_id), "description": description})

    try:
        check_plan(plan, models)
        kind = record.get("kind")
        if kind == "PLAN":
            fields(record, "kind plan")
            tip = live(api, plan)
            state, description = "pending", "PLAN " + fingerprint(plan)
        else:
            tip = preflight(api, plan, models)
            state = validate_receipt(api, record, tip, models)
            description = kind + " " + fingerprint(record)
        require(live(api, plan) == tip and trusted_default(api) == (owner, revision),
                "Revision changed while checking receipt")
    except (ValueError, TypeError, KeyError, OSError):
        publish("failure", "Invalid or stale review evidence")
        raise
    publish(state, description)
    return state


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def github(token=None):
    opener = urllib.request.build_opener(NoRedirect)

    def request(path, data=None):
        url = f"https://api.github.com/repos/{REPO}" + ("/" + path if path else "")
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = "Bearer " + token
        require(data is None or token, "Read-only preflight")
        body = json.dumps(data).encode() if data is not None else None
        if body:
            headers["Content-Type"] = "application/json"
        with opener.open(urllib.request.Request(url, body, headers), timeout=15) as response:
            return json.load(response)
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preflight").add_argument("plan", type=Path)
    commands.add_parser("verify").add_argument("receipt", type=Path)
    commands.add_parser("consume")
    args = parser.parse_args()
    models = json.loads((ROOT / ".github/review-models.json").read_text())["models"]
    if args.command == "verify":
        verify(github(), json.loads(args.receipt.read_text()), models)
        print("Review receipt matches. Check ordinary CI and all integration gates separately.")
    elif args.command == "preflight":
        preflight(github(), json.loads(args.plan.read_text()), models)
        print("Preflight passed for the recorded plan. No approval granted.")
    else:
        require(os.environ["GITHUB_EVENT_NAME"] == "repository_dispatch"
                and os.environ["GITHUB_REPOSITORY"] == REPO
                and os.environ["GITHUB_REF"] == f"refs/heads/{DEFAULT}")
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        print(dispatch(github(os.environ["GH_TOKEN"]), event, os.environ["GITHUB_SHA"],
                       int(os.environ["GITHUB_RUN_ID"]), models))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError):
        sys.exit("Review blocked. Check the trusted workflow, live revision and owner receipt.")
