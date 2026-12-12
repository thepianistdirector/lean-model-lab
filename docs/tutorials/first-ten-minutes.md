# First ten minutes on a CPU

Use Python 3.12+ in a POSIX shell. Copy the lines after the dollar signs. Only the clone needs a connection. If you have a checkout already, start at the repository root and skip the first block.

```sh
$ git clone https://github.com/thepianistdirector/lean-model-lab.git
$ cd lean-model-lab
```

## 1. Check the machine

```sh
$ PYTHONPATH=src python3 -m lean_model_lab doctor --json
```

Look for an OK workspace and Python check. Optional engines may be absent. If the workspace check fails, locate the directory containing WORKSPACE.json and run the command there.

## 2. Separate an idea from a result

```sh
$ PYTHONPATH=src python3 -m lean_model_lab research catalog
$ PYTHONPATH=src python3 -m lean_model_lab research propose --mechanism dependency-slice-v1 --output demo/proposal.json
$ PYTHONPATH=src python3 -m lean_model_lab research validate demo/proposal.json
$ PYTHONPATH=src python3 -m lean_model_lab trace validate workloads/synthetic-key-copy-v1.json
```

The catalog lists techniques with sources. The proposal asks whether part of an input could safely be left out. Match the proposal hashes and look for `RESEARCH_PROPOSAL_ONLY`. The trace check verifies the synthetic workload. None of these commands runs inference.

## 3. Inspect a real training ledger

This separate experiment fits a tiny character predictor to synthetic sentences. It does not test the inference proposal.

```sh
$ PYTHONPATH=src python3 -m lean_model_lab train create-recipe --output demo/recipe.json
$ PYTHONPATH=src python3 -m lean_model_lab train run --recipe demo/recipe.json --output demo/run.json
```

Open `demo/run.json` and check `status`, `accounting` and `evaluations`. For the default completed run, 120 updates of eight targets each give 960 targets. Look for evaluations at 0, 30, 60, 90 and 120 updates. A lower final loss means the predictor assigned more probability to the held-out characters. That alone cannot establish an efficiency gain.

Keep failures and the original output. To repeat, use a fresh folder name in place of every `demo/` path. If the loss changes, compare recipe digests and Python versions first.

[Glossary](../GLOSSARY.md) · [Contribution guide](../../CONTRIBUTING.md)
