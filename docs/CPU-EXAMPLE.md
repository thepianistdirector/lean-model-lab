# Does a simpler update rule cost accuracy?

Run the [quickstart](../README.md) first. Keep the same shell. The baseline uses AdamW, which tracks two moving statistics per parameter. SGD avoids that state. The hypothesis is that SGD can simplify each update while reaching the same held-out loss. Decide before running to reject that hypothesis for this fixture if final loss increases. Treat missing work or a failed run as inconclusive. If AdamW improves and SGD completes the same work without improvement, record a loss for SGD.

## Change one thing

Use the baseline learning rate of 0.02 for both. Keep the same initialization, character windows, training order, evaluation schedule and wall ceiling. This question concerns one setting. A fair tuning study would give each side the same search budget.

```sh
python3 - "$run" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
recipe = json.loads((root / "base.json").read_text())
recipe["optimizer"] = {"name": "sgd", "learning_rate": 0.02}
with (root / "candidate.json").open("x") as out:
    json.dump(recipe, out)
PY
python3 -m lean_model_lab train validate-recipe "$run/candidate.json"
python3 -m lean_model_lab train run --recipe "$run/candidate.json" --output "$run/candidate-run.json"
```

## Inspect both ledgers

```sh
python3 - "$run" <<'PY'
import json, pathlib, sys
a, b = [json.loads((pathlib.Path(sys.argv[1]) / (name + "-run.json")).read_text())
        for name in ("base", "candidate")]
for run in (a, b):
    cost = run["accounting"]
    print(run["status"], run["recipe_digest"], cost, run["final_validation_loss"])
    if (run["status"] not in ("COMPLETED", "NONCONVERGENT") or cost["tokens_trained"] != 960
            or cost["steps_completed"] != 120
            or [e["step"] for e in run["evaluations"]] != [0, 30, 60, 90, 120]
            or cost["total_ns"] > 60_000_000_000):
        raise SystemExit("Inconclusive. Retain both ledgers.")
for field in ("data", "seed", "model", "budget"):
    if a["recipe"][field] != b["recipe"][field]:
        raise SystemExit("Unmatched " + field)
if a["status"] != "COMPLETED":
    raise SystemExit("Inconclusive. The reference did not improve.")
if b["status"] == "NONCONVERGENT":
    print("SGD lost. It completed the matched work without improving.")
print("SGD minus AdamW", b["final_validation_loss"] - a["final_validation_loss"])
PY
```

A positive difference means SGD lost on this measure, even if its elapsed time was shorter. For example, hypothetical losses of 1.4 and 1.2 give +0.2. A negative difference favors SGD. Read the initial loss too. Improvement over initialization alone says nothing about beating the baseline.

## What to keep

- Save both JSON files per arm, the output of `git rev-parse HEAD`, Python version and command lines. The default synthetic corpus has 1,673 training windows and 417 validation windows. Training samples with replacement. Each evaluation reads the same 417 validation windows.
- Compare `total_ns`, including setup and evaluation, alongside loss. The trainer clock excludes interpreter startup and writing the file. Equal targets do not guarantee equal operations. Peak memory and energy are unavailable in this ledger. Fewer optimizer buffers alone cannot establish a lower process peak.
- One seed cannot estimate uncertainty across seeds. Repeat in fresh directories with a seed list chosen in advance, changing the same seed on both sides. Keep every failure, time limit and nonconvergent attempt. Never tune on a sealed split.
- To check overwrite protection, repeat the candidate command with its original output path. It must refuse. Use a new directory to repeat the experiment.

This is a development exercise. A claim about a language model would require a separate registered study, independent audit and replication.
