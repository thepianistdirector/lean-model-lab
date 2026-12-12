"""All-attempt accounting for a fixed local search and one human correction."""
from __future__ import annotations

import copy
import math
import platform
import random
import statistics
import time

from . import school
from .contracts import ContractError, digest, integer, keys

DRAWS = 2000
RESAMPLE_SEED = 20261211
VERSION = 'school-study-v1'
POSTINGS_VERSION = 'school-study-v2'


def interval(values):
    """Paired deltas. Shuffling one fixture cannot estimate population uncertainty."""
    if len(values) < 5:
        return {'result': 'INSUFFICIENT', 'pairs': len(values)}
    rng = random.Random(RESAMPLE_SEED)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(DRAWS))
    low, high = means[DRAWS // 40], means[-1 - DRAWS // 40]
    return {'mean': statistics.fmean(values), 'interval': [low, high], 'pairs': len(values),
            'result': 'REGRESSION' if low > 0 else 'LOWER' if high < 0 else 'NULL'}


def crossover(investment_ns, saving_ns):
    """Projection only, assuming a fixed saving per warmed batch."""
    if saving_ns <= 0:
        return None
    return math.ceil(investment_ns / saving_ns)


def _plan(profile, seeds, correction):
    school.validate(profile)
    if not isinstance(seeds, list) or not 2 <= len(seeds) <= 20:
        raise ContractError('use 2 to 20 seeds')
    for seed in seeds:
        integer(seed, 0, 2**32 - 1, 'seed')
    if len(set(seeds)) != len(seeds):
        raise ContractError('duplicate seed')
    if correction not in ('indexed', 'full', 'postings'):
        raise ContractError('choose indexed, postings or full for the correction')
    methods = [school.suggest(profile)['candidate']]
    if correction == 'postings':
        methods.append('indexed')
    return {'profile': copy.deepcopy(profile), 'seeds': seeds[:], 'methods': methods + [correction]}


def _summary(plan, trials):
    attempt_ns = sum(t['total_ns'] for t in trials)
    failed = sum(t['status'] == 'FAILED' for t in trials)
    arms = {}
    for method in plan['methods']:
        rows = [r for r in trials if r['candidate']['method'] == method]
        complete = [r for r in rows if r['status'] != 'FAILED']
        intact = len(complete) == len(rows)
        quality = [r['baseline']['correct'] - r['candidate']['correct'] for r in complete]
        elapsed = [r['candidate']['wall_ns'] - r['baseline']['wall_ns'] for r in complete]
        saving = [r['baseline']['predict_ns'] - r['candidate']['predict_ns'] for r in complete]
        eligible = all(r['status'] == 'ELIGIBLE' for r in rows)
        # Charge both sides of the entire search, including the rejected shortcut.
        projection = None
        if method != 'full' and eligible and not failed and len(saving) >= 5:
            projection = crossover(attempt_ns, statistics.median(saving))
        arms[method] = {
            'eligible': eligible, 'failed_seeds': [r['seed'] for r in rows if r['status'] == 'FAILED'],
            'quality_delta': interval(quality if intact else []),
            'worker_wall_delta_ns': interval(elapsed if intact else []),
            'projected_break_even_batches': projection,
        }
    return {'attempt_ns': attempt_ns, 'rejected_trials': sum(t['status'] == 'REJECTED' for t in trials),
            'failed_trials': failed, 'arms': arms, 'independent_replication': False,
            'bootstrap': {'draws': DRAWS, 'seed': RESAMPLE_SEED, 'level': 0.95},
            'scope': 'Candidate minus baseline errors and worker wall ns. Paired percentile intervals '
                     'describe shuffled order on one fixture only. NULL includes zero. No quality '
                     'generalization or timing claim. Projection charges all trial costs against '
                     'median prediction savings per repeated batch, excluding future setup and drift.'}


def study(profile, seeds, correction='indexed'):
    start = time.perf_counter_ns()
    plan = _plan(profile, seeds, correction)
    plan_digest = digest(plan)
    trials = [school.compare(plan['profile'], m, s) for m in plan['methods'] for s in plan['seeds']]
    version = POSTINGS_VERSION if correction == 'postings' else VERSION
    report = {'version': version, 'plan': plan, 'plan_digest': plan_digest, 'trials': trials,
              'machine': {'os': platform.system(), 'arch': platform.machine(),
                          'python': platform.python_version()},
              'summary': _summary(plan, trials)}
    report['total_ns'] = time.perf_counter_ns() - start
    return {**report, 'digest': digest(report)}


def _require(condition, error):
    if not condition:
        raise ContractError(error)


def _check_trial(row, plan, seed, method, differences):
    arms = {}
    charged = 0
    for name, expected in (('baseline', 'full'), ('candidate', method)):
        arm = copy.deepcopy(row[name])
        _require(arm['method'] == expected, 'unexpected method')
        integer(arm['wall_ns'], 1, 2**63 - 1, 'worker wall time')
        charged += arm['wall_ns']
        if 'error' in arm:
            keys(arm, {'method', 'wall_ns', 'error'}, 'failed worker')
            _require(isinstance(arm['error'], str) and 0 < len(arm['error']) <= 128, 'invalid failure')
        else:
            keys(arm, {'method', 'wall_ns', 'predictions', 'work_digest', 'setup_ns',
                       'predict_ns', 'evaluate_ns', 'peak_bytes', 'correct', 'comparisons',
                       'slices'}, 'measured worker')
            for field in ('setup_ns', 'predict_ns', 'evaluate_ns'):
                integer(arm[field], 0, 2**63 - 1, field)
            _require(arm['setup_ns'] + arm['predict_ns'] <= arm['wall_ns'], 'truncated worker time')
            charged += arm['evaluate_ns']
            if arm['peak_bytes'] is not None:
                integer(arm['peak_bytes'], 1, 2**63 - 1, 'worker peak')
            original = arm['predictions']
            work = school._work(seed)
            _require(arm['work_digest'] == digest(work), 'work mismatch')
            _require(isinstance(original, list) and len(original) == len(work), 'missing predictions')
            for pred, (uid, _, _) in zip(original, work, strict=True):
                _require(isinstance(pred, dict) and set(pred) == {'id', 'label', 'comparisons'}
                         and pred['id'] == uid, 'invalid prediction row')
                labels = [label for lang, _, label in school.REFERENCES if lang == uid[:2]]
                _require(pred['label'] in labels, 'invalid prediction label')
                integer(pred['comparisons'], 1, len(labels), 'comparisons')
            local = school._run(expected, seed)
            _require(local['work_digest'] == arm['work_digest'], 'local work mismatch')
            if digest(original) != digest(local['predictions']):
                differences.append({'method': method, 'seed': seed, 'arm': name,
                                    'saved': digest(original), 'local': digest(local['predictions'])})
        arms[name] = arm
    integer(row['total_ns'], charged, 2**63 - 1, 'trial wall time')
    rebuilt = school._assess(plan['profile'], method, seed, arms, time.perf_counter_ns())
    rebuilt['total_ns'] = row['total_ns']
    for name, arm in arms.items():
        if 'error' not in arm:
            arm['evaluate_ns'] = row[name]['evaluate_ns']
    if row['reasons'] != rebuilt['reasons']:
        # Read historical v1/v2 floor labels only when every other field agrees.
        rebuilt['reasons'] = [s.split(' ', 1)[1] if s.endswith(': below floor') else s
                              for s in rebuilt['reasons']]
    _require(digest(row) == digest(rebuilt), 'trial verdict or work mismatch')


def verify(record):
    """Verify every planned row and reproduce predictions without trusting summaries."""
    summary, differences = check_for_replay(record)
    _require(not differences, 'prediction or work mismatch')
    return summary


def check_for_replay(record):
    """Verify the original ledger fully and separate local prediction differences."""
    differences = []
    try:
        keys(record, {'version', 'plan', 'plan_digest', 'machine', 'trials', 'summary',
                      'total_ns', 'digest'}, 'study')
        keys(record['machine'], {'os', 'arch', 'python'}, 'machine')
        _require(all(isinstance(v, str) and len(v) <= 128 for v in record['machine'].values()),
                 'invalid machine descriptor')
        _require(digest({k: v for k, v in record.items() if k != 'digest'}) == record['digest'],
                 'study digest mismatch')
        p = record['plan']
        correction = p['methods'][-1]
        expected_version = POSTINGS_VERSION if correction == 'postings' else VERSION
        _require(record['version'] == expected_version, 'incorrect study version')
        plan = _plan(p['profile'], p['seeds'], correction)
        _require(digest(plan) == digest(p) == record['plan_digest'], 'plan mismatch')
        schedule = [(m, s) for m in plan['methods'] for s in plan['seeds']]
        trials = record['trials']
        _require(len(trials) == len(schedule), 'missing or extra trial')
        for row, (method, seed) in zip(trials, schedule):
            _check_trial(row, plan, seed, method, differences)
        summary = _summary(plan, trials)
        _require(digest(record['summary']) == digest(summary), 'summary mismatch')
        integer(record['total_ns'], summary['attempt_ns'], 2**63 - 1, 'total time')
        return summary, differences
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ContractError('malformed study') from exc
