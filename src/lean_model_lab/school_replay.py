"""Separate repeatability, device fit and a new-workload challenge."""
from __future__ import annotations

import time

from .contracts import digest
from .school import _router, _work
from .school_cost import check_comparisons, check_for_replay, study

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


def reference_fit(record):
    """Include full scans paired with rejected alternatives on this machine."""
    plan = record['plan']['profile']
    unknown = False
    for row in record['trials']:
        for arm in (row['baseline'], row['candidate']):
            if arm['method'] != 'full':
                continue
            if 'error' in arm:
                unknown = True
                continue
            if any(100 * s['correct'] < plan['floor_percent'] * s['count'] for s in arm['slices'].values()):
                return 'OUTSIDE_LIMITS'
            if arm['peak_bytes'] is None:
                unknown = True
            elif arm['peak_bytes'] > plan['memory_mib'] * 1024**2:
                return 'OUTSIDE_LIMITS'
    return 'UNKNOWN' if unknown else 'FITS'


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
        work = _work(old['seed'])
        for name in ('baseline', 'candidate'):
            if 'error' not in new[name]:
                check_comparisons(new[name], work)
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
            'reference_fit': {'original': reference_fit(source), 'rerun': reference_fit(current)},
            'original_machine': source['machine'], 'rerun': current, 'checks': checks,
            'predictions': overall, 'new_workload': challenge(correction),
            'independence_verified': False, 'total_ns': time.perf_counter_ns() - start,
            'limits': 'Device descriptors cannot establish independence. The development '
                      'challenge checks behavior only. It does not measure resource fit or speed.'}


def cli_result(report):
    correction = report['rerun']['plan']['methods'][-1]
    return {'predictions': report['predictions'],
            'reference_fit': report['reference_fit'],
            'correction_fit': [r['fit'] for r in report['checks'] if r['method'] == correction],
            'new_workload': report['new_workload']['status'],
            'independence_verified': False}
