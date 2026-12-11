"""Read-only checks of v1 tiny training evidence, independent of the training loop.

These checks detect inconsistent records. A locally consistent ledger is not
proof of origin, wall-clock accuracy or the absence of unrecorded attempts.
"""
from __future__ import annotations

import math
import re

from .contracts import ContractError, digest
from .training import RUN_KIND, validate_training_recipe

MIN_STEPS = 1
MIN_EVALUATIONS = 1
MIN_DURATION_NS = 1


def _require(ok, reason):
    if not ok:
        raise ContractError(reason)


def _count(row, key, expected):
    value = row.get(key)
    _require(type(value) is int and value == expected, f'{key} differs from expected work')


def _duration(row, field):
    duration = row.get(field)
    _require(type(duration) is int and duration >= MIN_DURATION_NS, f'missing or invalid {field}')
    return duration


def _loss(row, key):
    value = row.get(key)
    _require(row.get('finite') is True and type(value) is float and math.isfinite(value)
             and value >= 0, f'non-finite or invalid {key}')
    return value


def _sha(value, label):
    _require(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value), f'invalid {label}')


def audit_run(run: dict) -> dict:
    """Accept only complete, internally consistent runs eligible for comparison."""
    _require(isinstance(run, dict) and run.get('kind') == RUN_KIND, 'invalid run kind')
    _count(run, 'schema_version', 1)
    _require(run.get('status') == 'COMPLETED', 'ineligible training status')
    recipe = validate_training_recipe(run.get('recipe'))
    _require(run.get('recipe_digest') == digest(recipe), 'recipe_digest mismatch')
    _sha(run.get('weights_digest'), 'weights_digest')
    steps, evaluations = run.get('steps'), run.get('evaluations')
    _require(isinstance(steps, list) and len(steps) >= MIN_STEPS, 'zero optimizer steps')
    _require(isinstance(evaluations, list) and len(evaluations) >= MIN_EVALUATIONS,
             'zero held-out evaluations')
    budget, data = recipe['budget'], recipe['data']
    n, batch = budget['max_steps'], budget['batch_size']
    context = recipe['model']['context']
    costs = run.get('accounting')
    _require(isinstance(costs, dict), 'missing accounting')
    _require(len(steps) == n, 'step sequence length mismatch')
    _count(costs, 'steps_completed', n)
    _count(costs, 'steps_attempted', n)
    _count(costs, 'tokens_trained', n * batch)
    for name in ('train', 'validation'):
        split = data[name]
        _count(costs, name + '_examples', split['end'] - split['start'] - context)

    train_ns = eval_ns = 0
    curve = {'steps': [], 'evaluations': []}
    for index, step in enumerate(steps, 1):
        _require(isinstance(step, dict) and type(step.get('step')) is int
                 and step['step'] == index, 'invalid step sequence')
        _count(step, 'tokens', batch)
        train_ns += _duration(step, 'train_ns')
        curve['steps'].append([index, _loss(step, 'train_loss')])

    schedule = [*range(0, n, budget['eval_interval']), n]
    _require(len(evaluations) == len(schedule), 'incomplete evaluation schedule')
    elapsed = 0
    paired = 'sampler' in run or 'batch_digest' in run
    if paired:
        _require(run.get('sampler') == 'paired-v1', 'unknown sampler')
        _sha(run.get('batch_digest'), 'batch_digest')
    total_ns = _duration(costs, 'total_ns')
    for expected, event in zip(schedule, evaluations):
        _require(isinstance(event, dict), 'invalid evaluation schedule')
        _count(event, 'step', expected)
        _count(event, 'examples', costs['validation_examples'])
        eval_ns += _duration(event, 'eval_ns')
        if paired or 'elapsed_ns' in event:
            stamp = _duration(event, 'elapsed_ns')
            _require(elapsed < stamp <= total_ns, 'invalid evaluation time')
            elapsed = stamp
        curve['evaluations'].append([expected, _loss(event, 'validation_loss')])

    for name, event in [('initial_validation_loss', evaluations[0]),
                        ('final_validation_loss', evaluations[-1])]:
        _require(type(run.get(name)) is float and run[name] == event['validation_loss'],
                 f'{name} differs from ledger')
    _require(run['final_validation_loss'] < run['initial_validation_loss'],
             'status inconsistent with nonconvergence')
    _require(run.get('curve_digest') == digest(curve), 'curve_digest mismatch')
    _count(costs, 'train_ns', train_ns)
    _count(costs, 'eval_ns', eval_ns)
    _require(total_ns >= _duration(costs, 'setup_ns') + train_ns + eval_ns,
             'total_ns omits setup, training or evaluation')
    _require(total_ns <= budget['max_wall_seconds'] * 1e9, 'wall budget exceeded')
    return {'status': 'VERIFIED', 'ledger_digest': digest(run), 'tokens': n * batch,
            'scope': 'Internal consistency of recorded development work only'}


def audit_pair(baseline: dict, candidate: dict) -> dict:
    """Check each arm before comparing work. Never construct a replacement ledger."""
    left, right = audit_run(baseline), audit_run(candidate)
    a, b = baseline['recipe'], candidate['recipe']
    for field in ('seed', 'data', 'budget'):
        _require(a[field] == b[field], f'unmatched {field}')
    _require(a['model']['context'] == b['model']['context'], 'unmatched input contexts')
    _require(baseline.get('sampler') == candidate.get('sampler'), 'unmatched sampler')
    if 'sampler' in baseline:
        _require(baseline['batch_digest'] == candidate['batch_digest'], 'unmatched batches')
    else:
        # The original trainer uses one RNG for both initialization and sampling.
        _require(a['model'] == b['model'], 'legacy model change cannot establish batch parity')
    return {'status': 'VERIFIED', 'baseline': left, 'candidate': right}
