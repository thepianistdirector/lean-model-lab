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
