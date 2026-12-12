# Review evidence for one revision

This repository adapts the [Build Commons reader at 83ac4e3](https://github.com/thepianistdirector/build-commons/blob/83ac4e327a241276479d77bacda5b25272d54f85/.github/review-bound.md)
in Python. Only the trusted default branch runs the reader. The policy draft
cannot install or authorize itself. Ordinary CI, Gauntlet, the integration
tree and maintainer authorization remain separate checks.

## Before requesting a review

Run the read-only preflight from a clean checkout of the deployed default
branch with the owner's existing GitHub CLI authorization. Substitute the PR
number and the three verified identities. Stop on any error, a mismatch with
the quest contract, or a completed third round.

```sh
python3 -I tools/review_comments.py preflight PR_NUMBER gpt-6.3-astra@high claude-opus-5-5@high gemini-4-neon@high
```

The first role is the actual author. Use the literal argument `external` only
for a non-owner contributor without a model declaration. Use two other
independent families. The reader compares deployed files, model support,
owner access, the open PR, its current target and merge base, and the actual
workflow run behind the missing-approvals status. An absent workflow,
startup failure, stale status or unavailable receipt path blocks spending.
Immediately before integration repeat with `verify` in place of `preflight`.
This replays the current evidence and checks its successful status. A
retargeted PR can still display an old commit status.

## What the reader accepts

The default branch wakes on PR conversation comments and completion of CI
or the permissionless PR edit notification. It uses only GitHub reads and a
single commit status named `review-bound`. It reads all pages of current
comments, checks for ambiguous heads and rechecks the live revision before
reporting. No PR code, artifact, body summary or candidate registry is
authoritative. The previous dispatch format remains historical test coverage.
It has no workflow entry point.

A model-authored description needs exactly one `Built-by: MODEL_ID` line and
one `Built-by-effort: high` line. Use the actual model and effort. Only
OpenAI also accepts `xhigh`. The active OpenAI ID is `gpt-6.3-astra`.
Preserve `gpt-6.2-astra` as history only. Generic labels, aliases and the
medium-specific Neon model are ineligible. Do not infer a missing identity.

Only the repository owner's original unedited comments count. Each starts
with `<!-- review-bound v1 -->` followed by one fenced JSON object with the
language tag `json`. Keep private reports, credentials and personal details
out of comments. Preserve objections and use new records for changes.
The owner verifies the private source material. The reader checks the
attestations and their bindings and never runs commands from evidence.

- Bind every review to `head_sha`, `base_sha` (the actual merge base),
  `pr_body_sha256` (trimmed UTF-8 description), `author_model`,
  `author_effort` (omit for external), integer `round` from 1 through 3,
  `reviewer_model`, `effort`, `verdict` and `findings` (stable IDs).
  Use full lowercase commit IDs and SHA-256 digests.
- Ordinary votes need `APPROVE`, empty findings and distinct full
  `review_id` or `evidence_sha256` digests. A later objection withdraws
  that family's vote even with missing effort. Two independent approvals
  on the current revision are required. Supplementary inspection never votes.
- A normal `BUILDER_FIXED` record retains the correction proof below without
  outage fields. It needs the two ordinary current votes to pass.

### Withdrawal history

The existing status context stores a checkpoint for the PR and head. Each
`rb1` checkpoint includes the number of owner records and two full SHA-256
digests encoded as unpadded base64url. One binds the ordered comment IDs and
records, the other binds the live revision. The reader checks all pages of
prior statuses. Each recorded sequence must still be an unchanged prefix.
Statuses can block a decision but cannot supply a vote. A recorded deletion
or edit of marked owner evidence blocks that head even if the original record
is gone. Preserve objections and append any later reapproval. An incomplete
read blocks verification.

## Closed historical exception

The [trusted registry](../.github/review-models.json) contains a fixed
`groupedReviews` archive. The four supplied rows all require correction.
An empty archive grants nothing. Only the original owner PR in this
repository can use this route. Keep the original owner records in order.
An additional intervening or later record, even between the technical and
supplementary comments, blocks recovery. Never delete objections.

The final owner record uses the same author, head, merge base, body and round
fields, omits `reviewer_model`, and includes `mode` equal to
`neon-quota-outage`, `repo`, integer `pull_number`, live `target_sha`,
`evidence_sha256` and `quota_evidence_sha256`. The archive pins all of
these digests and the exact candidate. The two source comments per round
use the corresponding full provider hashes as `review_id`.

1. An unchanged candidate requires an explicit matching archive entry.
   The final `kind` is `grouped_review`, the verdict is `RECORDED`, and
   `technical` and `supplementary` point to the original numeric comment
   IDs. Both comments must include the pinned evidence digest. Only Opus
   `APPROVE` and supplemental Astra `CLEAR` with empty findings qualify.
2. A corrected candidate uses `kind` equal to `builder_correction` and
   `verdict` equal to `BUILDER_FIXED`. Supply exactly three ordered
   `rounds`. Each contains `round`, `head_sha`, `base_sha`, `technical`
   and `supplementary`. Preserve the actual outcomes in each source pair.
   The two earlier rounds also match `priorRounds`. Both source records for
   each round must match that round's archived description digest in the
   trusted registry's `reviewedBodies` map, keyed by decimal PR number and
   then by round ("1", "2", "3"). Use SHA-256 of the original trimmed UTF-8
   description. The current archive lacks these pins, so all four historical
   corrections remain blocked. Never infer them from matching comments or
   the current description. The final reviewed
   parent needs an actual Opus approval. Unverified findings block recovery.
3. Include one `fixes` entry per finding with `id`, `finding`,
   `correction`, `test`, `before` and `after`. This lab requires structured
   test proof instead of free text. Each observation has `head`, `result`
   and a distinct 64-character lowercase hex `evidence` digest. Use `FAIL` on a reporting revision
   and `PASS` on the corrected head. Retain actual results privately.
4. Bind `reviewed_parent` to the sole parent of the candidate. Supply
   nonempty `checks` and integer `check_run_id` (the Actions workflow
   run ID). The reader requires successful pull-request CI from this
   repository's `.github/workflows/ci.yml` and a completed, successful
   `verify` job on the exact corrected commit. An integration run or a
   differently named workflow cannot substitute.

The [offline tests](../tests/test_review_comments.py) use synthetic records.
They create no GitHub comments, votes or statuses.
