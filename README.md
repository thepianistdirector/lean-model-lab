# Lean Model Lab

![An open laptop and one modest graphics card on a desk, with a small lab of model blocks and test chambers rising from the screen](docs/assets/tanduna/cover.jpg)

Lean Model Lab lets one person with an ordinary laptop, or a single gaming graphics card, test ideas for making AI language models cheaper, faster or smarter, and find out honestly whether those ideas work.

Big claims about AI efficiency usually come from labs with huge budgets, and outsiders can rarely check them. Here, every experiment is compared fairly against a baseline, every cost is counted, failed attempts are kept, and every result is exported with its full evidence. A one-command re-check that anyone can run is planned for January. Free and open source (AGPL-3.0), and everything runs on your own machine.

## Where the project stands

### What works today

- A machine check that tells you in seconds whether your computer is ready.
- A catalog of 40 known efficiency techniques, each with its published sources and the known ways they conflict with each other.
- A way to write down an experiment plan and seal it, so it cannot be quietly changed after you see the results.
- Fair comparisons of a small open model running on your own processor, with every cost counted and an offline report you open in a browser.
- Crash-safe runs: an interrupted experiment can be recovered without losing or inventing data.
- A tiny language-model trainer written in plain Python, for trying training ideas in seconds on a laptop.

### What does not exist yet

- Training on a graphics card, and running models on engines other than the one supported today.
- Measured energy use.
- A one-command check of someone else's published study.
- Many-seed training comparisons with automatic checks for cherry-picking.
- Any independently confirmed breakthrough. That is the point of the project, and the roadmap below is how we get there.
- A public release package. The current version is a release candidate.

### Technical detail

- **Available today (`1.0.0` local candidate `v1.0.0-rc.1`; no public release yet):**
  - **Model-free research control plane:** Source-backed catalog of inference and training techniques, research proposal validation/freezing/verification, composition interaction analysis, immutable recipes (`v1`–`v3`), strict independent anti-gaming evaluation, and an offline accessible HTML workbench.
  - **Real CPU inference & serving workflow:** Pinned `llama.cpp` profiles (`Qwen2.5-0.5B` and `Qwen2.5-14B-Instruct`), durable crash/recovery journaling, full-wall cost accounting, and redacted evidence exports.
  - **On `main` since the `v1.0.0-rc.1` tag (not in the tagged candidate) — environment preflight and reference trainer:** `lean-model-lab doctor` checks Python, workspace, the frozen workload, disk/memory visibility and optional backends without loading models; `lean-model-lab train` runs a deterministic pure-Python tiny-LM training contract and reference trainer (first rung of the M3 training ladder; a CPU reference for mechanism tests, not an LLM quality claim).
  - **Three completed bounded local research studies** (quality-constrained prefix-cache serving, negative candidate dependency-slicing & empirical routing controller, and systems prefix-reuse vs omission) plus separate three-cell reproduction receipts — see [Findings Overview](docs/release/FINDINGS-OVERVIEW.md), [PROGRESS.md](PROGRESS.md), and [STATUS.md](STATUS.md).
- **Explicitly out of scope at this stage:** Paid cloud/GPU spend, distributed multi-node clusters or training frontier-scale LLMs right now, and multi-user SaaS dashboards (100% local-first and offline-reproducible).

## Roadmap

The same roadmap, with the milestone detail, is in [ROADMAP.md](ROADMAP.md); every quest for the next three months is published on [Tanduna](https://tanduna.com/projects/lean-model-lab) and listed in [tanduna/quests.json](tanduna/quests.json).

### Next 3 months (December 2026 to early March 2027)

**Month 1, December: open the doors.** The first wave, *First contributor quests* (Dec 8 to 21, already published), adds the everyday tools people asked for first: readable catalog tables, a quick end-to-end check, a study comparison command, a faster resource monitor, paired training comparisons, training audits, a common interface for engines, an optional PyTorch engine, energy measurement and more catalog entries. The second wave, *A newcomer is running in five minutes* (Dec 22 to Jan 4), makes the first visit painless: a glossary in plain words, a tested ten-minute tutorial, error messages that say what to do next, a ready-made development container, templates for pull requests, a one-command install, a working example in every command's help, and checks on every supported Python version, from 3.12 to 3.14. When it is done, a stranger can go from download to a first result without asking anyone.

**Month 2, January: make results checkable.** *Anyone can re-check a published study* (Jan 5 to 18) adds a small demonstration study, a one-command re-check that detects tampering and inconsistent tables, a machine fingerprint for every report, a reproduction report you can post, a CI guard that runs the re-check on every change, a check that tells a reproducer what their machine is missing, exports that are byte-identical on every machine, a view of where every number came from, and a checked list of outside reproductions. *The tiny trainer becomes a real lab bench* (Jan 19 to Feb 1) adds learning-rate schedules, normalization choices, loud failure reports, exact resume after interruption, practice datasets with known answers, a readable report for every training run, cost counted in operations as well as seconds, a tiny attention model next to the MLP, a sealed test split that tuning never sees, and a way to read what a trained model writes.

**Month 3, February to early March: make claims honest and portable.** *Training claims get audited* (Feb 2 to 15) adds many-seed runs that keep every outcome, sealed pre-registration of what counts as success, sealed evidence bundles, a cherry-picking detector, a permanent home for negative results, error bars on every comparison, a helper that says how many seeds a comparison needs, a check that refuses comparisons with unequal budgets, a plain one-page summary of each comparison and an append-only log of every run. *One recipe, two engines* (Feb 16 to Mar 1) runs the same training recipe on plain Python and on PyTorch with matching results, checked automatically, adds a one-step MLX parity check for Macs, defines model sizes from 1 to 150 million parameters, and checks that a model fits in memory before a run starts. *First community study* (published on Tanduna for Mar 2 to 7; the proposed six-wave grouping in [tanduna/quarter-plan.json](tanduna/quarter-plan.json) moves it into Feb 16 to Mar 1, once Tanduna can re-plan published quests) adds a guided way to contribute catalog entries and publishes the first pre-registered study, an honest comparison of two optimizers across ten seeds, whatever the outcome.

### Where this is going

One person with a laptop or a single gaming graphics card can find, prove or refute a big leap in how language models are trained or run, and anyone else can check that result in minutes. Efficiency claims no longer depend on who owns the biggest cluster or makes the loudest announcement: every claim ships as a sealed package that re-runs with one command, failed attempts stay on the public record next to the successes, and a result is trusted because it held up on many different machines, not because of who published it. Models trained and served with recipes proven in the lab run on ordinary laptops at a quality that today needs a data centre.

### The next 12 months

By November 2027 you can point the lab at a question and get a bounded, honest answer on your own machine. It checks more than 50 catalogued techniques and their known conflicts, drafts the tests that could prove the idea wrong, runs a confirmation, and exports a sealed package anyone can re-run. Training and serving experiments run on a laptop or one graphics card, with energy measured, and at least ten community studies have been re-checked by people outside the project.

**Q1 · Dec 2026–Feb 2027 (now): Open the doors: easy first runs, studies anyone can re-check, audited training.** By the end, you can go from download to a first result in ten minutes, re-check any published study with one command, and run a training comparison across many seeds that is pre-registered and audited for cherry-picking. Today none of that is possible without reading the code.

**Q2 · Mar–May 2027 (next): From laptop toy to one graphics card.** By the end, you can take an idea proven on the tiny laptop trainer and run the same recipe on one graphics card with models of 1 to 150 million parameters, using PyTorch or Apple's MLX, and compare architectures and optimizers by time-to-quality. Today you can only train a toy model in plain Python.

**Q3 · Jun–Aug 2027 (later): Fair serving comparisons across engines, with energy measured.** By the end, you can compare ways of running models (compression, speculative decoding, memory-saving caches) across several engines through one common interface, with true worst-case response times, memory use and measured energy. Today only one engine is supported and energy is not measured.

**Q4 · Sep–Nov 2027 (later): Point the lab at a question and get an honest answer.** By the end, you can point the lab at a question. It checks more than 50 catalogued techniques and their known conflicts, drafts the tests that could prove the idea wrong, runs a bounded confirmation on your machine, and exports a self-contained discovery package. At least ten community studies will have been re-checked by people outside the project, and a public 1.0 release will be available once the owner approves it.

### In 3 years

Lean Model Lab becomes the open proving ground where efficiency claims about language models get tested before people believe them. Hundreds of studies, both confirmed and refuted, sit in a public record, and each one can be re-run with a single command. Many people run the same recipe on their own machines and compare, so a result is trusted because it held up on very different hardware, not because of who published it. A researcher with a laptop and one graphics card can find, prove and publish a two- to ten-fold efficiency gain that holds across engines, and papers cite lab packages as their evidence.

### In 5 years

Making capable language models cheaper and better is no longer something only big labs can do or judge. The lab's public record is where the field checks what really works. At least one major efficiency method found or confirmed by independent contributors is in everyday use. Models trained with lab-proven recipes run on ordinary laptops at a quality that today needs a data centre. A claim of a ten-fold leap comes with a package anyone can re-run, or it is not taken seriously.

## Quick Start

The quick start targets the `main` branch (`doctor` and `train` are not in the `v1.0.0-rc.1` tag). Requires Python 3.12+ (core package uses only the Python standard library; no third-party packages required).

```sh
# 0. Check your environment and checkout (model-free, no network)
PYTHONPATH=src python3 -m lean_model_lab doctor

# 1. Inspect the source-backed technique catalog and registered mechanisms
PYTHONPATH=src python3 -m lean_model_lab research catalog
PYTHONPATH=src python3 -m lean_model_lab research mechanisms

# 2. Validate the frozen 128-request synthetic workload contract (model-free)
PYTHONPATH=src python3 -m lean_model_lab trace validate workloads/synthetic-key-copy-v1.json

# 3. Validate the canonical plan, immutable lineage hashes, and projections
python3 tools/validate_plan.py --self-test

# 4. Run the full unit test suite (model-free; no model weights downloaded)
mkdir -p .cache/tmp
PYTHONPATH=src TMPDIR=.cache/tmp python3 -m unittest discover -s tests -v
```

Train the default tiny character-level model with the deterministic reference trainer (pure Python, under a second on a laptop CPU; every step, held-out evaluation and nanosecond is in the ledger):

```sh
PYTHONPATH=src python3 -m lean_model_lab train create-recipe --output .cache/train-recipe.json
PYTHONPATH=src python3 -m lean_model_lab train run --recipe .cache/train-recipe.json --output .cache/train-run.json
```

Build and run a standalone local zipapp archive without installing a package:

```sh
python3 tools/build_archive.py --output .cache/lean-model-lab.pyz
python3 -I .cache/lean-model-lab.pyz trace validate workloads/synthetic-key-copy-v1.json
```

Evaluate a raw attempt directory and generate an offline HTML report:

```sh
PYTHONPATH=src python3 -m lean_model_lab evaluate \
  --workload path/to/workload.json --config path/to/config.json \
  --attempts path/to/attempts --output .cache/result.json --html .cache/report.html
```

For real `llama.cpp` CPU inference runs, recovery, and offline evidence bundle inspection, follow [docs/FIRST-RUN-V1.md](docs/FIRST-RUN-V1.md) and [docs/RUNBOOK-V1.md](docs/RUNBOOK-V1.md).

## How to Contribute

Contributions are welcome from independent researchers and ML/systems engineers:

1. **Via GitHub PR (active today):** Pick an open issue labeled `quest` or `good first issue` (see [#4–#52](https://github.com/thepianistdirector/lean-model-lab/issues?q=is%3Aissue+is%3Aopen+label%3Aquest)) or browse the [249 contributor tasks](TASKS.md), read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md), write a failing test first, and open a focused pull request against `main`.
2. **Via [Tanduna](https://tanduna.com/projects/lean-model-lab):** Project coordination lives on Tanduna (`https://tanduna.com/projects/lean-model-lab`). The in-repo quest catalog lives in [tanduna/quests.json](tanduna/quests.json) (validated in CI by `tools/validate_quests.py`; pick a `status: OPEN` quest whose prerequisites are met). The [Tanduna project page](https://tanduna.com/projects/lean-model-lab) carries the same roadmap and the open quests as published tasks, bound to this GitHub repository.

See also [ROADMAP.md](ROADMAP.md), [ARCHITECTURE.md](ARCHITECTURE.md), [EXPERIMENTS.md](EXPERIMENTS.md), [docs/RESEARCH-MISSION.md](docs/RESEARCH-MISSION.md), and [PROGRESS.md](PROGRESS.md).

## Scientific Boundaries & License

- **No gaming:** No efficiency or quality claims from dropped requests, shortened outputs, changed tokenizers, data leakage, relaxed quality gates, or hidden compilation/startup/evaluation/retry costs. Missing telemetry stays `UNAVAILABLE`, and negative/inconclusive findings remain permanently visible.
- **License:** Original source, documentation, and synthetic fixtures are licensed under **AGPL-3.0-only** — see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). No third-party model weights or backend binaries are redistributed in this repository.
