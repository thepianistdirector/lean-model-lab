# Contributing to Lean Model Lab

Try the [CPU comparison](docs/CPU-EXAMPLE.md) first. A useful contribution can be a test that catches a misleading win.

1. Read [AGENTS.md](AGENTS.md) and [progress](PROGRESS.md). Pick an OPEN record in [quests.json](tanduna/quests.json). Start with its `first_test`, check `depends_on` and respect `excludes`, `scope_paths` and `max_changed_lines`. Its test command is a delivery check and may name files the quest creates.
2. Check the [live project](https://tanduna.com/projects/lean-model-lab), issue, current revision and existing PRs. For Tanduna credit, claim the ready quest with your linked account and follow its branch or Quest link rule. Stop on a claim or scope conflict. Keep replacements closed.
3. Record the failing case on the latest main. Keep development fixtures small, synthetic or openly licensed. Leave sealed sets, frozen evaluations and historical results untouched.
4. Run the quest command from the repository root after creating `.cache/tmp`. Include exact inputs, failures, limits and test output in a draft targeting main. Recheck the diff and green CI on the current head SHA. Verify acceptance on merged main before recording completion.

Before merge, require two independent approvals on the current head SHA from different model families. Exclude the builder’s family. For an OpenAI builder, the reviewers are Opus 5.5 and Gemini 4 Neon. For other builders, use the two remaining families. Check exact model IDs against the active [review allowlist](.github/review-models.json) and the applicable quest requirements. OpenAI reviews require effort high or higher. [PR #118](https://github.com/thepianistdirector/lean-model-lab/pull/118) proposes `gpt-6.3-astra`. A pending change grants no eligibility. If a required reviewer or check is unavailable, keep the PR in draft.

## Workflow & Pull Requests

- **One bounded task per branch and PR.** Keep PRs focused, auditable, and easy to review.
- **Test first.** Add a test that fails before your change and passes after. Core code must remain Python 3.12+ standard-library-only; optional dependencies (such as PyTorch or MLX for future adapters) must stay cleanly gated so `unittest` passes without them.
- **Run verification before opening a PR:**
  ```sh
  python3 tools/validate_plan.py --self-test
  mkdir -p .cache/tmp
  PYTHONPATH=src TMPDIR=.cache/tmp python3 -m unittest discover -s tests -v
  ```
- **Plan & roadmap updates:** `plan/tasks.json` is the canonical task/evidence ledger. Never hand-edit `ROADMAP.md`, `TASKS.md`, or `plan/tanduna-export.json`; edit `plan/tasks.json` and run `python3 tools/generate_plan.py`, then verify with `python3 tools/validate_plan.py --self-test`. Never modify `plan/lineage/821c6364/*`.
- **Language:** Write code, documentation, and commit messages in English.
- **PR description:** Explain the problem, your solution, the exact commands and test results you ran, and honest limitations. Submitting a PR does not authorize automatic merge, release, or paid resource spend; Lucas Santana is the project maintainer.

## Scientific & Evidence Invariants

- **Never weaken a contract to go green.** Do not weaken metrics, tolerances, holdouts, token-parity checks, or privacy boundaries.
- **No gaming:** No speedup or quality gain from dropping requests, shortening outputs, altering tokenizers, leaking validation data, skipping training steps, skipping quality evaluation, or hiding compile/startup/evaluation/retry costs.
- **Keep negative results visible:** Record failed, nonconvergent, OOM, cancelled, and inconclusive attempts. Test fixtures, synthetic previews, and profiler projections are never reported as measured model performance.
- **No unauthorized spend or data:** No private prompts, unauthorized model weights, arbitrary untrusted code execution, or unapproved cloud/GPU spend.
- **Fresh output paths:** Preserve frozen study directories; use a fresh output directory for any corrective run.

For upcoming demos and their rejection criteria see the [roadmap](ROADMAP.md).

## Reporting Runtime Problems & Security

- For runtime issues, include the exact CLI hash/commit, recipe, environment, command, expected behavior, and observed error. See [docs/COMPATIBILITY-AND-TROUBLESHOOTING.md](docs/COMPATIBILITY-AND-TROUBLESHOOTING.md).
- Do not post sensitive vulnerabilities, personal data, or credentials publicly; contact the maintainer through a private channel.

## License

Contributions of original material must be compatible with **AGPL-3.0-only** ([LICENSE](LICENSE)). Preserve third-party licenses and notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and cite papers precisely without copying copyrighted text or datasets without rights.
