# A school with one CPU

## The decision

A school routes questions to the right office. Start with a synthetic development set of ten Spanish and two Portuguese queries. Require at least 90% accuracy **per language**, no lost requests and a peak process footprint at or below 32 MiB. Fix the limits before inspecting suggestions. The ceiling tests admission of the result. It does not limit operating system allocation.

Consider a shortcut that makes fewer comparisons but sends one of the two Portuguese requests to the wrong office. Its pooled 91.7% hides a 50% slice. Keep the error, reject the shortcut and try a corrected method on the same inputs. Treat a tie as a null outcome. Twelve synthetic cases cannot establish language coverage or school readiness.

## Try the pilot under review

Use the [versioned guide](https://github.com/thepianistdirector/lean-model-lab/blob/5ecd0587494fcd2cf204c8b7aabe2b34d790ca31/docs/SCHOOL-CPU.md) in a separate checkout at `5ecd0587494fcd2cf204c8b7aabe2b34d790ca31`. The local assistant is a deterministic heuristic. It can propose a shortcut, compare it against the full scan and expose a failing example. You can challenge the correction, preview an edit or recover a previous review without an account. The lab writes a private report and a separate selective ZIP. The all-word candidate was informed by the extra examples, so its next challenge must be different.

For the main branch, start with [the small training comparison](CPU-EXAMPLE.md). The pilot measures CPU routing on synthetic examples. It provides no evidence about LLM quality or real school use.

## The proposed workflow

1. A person specifies a device, task, quality floors and anticipated usage. A local assistant proposes candidates and explains its assumptions. A missing resource measurement leaves fit unresolved.
2. A second person checks the worst example and changes the proposed method. Preview the change against the exact revision. Reject stale suggestions, preserve manual edits and keep the original run for recovery.
3. Count every search, failed trial, setup, training, conversion, evaluation and serving cost within the declared boundary. Record unavailable energy as unknown. Report the first use count at which cumulative costs cross. Show when there is no crossover.
4. Ask an independent lab to repeat the registered test and then challenge it on a new workload. A failure on matching inputs can refute reproducibility. A language failure on a new workload challenges generalization. Keep both outcomes beside the method and credit the person who found the limit.

## One product, several ways in

Target one set of local operations for the callable library, CLI, API and MCP. An embedded assistant and compatible clients such as Codex, Claude Code, Antigravity and T3 Code should share these operations. Verify each combination before listing support. Reading a profile never authorizes writing an edit.

A disconnected reviewer should receive selected Markdown, versioned JSON and an editable method proposal. Return the diff without account state or tokens. Compute can consume a resource envelope and Research can inspect a rejected hypothesis. Neither integration is required for local use.

Use on-device analysis by default. Any remote inference would require explicit permission, a supported provider route for that app and a disclosed budget. Client sign-in remains local. Never relay consumer credentials, assume API access or silently switch providers.

## Beyond this example

The atlas should answer a hardware question with a testable prediction, its uncertainty and the nearest known counterexample. Students contribute ideas, systems engineers contribute measurement adapters and independent labs test the boundaries. For a tenfold claim, name the task, resource, reference stack, lifetime workload and quality gates in advance. Show the other costs next to the gain. A faster prediction does not erase the cost of finding the method.

See the [roadmap](../ROADMAP.md) for proposed milestones and the [CPU example](CPU-EXAMPLE.md) for the current training workflow.
