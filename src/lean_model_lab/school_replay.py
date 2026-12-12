"""Separate repeatability, device fit and a new-workload challenge."""
from __future__ import annotations

import time

from .contracts import digest
from .school import _router
from .school_cost import check_for_replay, study

# Transparent development examples. These are neither a hidden test set nor
# external evidence. The first request asks about applying for lunch aid.
CHALLENGE = (
    ('es-21', 'comedor escolar beca solicitud', 'aid'),
    ('es-22', 'devolver libro a la biblioteca', 'library'),
    ('pt-21', 'perdi o cartão da biblioteca', 'library'),
    ('pt-22', 'almoço com cartão', 'meals'),
)


def challenge(method):
    baseline, candidate = _router('full'), _router(method)
    rows = []
    for uid, prompt, expected in CHALLENGE:
        left, _ = baseline(uid[:2], prompt)
        right, _ = candidate(uid[:2], prompt)
        rows.append({'id': uid, 'expected': expected, 'baseline': left, 'candidate': right})
    lost = [r['id'] for r in rows if r['candidate'] != r['expected'] == r['baseline']]
    return {'digest': digest(CHALLENGE), 'method': method, 'examples': rows,
            'lost': lost, 'development_informed': method == 'postings',
            'status': ('COUNTEREXAMPLE' if lost else
                       'NOT_FRESH' if method == 'postings' else 'NO_COUNTEREXAMPLE')}


def assess_portability(before, after):
    if 'FAILED' in (before, after):
        return 'COULD_NOT_RUN'
    if 'UNVERIFIED' in (before, after):
        return 'UNVERIFIED'
    if before != 'ELIGIBLE':
        return 'NO_ORIGINAL_FIT'
    return 'AGREES' if after == 'ELIGIBLE' else 'DISAGREES'


def replay(source):
    """Retain every fresh attempt and avoid treating local replay as independent."""
    start = time.perf_counter_ns()
    _, differences = check_for_replay(source)
    mismatched = {(d['seed'], d['method']) for d in differences}
    plan = source['plan']
    correction = plan['methods'][-1]
    current = study(plan['profile'], plan['seeds'], correction)
    checks = []
    for old, new in zip(source['trials'], current['trials'], strict=True):
        disagreement = (old['seed'], old['candidate']['method']) in mismatched
        blocked = False
        for name in ('baseline', 'candidate'):
            if 'error' in old[name] or 'error' in new[name]:
                blocked = True
            elif old[name]['predictions'] != new[name]['predictions']:
                disagreement = True
        status = 'DISAGREES' if disagreement else 'COULD_NOT_RUN' if blocked else 'AGREES'
        checks.append({'seed': old['seed'], 'method': old['candidate']['method'],
                       'predictions': status, 'original': old['status'], 'current': new['status'],
                       'fit': assess_portability(old['status'], new['status'])})
    predictions = {c['predictions'] for c in checks}
    overall = next(s for s in ('DISAGREES', 'COULD_NOT_RUN', 'AGREES') if s in predictions)
    return {'format': 'school-replay-v1', 'original': source['digest'],
            'reconstruction_mismatches': differences,
            'original_machine': source['machine'], 'rerun': current, 'checks': checks,
            'predictions': overall, 'new_workload': challenge(correction),
            'independence_verified': False, 'total_ns': time.perf_counter_ns() - start,
            'limits': 'Device descriptors cannot establish independence. The development '
                      'challenge checks behavior only. It does not measure resource fit or speed.'}


def cli_result(report):
    correction = report['rerun']['plan']['methods'][-1]
    return {'predictions': report['predictions'],
            'correction_fit': [r['fit'] for r in report['checks'] if r['method'] == correction],
            'new_workload': report['new_workload']['status'],
            'independence_verified': False}
