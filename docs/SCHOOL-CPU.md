# Can a local shortcut fit the school budget?

Use Python 3.12+ from the repository root. Linux provides the worker memory measurement. These commands run a tiny nearest-neighbor classifier on twelve synthetic Spanish and Portuguese school requests. There is no external model, network, training or protected data.

## Start with the complete experiment

Give each worker 32 MiB, require 90% correct in **each** language and plan for 1,000 batches over the device's life. Run one local experiment in a fresh directory.

```sh
PYTHONPATH=src python3 -m lean_model_lab school lab --memory-mib 32 --floor 90 --batches 1000 --output school-run
```

Open `school-run/report.html` locally. Check Portuguese first. Read the extra Spanish challenge before you trust a correction. The table retains all 15 pairs, even when measurements fail. The report makes no assumption about how much time a smaller index saves.

| File | What to do with it |
| --- | --- |
| study.json | Keep the full evidence for verification and independent replay |
| report.html | Inspect the decisions and all attempts without scripts or a server |
| review.json | Keep this editable local selection and any notes private |
| review.zip | Inspect the minimal selection before sharing it with a reviewer |

Expect **exit 3** and keep the files. The all-word repair used the extra examples during development. Its regression check can reveal a loss, but passing it leaves the decision `UNRESOLVED` until someone supplies a new challenge. A resource violation also returns 3. Exit 2 means invalid input or an output problem. The saved selection starts at the original shortcut until a person changes it.

Rebuild a report from the same ledger to ask whether **ten** batches would change the cost case. This does not repeat the measurements or change the original report.

```sh
PYTHONPATH=src python3 -m lean_model_lab school report --input school-run/study.json --batches 10 --output school-run/ten.html
```

For a useful first test, try an unknown word or a tie in [the index tests](../tests/test_school_postings.py). Can you make the two methods disagree without changing the scoring rule?

Compare the two reports. With a fixed search cost, more batches could make a small saving per batch matter. This schedule supports **no adoption projection** at either ten or 1,000 batches. The shortcut loses a Portuguese answer, the prefix correction loses a Spanish answer on the extra examples and the all-word repair used those examples during development. Changing the usage estimate cannot restore a correct answer, establish missing memory readings or make a challenge independent. Keep every reason listed under the decision.

## Inspect the suggestion one step at a time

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

See [Study costs and uncertainty](#study-costs-and-uncertainty) for the accounting boundaries, legacy records and the limits of the exploratory projection.

## A second reviewer without an agent connection

### Try to refute the result on a second CPU

Use the same source revision or zipapp and a reviewed copy of the **complete synthetic study**, separate from the selective review ZIP. Run the following in the receiving checkout. Keep its output even on exit 3.

```sh
PYTHONPATH=src python3 -m lean_model_lab school replay --input "$out/study.json" --output "$out/replay.json"
```

1. Check the old plan, every cost and the input hashes before launching any worker. Rerun all arms with the same seeds. A prediction mismatch challenges repeatability. A local reconstruction difference is retained in `reconstruction_mismatches` even if another worker fails. Invalid inputs or accounting still stop replay.
2. Read `reference_fit` for both the original and the rerun. Every full scan must fit, including scans paired with rejected shortcuts. A missing reading or an over-budget scan prevents exit 0. Compare the corrected method’s fit too. A valid second run outside the original memory or quality gate refutes fit across both devices. Missing telemetry or a blocked worker leaves the question open. The small study makes no speed claim.
3. Challenge the correction on four different synthetic examples. A request about applying for lunch aid starts with a meal word. The index can exclude the aid office before scoring. A counterexample here challenges generalization even when the original predictions agree.

Review `checks`, `new_workload.lost` and all fresh ledgers under `rerun`. An adverse or unresolved result returns 3. This tool never attests to the reviewer's identity, and a rerun on the same host cannot count toward independent reproductions.

### Create a selective export

Keep the study and local notes private. Build a versioned review copy from the previous example.

```sh
python3 -m lean_model_lab school review --input "$out/study.json" --output "$out/local.json"
python3 -m lean_model_lab school export --input "$out/study.json" --review "$out/local.json" --output "$out/review.zip"
```

Inspect the archive before sharing it. It contains a short Markdown brief, a profile, an aggregate quality summary, a manifest and an editable method proposal. The default excludes timings, individual regression examples, notes and machine details. Add `--include costs` or `--include regressions` only when appropriate. Manifest hashes identify the original contents. They do not identify the sender.

## Use the same operations from an assistant

The built-in assistant is a deterministic prefix heuristic. Its suggestion is deliberately falsifiable. No generative model or paid provider runs here. A caller can also drive the same classifier and challenge from local Python or a single JSON request on stdin.

```sh
export PYTHONPATH=src
python3 -c 'from lean_model_lab.school_operations import call; print(call("method.compose", {}))'
echo '{"name":"quality.compare","arguments":{"candidate":"first","seed":1}}' | python3 -m lean_model_lab school call
echo '{"name":"quality.challenge","arguments":{"candidate":"indexed"}}' | python3 -m lean_model_lab school call
```

For the JSON API, inspect the returned status. A successful request can return a rejected hypothesis. The ordinary `school compare` command also reflects rejection in its exit status.

For a compatible local MCP client, build a fresh zipapp with `python3 tools/build_archive.py --output "$out/school.pyz"`. Configure a stdio process with executable `python3` and arguments `-I`, the absolute path to that archive, `school`, `mcp`. No URL, account or token is needed. The adapter accepts one JSON-RPC message per line up to 16 KiB. After initialize and notifications/initialized, call tools/list to see the input schemas.

The stdio adapter uses underscores for client portability. Python and JSON retain the dotted names shown above.

| MCP operation | What an assistant can do |
| --- | --- |
| `workload_profile` | Check a proposed memory ceiling and language floor |
| `method_compose` | Inspect a hypothesis based on reference phrases |
| `quality_compare` | Run two local workers and read their measurements |
| `quality_challenge` | Look for lost answers in four development examples |
| `review_propose` | Suggest a new method against a revision from manifest.json |

Only share a revision and the desired method with the proposal operation. It cannot read files, apply an edit or approve its own suggestion. Use the local preview and apply steps above. Stdio support is tested at the protocol boundary. Compatibility with any specific third-party client remains unverified.

## Preview a returned change

Have the reviewer change only `candidate` in a copy of proposal.json from `first` to `indexed`. For an entirely local walkthrough, produce the returned file yourself.

```sh
python3 - "$out" <<'PY'
from pathlib import Path
import json, sys, zipfile
root = Path(sys.argv[1])
with zipfile.ZipFile(root / 'review.zip') as archive:
    change = json.loads(archive.read('proposal.json'))
change['candidate'] = 'indexed'
with (root / 'returned.json').open('x') as stream:
    json.dump(change, stream)
PY
python3 -m lean_model_lab school preview --input "$out/local.json" --proposal "$out/returned.json"
```

Inspect both methods, then set the shell variable `approval` to the displayed `approval_digest` if you agree. Keep the original file. The digest binds the diff to this revision and provides no authentication. Only the local operator decides whether to write a new review.

```sh
python3 -m lean_model_lab school apply --input "$out/local.json" --proposal "$out/returned.json" --approve "$approval" --output "$out/new.json"
```

## Should the school keep the change?

Check the reviewed choice against the original study, four additional development examples and an expected lifetime of 1,000 twelve-request batches. Try this on the edited review from the exchange example.

```sh
python3 -m lean_model_lab school decide --input "$out/study.json" --review "$out/new.json" --batches 1000 --output "$out/decision.json"
```

Inspect the saved result even on exit 3. An indexed correction can pass the original fixture and still lose `es-21`. A cheaper estimate cannot override that rejection. A choice absent from the study stays untested. Missing reference telemetry blocks automatic fallback advice. When the reference fits, the optional `recovery` object offers a return to the full scan. Save just that object as a proposal and run preview before approving. The decision never edits a review.

## Try a different index after the counterexample

A first word can hide the best match. Try an inverted index over every reference word. For each query, score the union of all hits in source order. If there are no hits, scan all references for that language. Under the current overlap rule a reference outside a nonempty union can only score zero. This argument breaks if the scoring rule changes.

```sh
export PYTHONPATH=src
postings_dir=$(mktemp -d)
python3 -m lean_model_lab school study --candidate postings --seeds 1,2,3,4,5 --output "$postings_dir/all.json"
python3 -m lean_model_lab school verify --input "$postings_dir/all.json"
python3 -m lean_model_lab school replay --input "$postings_dir/all.json" --output "$postings_dir/replay.json"
```

The postings schedule runs three candidates in order. It retains the original shortcut, the prefix correction and the all-word index, each against a new matched reference at every seed. The reader also accepts v1 two-candidate and v2 three-candidate ledgers with their exact schedules. Compare the count of scored references with setup and measured elapsed time. Index lookups, merging hits and sorting cost time even if the comparison count goes down.

Create a **new review** for `all.json`. The previous review and its proposal belong to the two-method study. A proposal from that study will fail the revision check here. Keep the original files for recovery.

```sh
python3 -m lean_model_lab school review --input "$postings_dir/all.json" --output "$postings_dir/fresh.json"
python3 -m lean_model_lab school export --input "$postings_dir/all.json" --review "$postings_dir/fresh.json" --output "$postings_dir/postings.zip"
python3 - "$postings_dir" <<'PY'
import json, pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(root / "postings.zip") as archive:
    edit = json.loads(archive.read("proposal.json"))
edit["candidate"] = "postings"
with (root / "postings.json").open("x") as target:
    json.dump(edit, target)
PY
python3 -m lean_model_lab school preview --input "$postings_dir/fresh.json" --proposal "$postings_dir/postings.json"
```

Check that the preview changes `first` to `postings`. To accept it, set `postings_approval` in the same shell to the new `approval_digest` shown above. To decline, keep `fresh.json` and stop here.

```sh
python3 -m lean_model_lab school apply --input "$postings_dir/fresh.json" --proposal "$postings_dir/postings.json" --approve "$postings_approval" --output "$postings_dir/chosen.json"
python3 -m lean_model_lab school decide --input "$postings_dir/all.json" --review "$postings_dir/chosen.json" --batches 1000 --output "$postings_dir/postings-decision.json"
```

Expect exit 3 from the decision. Read `postings-decision.json` for every blocker. The review changes your selection only. The original evidence stays intact.

The additional development cases informed this design. Passing them again checks a repair. Replay reports `NOT_FRESH` and exits 3 when this regression check finds no new loss for postings. Its adoption decision stays `UNRESOLVED` without an independent challenge. Keep the verified original measurements.

## Reading the adoption estimate

The decision charges the entire recorded study time once, including analysis and failed attempts. It applies a stricter check than the exploratory per-arm estimate. Only a method with no observed loss, eligible complete pairs and a positive 95% interval for mean prediction savings can show projected net savings. Multiply the median paired saving by the requested batch count and subtract the charge. This assumes repeated warm use. New setup, independent replay and decision time are outside the model. Energy remains unknown. A favorable estimate still requires replay.

## Restore the earlier choice

```sh
python3 -m lean_model_lab school restore --input "$out/new.json" --review "$out/local.json" --output "$out/recovered.json"
```

A change to local notes after export makes the proposal stale. Export again from the edited revision. Applying a proposal changes the method selection for review only. It never modifies measured evidence. To evaluate a new choice, run a fresh comparison.

## Study costs and uncertainty

Read every trial, including failed workers. Each records the order, predictions, comparison counts, setup, elapsed wall time, evaluation, peak memory and any rejection. The CLI returns 3 if the correction is ineligible or a worker fails. Verification checks the schedule, reproduces predictions and recomputes verdicts and summaries. It cannot authenticate the producer or independently measure a previous clock reading.

New studies use `school-study-v3`. Verification checks older summaries under their original rules and reports the completed count from the trials. It never projects a payoff for comparing the full scan with itself. Preserve the original ledger and digest.

- `total_ns` covers study entry through analysis, excluding final hashing, serialization and file writing. `attempt_ns` sums all trial durations including baseline, failed suggestions and evaluation. Worker times are nested within each trial. Do not add them again.
- Positive candidate-minus-baseline errors or elapsed deltas favor the reference. The 95% paired bootstrap resamples seed pairs. Fewer than five complete pairs or any missing worker yields `INSUFFICIENT`. The pair count still reports every completed pair. A zero-spanning interval gives `NULL`. Shuffled orders share examples. Their agreement gives no independent replication or population uncertainty.
- The exploratory break-even count charges `attempt_ns` against median prediction time saved per batch. It excludes study-level analysis. For example, 100 ms of trials and a 1 ms saving per batch give 100 batches, even if `total_ns` is 120 ms. This illustrative warm-use model excludes future startup, hardware drift and new data. A null field means no positive saving or insufficient eligible evidence. Never infer measured savings from that projection.
