"""A local, script-free decision report for the complete school exercise."""
from __future__ import annotations

from html import escape
from pathlib import Path

from .artifacts import write_json_new, write_new
from .contracts import integer
from .school import REQUESTS
from .school_cost import study, verify
from .school_decision import decide
from .school_exchange import export, review


STYLE = """
:root { color:#152f33; background:#f6f6f1; font:17px/1.55 system-ui,sans-serif }
body { margin:0 auto; max-width:70rem; padding:2rem 4vw }
h1,h2,h3 { line-height:1.15; text-wrap:balance }
h1 { font: bold clamp(2rem,5vw,3.9rem)/1.07 Georgia,serif; max-width:19ch }
h2 { margin-top:2.4rem }
p { max-width:75ch }
header { border-top:.35rem solid #00665b }
header strong { color:#00665b; letter-spacing:.08em; text-transform:uppercase }
section { padding:1rem 1.35rem; background:white; margin:1rem 0; border-left:5px solid #00665b }
.loss { border-color:#a1381c }
section h3 { margin:.3rem 0 }
.scroll { overflow:auto }
table { border-collapse:collapse; width:100%; background:white; font-variant-numeric:tabular-nums }
th,td { text-align:left; padding:.55rem; border-bottom:1px solid #c7d6d3; white-space:nowrap }
thead { color:white; background:#164a49 }
caption { text-align:left; padding:.7rem 0; font-weight:bold }
code { overflow-wrap:anywhere }
@media print { body { padding:0; font-size:10pt } section,tr { break-inside:avoid }
  .scroll { overflow:visible } th,td { padding:.25rem; white-space:normal } thead { color:black } }
"""


def _table(title, labels, rows):
    head = ''.join(f'<th scope="col">{escape(k)}</th>' for k in labels)
    body = []
    for row in rows:
        cells = ''.join(f'<td>{escape(str(v))}</td>' for v in row[1:])
        body.append(f'<tr><th scope="row">{escape(str(row[0]))}</th>{cells}</tr>')
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(title)}">'
            f'<table><caption>{escape(title)}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def _delta(estimate, scale=1):
    if 'interval' not in estimate:
        return 'INSUFFICIENT'
    low, high = estimate['interval']
    return f"{estimate['result']} [{low/scale:+.4f}, {high/scale:+.4f}]"


def _score(arm):
    if 'error' in arm:
        return ['FAILED'] + ['unavailable'] * 4
    def ratio(lang):
        group = arm['slices'][lang]
        return f"{group['correct']}/{group['count']}"
    peak = 'unavailable' if arm['peak_bytes'] is None else f"{arm['peak_bytes']/2**20:.3f}"
    return [f"{arm['correct']}/{len(REQUESTS)}", ratio('es'), ratio('pt'), arm['comparisons'], peak]


ISSUES = {
    'NOT_FRESH': 'NOT_FRESH. The repair used these examples. Test a new workload.',
    'FAILED_TRIAL': 'A trial failed. Check the worker rows below.',
    'REFERENCE_UNKNOWN': 'Reference fit is unknown. Check failed workers and missing peak readings.',
    'REFERENCE_OUTSIDE_LIMITS': 'A full scan exceeded the limits.',
    'CANDIDATE_PEAK_UNKNOWN': 'Candidate peak memory is missing.',
    'CANDIDATE_OVER_BUDGET': 'Candidate peak memory exceeded the budget.',
    'LOST_ANSWER': 'The candidate lost a correct answer on the original requests.',
    'COUNTEREXAMPLE': 'The extra development requests exposed a loss.',
}


def render(record, batches):
    summary = verify(record)
    plan = record['plan']
    profile = plan['profile']
    trials = record['trials']
    integer(batches, 1, 10**9, 'batches')
    lines = [f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>School routing | Lean Model Lab</title><style>{STYLE}</style></head><body>
<header><p><strong>Lean Model Lab &nbsp; / &nbsp; Synthetic CPU study</strong></p>
<h1>Which shortcut loses a request?</h1>
<p>Allow <b>{profile['memory_mib']} MiB</b> per worker. Require
<b>{profile['floor_percent']}%</b> correct in each language and keep every correct answer.
Plan for <b>{batches:,}</b> warm batches of {len(REQUESTS)} requests.</p></header>
<main><h2>Check quality before cost</h2>
<p>The full scan scores every reference in the request language. Check Portuguese separately.
One missed request there costs half the slice. Each method below is a hypothetical choice.
The local review stays unchanged.</p>"""]
    state = review(record)
    deltas = []
    for method, arm in summary['arms'].items():
        result = decide(record, dict(state, candidate=method), batches)
        lost = result['lost']
        additional = result['challenge']['lost']
        projection = result['projection']
        cost = ('No supported cost projection.' if projection is None else
                f"Projected net saving {projection['net_saving_ns']/1e6:+.3f} ms. "
                f"Projected break-even at {projection['break_even_batches']:,} batches.")
        outcome = result['decision']
        reason = {
            'REJECT': 'A measured constraint or a correct answer was lost.',
            'UNRESOLVED': 'The available evidence cannot support adoption.',
            'NO_COST_CASE': 'The study does not support a net saving at this use count.',
            'REPLAY_REQUIRED': 'Test this estimate independently before drawing a conclusion.',
            'KEEP_REFERENCE': 'The reference fits the recorded limits.',
            'STOP': 'The reference could not establish fit.',
        }[outcome]
        reasons = ' '.join(ISSUES[issue] for issue in result['issues'])
        style = 'loss' if outcome in ('REJECT', 'STOP') else 'other'
        lines.append(f"""<section class="{style}"><h3>{escape(method)} · {escape(outcome)}</h3>
<p>{escape(reason)} {escape(reasons)}</p>
<p>Lost on the original task &nbsp; <b>{escape(', '.join(lost) or 'none recorded')}</b><br>
Lost on four extra development cases &nbsp; <b>{escape(', '.join(additional) or 'none recorded')}</b></p>
<p>{cost} Reference fit &nbsp; {result['reference']}.</p></section>""")
        deltas.append([method, _delta(arm['quality_delta']),
                       _delta(arm['worker_wall_delta_ns'], 1e6)])
    if any(e['id'] == 'pt-02' and e['observed'] == 'library'
           for t in trials if t['status'] != 'FAILED' for e in t['regressions']):
        lines.append('<p>The shortcut sent the pt-02 lunch request to the library.</p>')
    lines.append("""<p>Additional cases test routing only. They carry no resource measurements.</p>
<h2>How uncertain is the difference?</h2>""")
    lines.append(_table('Candidate minus matched full scan · paired 95% intervals',
                        ['Method', 'Extra errors per batch', 'Worker wall difference (ms)'], deltas))
    lines.append(f"""<p>Positive differences favor the full scan. NULL includes zero.
INSUFFICIENT means fewer than five pairs or a failed worker. The bootstrap resamples
orders of the same requests. A tie cannot establish equivalence or generalization.</p>
<h2>What did the search cost?</h2>
<p><b>{len(trials)} pairs</b> · {summary['rejected_trials']} rejected · {summary['failed_trials']} failed.
Study wall time <b>{record['total_ns']/1e6:.3f} ms</b> includes
{summary['attempt_ns']/1e6:.3f} ms for all trials, including setup and scoring.
Energy unavailable. Report creation, file writing and future startup are excluded.</p>
<p>Read each row pair together. Worker wall time includes process launch and is already
inside the pair total. Peak memory includes the worker interpreter. Fewer scored
references may still take longer. Projections charge study time once against a repeated
median prediction saving and require an interval above zero for the saving.</p>""")
    rows = []
    for trial in trials:
        for side in ('baseline', 'candidate'):
            worker = trial[side]
            rows.append([f"{trial['seed']} · {worker['method']}", *_score(worker),
                         f"{worker['wall_ns']/1e6:.3f}",
                         f"{trial['total_ns']/1e6:.3f}" if side == 'candidate' else '—',
                         trial['status'] if side == 'candidate' else 'reference'])
    lines.append(_table('All attempts in paired groups',
                        ['Seed · method', 'Total', 'ES', 'PT', 'Scored', 'MiB', 'Worker ms',
                         'Pair ms', 'Pair result'], rows))
    lines.append(f"""<h2>Try to refute this result</h2>
<p>Independent reproduction remains open. On a second CPU, use the same source and the
complete study. A selective review ZIP cannot reproduce the measurements.</p>
<p>On the receiving machine, save the original study as <code>school-run/study.json</code>
inside the checkout. Run this from the checkout root with a fresh output path.
Exit 3 retains a disagreement or unresolved evidence for inspection.</p>
<p><code>PYTHONPATH=src python3 -m lean_model_lab school replay --input school-run/study.json --output school-run/replay.json</code></p>
<p>Study SHA-256 &nbsp; <code>{record['digest']}</code></p>
</main></body></html>""")
    return '\n'.join(lines)


def lab(directory: Path, profile, batches):
    """Retain the evidence first so a report failure never requires a rerun."""
    integer(batches, 1, 10**9, 'batches')
    directory.mkdir(parents=True, exist_ok=False)
    record = study(profile, [1, 2, 3, 4, 5], 'postings')
    write_json_new(directory / 'study.json', record)
    state = review(record)
    write_json_new(directory / 'review.json', state)
    write_new(directory / 'review.zip', export(record, state, []))
    write_new(directory / 'report.html', render(record, batches).encode())
    return {'report': str(directory / 'report.html'), 'study_digest': record['digest'],
            'decision': decide(record, dict(state, candidate='postings'), batches)['decision'],
            'independent_reproduction': False}
