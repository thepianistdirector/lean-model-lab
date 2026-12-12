# Lean Model Lab

**How much useful AI fits on the hardware you own?** A school has one CPU and a 32 MiB process budget for routing questions. It needs at least 90% accuracy in **each** language. A shortcut gets 11 of 12 right, yet misses one of two Portuguese questions. Reject it.

An independent researcher can test a cheaper training rule on a laptop today. Compare two tiny character predictors below. Keep the failures and count the work.

**School pilot under review** · [Run the bilingual CPU experiment](https://github.com/thepianistdirector/lean-model-lab/blob/5ecd0587494fcd2cf204c8b7aabe2b34d790ca31/docs/SCHOOL-CPU.md) on its [draft revision](https://github.com/thepianistdirector/lean-model-lab/tree/5ecd0587494fcd2cf204c8b7aabe2b34d790ca31). Inspect the Portuguese regression, challenge the correction in Spanish and read a local report with every attempt. The [design brief](docs/SCHOOL-LAB.md) separates this synthetic exercise from the long-term target.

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

### How a comparison can come up empty

For each seed, match the data, updates, targets, evaluation schedule and wall ceiling. Keep failures. Report final loss, time to target, total wall time and peak memory when available. Estimate uncertainty across paired seeds. Equal work here does not guarantee equal operations.

**Illustrative null result.** Give the [draft summary function](https://github.com/thepianistdirector/lean-model-lab/blob/b36769176ec35027a466f5273e3a985b82b92098/src/lean_model_lab/training_ablation.py) five synthetic loss differences (candidate minus baseline) of −0.02, −0.01, 0, +0.01 and +0.02. The mean is zero. The paired 95% bootstrap interval spans −0.012 to +0.012 with 2,000 draws and seed 20261211. This example shows no clear advantage and cannot establish equivalence. These are invented inputs for checking the summary.

**What could an outsider disprove?** Suppose a rule claims to reach the same loss sooner on both supported CPUs. Repeat the registered comparison on the second machine with the same inputs and budgets. A valid run that misses the loss target or fails the promised saving under the original decision rule disproves that two-machine claim. Record a blocked run separately.

## Where this goes

By 2036, let a school or small company run useful AI locally that once required a data center. Seek a tenfold reduction in a named lifecycle resource at comparable quality. Disclose every tradeoff from training through deployment.

[Follow the six school pilot tests](ROADMAP.md#school-pilot--six-two-week-acceptance-tests) alongside the existing research commitments.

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

### First twelve months from adoption

The original dates below are planning windows. Each quarter has an exit test in the [roadmap](ROADMAP.md).

| Quarter | What a researcher should be able to do |
| --- | --- |
| Q1 · Dec 2026–Feb 2027 | Run a CPU comparison in ten minutes, then catch a missing seed in a shared report. |
| Q2 · Mar–May 2027 | Move the same question from Python to one optional device and locate the first size where it loses or no longer fits. |
| Q3 · Jun–Aug 2027 | Check whether the same serving change survives a second engine and a strict output budget. |
| Q4 · Sep–Nov 2027 | Give an independent lab a one-command replay and a reason to doubt the strongest claim. |

**12 months** · An outsider can replay a bounded study and tell where an idea costs more than it saves.

**3 years** · By 2029, an open atlas predicts which combinations fit a device and a quality floor. Check predictions against new workloads and record where they fail.

**5 years** · By 2031, an independent discovery or refutation changes an established training or inference stack. Trace the change to a reproducible study.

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
