# Can a local shortcut fit the school budget?

Use Python 3.12+ from the repository root. These commands run a tiny nearest-neighbor classifier on twelve synthetic Spanish and Portuguese school requests. There is no external model, network, training or protected data.

```sh
export PYTHONPATH=src
out=$(mktemp -d)
python3 -m lean_model_lab school profile --memory-mib 32 --floor 90
python3 -m lean_model_lab school suggest
python3 -m lean_model_lab school compare --output "$out/shortcut.json"
```

Expect exit 3 and a saved rejection. The local heuristic sees mostly unique first words and suggests checking one phrase per prefix. In the Portuguese requests, two different offices share a prefix. Look up `pt-02` in `regressions`. Matching only the first word sends a lunch inquiry to the library. Pooled accuracy hides the problem. The decision checks the floor separately for each language and rejects any lost correct answer.

Try a human correction without changing the ceiling, floor or examples.

```sh
python3 -m lean_model_lab school compare --candidate indexed --output "$out/reviewed.json"
```

The corrected index scores every reference sharing the first word, falling back to a full language scan for unknown prefixes. The baseline scores all references in the language. Compare `comparisons` and `correct` separately. A smaller candidate list need not reduce wall time.

- Each arm runs in a new interpreter. Linux VmHWM gives the peak in bytes through prediction, including interpreter overhead. The 32 MiB limit is a result check on each worker, not a sandbox or a limit on the parent. Missing peaks are null and cannot establish eligibility.
- Worker wall time includes process launch, transfer and shutdown. Setup and prediction are inside that time. Evaluation runs in the parent. Total time runs from compare entry through scoring, excluding CLI startup and artifact writing. Energy is unavailable.
- `ELIGIBLE` means both workers fit and the candidate met this tiny task's gates. Rejection, worker failure or unverifiable fit returns 3. Invalid input or an existing destination returns 2. Keep all artifacts.
- For a callable version, import `profile`, `suggest` and `compare` from `lean_model_lab.school`. Use `compare(profile(32, 90), "indexed", 1)`. The seed shuffles order only. This exercise cannot estimate generalization or establish production quality.

## What did it cost to find the correction?

Run the rejected shortcut and the correction against separate matched baselines. The search schedule is fixed before the first request. Use a fresh folder.

```sh
export PYTHONPATH=src
out=$(mktemp -d)
python3 -m lean_model_lab school study --seeds 1,2,3,4,5 --output "$out/study.json"
python3 -m lean_model_lab school verify --input "$out/study.json"
```

Read every trial, including failed workers. Each records the order, predictions, comparison counts, setup, elapsed wall time, evaluation, peak memory and any rejection. The CLI returns 3 if the correction is ineligible or a worker fails. Verification checks the schedule, reproduces predictions and recomputes verdicts and summaries. It cannot authenticate the producer or independently measure a previous clock reading.

New studies use `school-study-v3`. Verification checks older summaries under their original rules and reports the completed count from the trials. It never projects a payoff for comparing the full scan with itself. Preserve the original ledger and digest.

- `total_ns` covers study entry through analysis, excluding final hashing, serialization and file writing. `attempt_ns` sums all trial durations including baseline, failed suggestions and evaluation. Worker times are nested within each trial. Do not add them again.
- Positive candidate-minus-baseline errors or elapsed deltas favor the reference. The 95% paired bootstrap resamples seed pairs. Fewer than five complete pairs or any missing worker yields `INSUFFICIENT`. The pair count still reports every completed pair. A zero-spanning interval gives `NULL`. Shuffled orders share examples. Their agreement gives no independent replication or population uncertainty.
- The exploratory break-even count charges `attempt_ns` against median prediction time saved per batch. It excludes study-level analysis. For example, 100 ms of trials and a 1 ms saving per batch give 100 batches, even if `total_ns` is 120 ms. This illustrative warm-use model excludes future startup, hardware drift and new data. A null field means no positive saving or insufficient eligible evidence. Never infer measured savings from that projection.
