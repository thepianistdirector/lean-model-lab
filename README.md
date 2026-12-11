# Lean Model Lab

**Would a cheaper training rule still look good if it had to do the same work?** If you work independently, start on a laptop. Train a tiny character predictor on synthetic sentences, change one optimizer and check what the cheaper rule costs in prediction errors.

[Work through the comparison](docs/CPU-EXAMPLE.md) · [Find a quest](https://tanduna.com/projects/lean-model-lab) · [Check the evidence](PROGRESS.md)

## Try it on a CPU

Use Python 3.12+ and a POSIX shell on `main`. The commands after checkout use only the standard library, offline. The older release candidate lacks these training commands.

```sh
git clone https://github.com/thepianistdirector/lean-model-lab.git
cd lean-model-lab
export PYTHONPATH=src
python3 -m lean_model_lab doctor
run=$(mktemp -d)
python3 -m lean_model_lab train create-recipe --output "$run/base.json"
python3 -m lean_model_lab train run --recipe "$run/base.json" --output "$run/base-run.json"
```

Look for `COMPLETED` and compare the initial and final validation loss. Lower means the model assigned more probability to unseen next characters. Check the ledger for **120 updates × 8 targets = 960 training targets** and five evaluations including step zero. Save the directory. A rerun needs a fresh path.

**First contribution** · Try [Q-031](https://github.com/thepianistdirector/lean-model-lab/issues/40). Write a failing test for a seeded copy task that leaks examples between splits. Check the [live claim](https://tanduna.com/projects/lean-model-lab/quests/tsk_b64ee7d9c5bf1491d91f523357d96b61) and [contribution rules](CONTRIBUTING.md) first.

## What can I conclude?

One run checks the plumbing. It cannot establish a speedup, uncertainty across seeds or a memory advantage. The trainer logs elapsed time and losses. Its single-run ledger has no peak memory or energy measurement. Keep the failures. The [worked example](docs/CPU-EXAMPLE.md) shows how to reject a misleading comparison.

- Browse 40 techniques and their sources with `python3 -m lean_model_lab research catalog`. Check [registered mechanisms](docs/RUNBOOK-V1.md) before assuming execution support.
- Inspect [three bounded CPU investigations](docs/release/FINDINGS-OVERVIEW.md), including a negative context-slicing result. Inference requires separately prepared weights and a pinned llama.cpp build. [Package instructions](docs/FIRST-RUN-V1.md) apply to the local candidate.
- GPU training, automatic claim audits and one-command independent study replay are targets. Public release and external validation [remain open](BLOCKERS.md).

## Where this goes

Give one researcher with a laptop the tools to challenge a 10× efficiency claim. A second person should be able to find the losing cases, check the costs and repeat the test.

### Next 3 months · Six demos

**Wave 1 · Dec 8–21: Can a cheaper optimizer lose?**

Compare two optimizers on identical examples. Trace a failed seed and distinguish wall time, memory and unavailable energy. Catalog and adapter work can proceed independently. Stop if a missing evaluation passes audit or an unfinished pair earns a win.

**Wave 2 · Dec 22–Jan 4: Repeat the first run from a clean checkout**

Follow the tutorial, inspect catalog support and recover from one bad input without downloading weights. Stop if a documented command fails or a missing source passes.

**Wave 3 · Jan 5–18: Find the altered number in a study**

Check the demo offline, trace a cell to raw evidence and share a reproduction report. Stop if a changed row escapes detection or a table check counts as a model rerun.

**Wave 4 · Jan 19–Feb 1: Change one training rule and replay it**

Train on a known-answer task, resume at a checkpoint and inspect the curve. Architecture and tokenization extensions use separate controls. Stop if resume changes the weights or tuning sees test text.

**Wave 5 · Feb 2–15: Challenge a result before accepting it**

Register a comparison, account for all seeds and costs, then rerun its bundle with a deliberate defect. Stop if a missing seed passes, an interval hides failures or an edited bundle reruns.

**Wave 6 · Feb 16–Mar 1: Try to disprove two community hypotheses**

Prepare ten-seed optimizer and normalization studies. Check optional engine parity and measure mechanism overhead separately before generalizing. Stop if a claim lacks a prior decision rule, a matched baseline or an approval for publication.

### Targets through November 2027

| Quarter | What a researcher should be able to do |
| --- | --- |
| Q1 · Dec 2026–Feb 2027 | Run a CPU comparison in ten minutes, then catch a missing seed in a shared report. |
| Q2 · Mar–May 2027 | Move the same question from Python to one optional device and locate the first size where it loses or no longer fits. |
| Q3 · Jun–Aug 2027 | Check whether the same serving change survives a second engine and a strict output budget. |
| Q4 · Sep–Nov 2027 | Give an independent lab a one-command replay and a reason to doubt the strongest claim. |

**12 months** · An outsider can replay a bounded study and tell where an idea costs more than it saves.

**3 years** · Compare hundreds of rerunnable studies across hardware families, including contradictory results.

**5 years** · Trace a method from its first failed trial to adoption in an open tool.

See [success criteria](ROADMAP.md), [quest contracts](tanduna/quests.json) and the [release ledger](TASKS.md). The six demos group work across published plans. Always check live prerequisites.

## Check a change

```sh
python3 tools/validate_plan.py --self-test
python3 tools/validate_quests.py
mkdir -p .cache/tmp
PYTHONPATH=src TMPDIR=.cache/tmp python3 -m unittest discover -s tests -v
```

[Architecture](ARCHITECTURE.md) · [Research mission](docs/RESEARCH-MISSION.md) · [Experiment rules](EXPERIMENTS.md) · [AGPL-3.0-only](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

![Illustration of a laptop and model experiments](docs/assets/tanduna/cover.jpg)
