# Words in the lab

## Before a run

- **catalog** lists techniques, sources and support limits.
- **technique family** groups ideas that change the same part of training or inference.
- **proposal** describes a change and how to challenge it.
- **pre-registration** records what counts as success before seeing outcomes.
- **falsifier** is a check that can disprove the proposed explanation.
- **workload** specifies the requests or examples a system must handle.
- **recipe** fixes inputs, settings and limits for a run.
- **freeze** means saving an exact version so later edits can be detected.
- **admission** checks whether the environment and budget allow execution.
- **BackendAdapter** is the planned interface between the lab and a model engine.
- **NOT_IMPLEMENTED** means a feature has no runnable implementation here.

## During a run

- **baseline** is the reference method.
- **candidate** is the method being tested against it.
- **paired arms** are the two methods run under matched conditions.
- **seed** selects a repeatable sequence of random choices.
- **held-out split** contains examples kept out of training. A validation split used for tuning cannot double as a final test.
- **loss** measures prediction error. Lower is better when the measure and examples match.
- **ledger** records what happened during an attempt, including failures.
- **full-cost accounting** counts preparation, execution, evaluation, retries and failures within stated boundaries.
- **UNAVAILABLE** means a measurement is missing. Its value is unknown.

## After a run

- **quality gate** sets the minimum acceptable result before a cost comparison matters.
- **study** collects related runs and their evaluation under a shared question.
- **workbench** is an offline page for inspecting study evidence.
- **evidence bundle** packages the inputs, outputs and checks needed to review a result.
- **reproduction** repeats a specified check. Rebuilding a table and rerunning a model test different things.
- **negative result** records a prediction that failed under the stated conditions.
