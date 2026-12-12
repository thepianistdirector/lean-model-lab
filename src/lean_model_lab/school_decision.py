"""Check a local review against original evidence and a transparent challenge."""
from __future__ import annotations

import statistics

from .contracts import ContractError, digest, integer
from .school_cost import crossover, interval, verify
from .school_exchange import _validate, proposal
from .school_replay import challenge


def project(charge_ns, savings_ns, batches):
    """Illustrative warmed-use projection, only for a positive paired interval."""
    estimate = interval(savings_ns)
    if 'interval' not in estimate or estimate['interval'][0] <= 0:
        return None
    median = statistics.median(savings_ns)
    if median <= 0:
        return None
    return {'break_even_batches': crossover(charge_ns, median),
            'net_saving_ns': batches * median - charge_ns,
            'median_saved_ns': median, 'mean_saving_interval_ns': estimate['interval']}


def _reference(record):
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


def decide(record, state, batches):
    """Use the reviewed choice without mutating, retrying or dropping a trial."""
    integer(batches, 1, 10**9, 'batches')
    _validate(state)
    summary = verify(record)
    if state['study_digest'] != record['digest']:
        raise ContractError('review belongs to another study')
    method = state['candidate']
    reference = _reference(record)
    rows = [r for r in record['trials'] if r['candidate']['method'] == method]
    challenge_result = challenge(method)
    lost = sorted({e['id'] for r in rows for e in r['regressions']})
    projection = None
    if method == 'full':
        decision = {'FITS': 'KEEP_REFERENCE', 'UNKNOWN': 'UNRESOLVED',
                    'OUTSIDE_LIMITS': 'STOP'}[reference]
    elif not rows:
        decision = 'UNTESTED'
    elif lost or challenge_result['lost'] or any(r['status'] == 'REJECTED' for r in rows):
        decision = 'REJECT'
    elif challenge_result['status'] == 'NOT_FRESH':
        decision = 'UNRESOLVED'
    elif summary['failed_trials'] or reference != 'FITS' or not summary['arms'][method]['eligible']:
        decision = 'UNRESOLVED'
    else:
        savings = [r['baseline']['predict_ns'] - r['candidate']['predict_ns'] for r in rows]
        projection = project(record['total_ns'], savings, batches)
        decision = ('REPLAY_REQUIRED' if projection and projection['net_saving_ns'] > 0
                    else 'NO_COST_CASE')
    recovery = None
    if reference == 'FITS' and method != 'full' and decision != 'REPLAY_REQUIRED':
        recovery = proposal(state, 'full')
    return {'format': 'school-decision-v1', 'decision': decision, 'candidate': method,
            'study_digest': record['digest'], 'revision': digest(state), 'reference': reference,
            'search_ns': record['total_ns'], 'lost': lost, 'challenge': challenge_result,
            'batches': batches, 'projection': projection, 'recovery': recovery,
            'failed_trials': summary['failed_trials'], 'rejected_trials': summary['rejected_trials'],
            'scope': 'Synthetic development. Warm prediction savings charge study wall time once. '
                     'Future setup, decision analysis, energy and independent replay are excluded. '
                     'A projection cannot establish savings or authorize deployment.'}
