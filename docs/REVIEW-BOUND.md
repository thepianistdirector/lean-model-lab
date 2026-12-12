# Review evidence on one revision

The repository owner attests to the original model identities, effort, findings
and retained evidence. GitHub authenticates the sender. The consumer verifies
the binding and the shape of those records. It cannot inspect private reports,
infer model identity from a commit, or certify that a model actually ran.
Do not submit guesses, example records, private content or credentials.

The workflow is available only after it lands on the default branch. It listens
for the `review-bound-v1` event through GitHub's
[repository dispatch endpoint](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event).
It reads the event as data. Only the default revision of the consumer and
model policy runs with commit-status permission. No PR checkout, candidate
policy, description, artifact or review comment supplies authority.

## Before spending review effort

1. Check the active quest's scope, model contract, owner and review budget.
   Stop if the review limit is reached or either independent family is unavailable.
2. Retain a private UTF-8 JSON plan. Use the integer PR number in `pr`, the
   numeric GitHub PR author's ID in `author_id`, the target branch in `target`,
   and full lower-case commit IDs in `head` and `merge_base`. Use the actual
   common ancestor with the live target, including on stacked branches.
   Include `builder` and an ordered pair of `reviewers`. Each has exactly
   `model` and `effort`.
3. Use exact active IDs in [the trusted policy](../.github/review-models.json).
   All three families must differ. Require `high`, also allowing `xhigh` for
   OpenAI. A medium model cannot be promoted by an effort label.
   Preserve `gpt-6.2-astra` only for an actual historical builder. Never
   substitute a newer author identity or use this exception for reviewers.
4. The owner sends a dispatch with `client_payload` containing `kind` equal to
   `PLAN` and `plan` containing that object. Wait for completion. The status
   stays pending. Keep one delivery in flight per PR.
5. Run the following read-only command from the trusted default checkout.
   It checks the current PR and merge base, the model contract, the active
   workflow and a successful owner dispatch for this plan on the current
   default revision. Any error blocks the audit. A draft of the consumer
   cannot pass its own preflight.

```sh
python3 -I tools/review_bound.py preflight /path/to/plan.json
```

## Return evidence

Keep the exact `client_payload` privately. Each `evidence` value identifies a
distinct retained record by its full lowercase SHA-256 or 16-hex prefix.
Preserve original verdicts. Do not use an aggregate digest as several
reviewer records. If evidence is missing, keep the PR pending.

- **PAIRED** uses `kind`, the unchanged `plan` and `approvals`. Each of the
  two approvals in plan order has `model`, `effort`, `verdict` equal to
  `APPROVE`, `evidence`, `head` and `merge_base` for the planned revision.
- **BUILDER_FIXED** also requires `rounds` and `fixes`. This final correction
  route preserves the prior paired history without calling for a fourth audit.
  Send an empty `approvals` array when no current pair exists. That records a
  pending correction. Only a real current independent pair can turn the
  review status green.
- Each of the three ordered rounds includes `round` (1, 2, 3), reviewed `head`,
  `merge_base`, `technical`, `supplementary` and a `findings` list of IDs.
  Each review has `model`, `effort`, `verdict` and `evidence`. Opus 5.5
  technical outcomes are `APPROVE`, `CHANGES` or `NEEDS_EVIDENCE`. Astra
  6.3 supplementary outcomes are `CLEAR`, `FINDINGS` or `UNVERIFIED`.
  Supplementary inspection never counts as an approval. All reviewed
  revisions must precede the correction and have verifiable ancestry.
- Key `fixes` by every reported finding ID. Each entry has `finding`,
  `correction`, `test`, `before` and `after`. Each test record has `head`,
  `result` and `evidence`. Require `FAIL` on a revision reporting the
  finding and `PASS` on the corrected head. Leave unresolved findings open
  outside this route. The [offline tests](../tests/test_review_bound.py)
  illustrate the schema with synthetic records only.

## Before integration

Run the read-only check on the retained final payload. Commit statuses are
attached to a SHA. An old status can remain visible after retargeting or a
change to the common ancestor. The check recomputes the binding and looks up
the producing workflow run. A changed plan, new default revision, failed
delivery or missing receipt blocks integration.

```sh
python3 -I tools/review_bound.py verify /path/to/final-payload.json
```

The `review-bound` status carries a digest and run link. It grants no native
GitHub approval. Check ordinary CI, the integration tree, quest restrictions
and maintainer authorization separately. A green workflow job that posted
a pending status is insufficient.
