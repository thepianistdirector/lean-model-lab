"""Tiny paired development comparisons. No registration or confirmation claims."""
from __future__ import annotations

import json
import math
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import time

from . import __version__
from .artifacts import write_json_new
from .contracts import ContractError, canonical_bytes, digest, integer, parse_json, read_json
from .training import make_training_recipe, run_training, validate_training_recipe

BOOTSTRAP_SEED = 20261211
DRAWS = 2000
MIN_PAIRS = 5


def summarize(rows: list[dict]) -> dict:
    """Resample whole pairs, never individual observations within a run."""
    values = [row['delta_loss'] for row in rows if row['delta_loss'] is not None]
    failed = [row['seed'] for row in rows if row['delta_loss'] is None]
    interval = 'INSUFFICIENT'
    if not failed and len(values) >= MIN_PAIRS:
        rng = random.Random(BOOTSTRAP_SEED)
        means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(DRAWS))
        interval = [means[DRAWS // 40], means[-1 - DRAWS // 40]]
    return {
        'metric': 'candidate minus baseline final validation loss (lower favors candidate)',
        'matched': len(values), 'failed_seeds': failed,
        'wins': sum(x < 0 for x in values), 'ties': values.count(0),
        'losses': sum(x > 0 for x in values),
        'mean_delta': statistics.fmean(values) if values and not failed else None,
        'interval': interval, 'level': 0.95, 'method': 'paired percentile bootstrap',
        'draws': DRAWS, 'bootstrap_seed': BOOTSTRAP_SEED,
        'limits': 'Exploratory seed variation only. Small samples can understate uncertainty. '
                  'No inference about hardware, time or memory from this interval.',
    }


def _worker() -> None:
    """One interpreter per arm. Linux VmHWM covers this process since exec."""
    run = run_training(parse_json(sys.stdin.buffer.read()), paired=True)
    peak = 'UNAVAILABLE'
    if sys.platform == 'linux':
        try:
            for line in Path('/proc/self/status').read_text().splitlines():
                if line.startswith('VmHWM:') and line.endswith(' kB'):
                    peak = int(line.split()[1]) * 1024
        except (OSError, ValueError):
            pass
    sys.stdout.buffer.write(canonical_bytes({'run': run, 'peak_rss_bytes': peak}))


def _measure(recipe: dict, target: float) -> dict:
    # A file-backed import root also works inside the isolated zipapp.
    code = ('import sys; sys.path.insert(0, sys.argv[1]); '
            'from lean_model_lab.training_ablation import _worker; _worker()')
    root = str(Path(__file__).resolve().parents[1])
    limit = recipe['budget']['max_wall_seconds']
    started = time.monotonic_ns()
    result = {'status': 'FAILED', 'recipe_digest': digest(recipe),
              'peak_rss_bytes': 'UNAVAILABLE', 'time_to_target_ns': 'NOT_REACHED'}
    try:
        proc = subprocess.run([sys.executable, '-I', '-c', code, root],
                              input=canonical_bytes(recipe), capture_output=True, timeout=limit + 5)
        if proc.returncode:
            result['reason'] = f'worker exit {proc.returncode}'
        else:
            result.update(parse_json(proc.stdout))
            run = result['run']
            result['status'] = run['status']
            if run['accounting']['total_ns'] > limit * 1e9 and run['status'] != 'FAILED':
                result['status'] = 'BUDGET_EXHAUSTED'
                result['reason'] = 'trainer exceeded ceiling including final evaluation'
            for event in run['evaluations']:
                if event['finite'] and event['validation_loss'] <= target:
                    result['time_to_target_ns'] = event['elapsed_ns']
                    break
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        result['reason'] = type(exc).__name__
    result['wall_ns'] = time.monotonic_ns() - started
    return result


def _validate(a, b, seeds, target):
    if type(target) not in (int, float) or not 0 <= target < math.inf:
        raise ContractError('target loss must be finite and nonnegative')
    if not isinstance(seeds, list) or not 2 <= len(seeds) <= 64:
        raise ContractError('declare 2 to 64 seeds')
    for seed in seeds:
        integer(seed, 0, 2**32 - 1, 'paired seed')
    if len(set(seeds)) != len(seeds):
        raise ContractError('duplicate paired seed')
    for recipe in (a, b):
        validate_training_recipe(recipe)
        budget = recipe['budget']
        if (len(recipe['data']['corpus']) > 8192 or budget['max_wall_seconds'] > 60
                or budget['max_steps'] > 512 or budget['batch_size'] > 32
                or recipe['model']['hidden'] > 64 or recipe['model']['embedding'] > 16):
            raise ContractError('comparison exceeds tiny development limits')
    for field in ('budget', 'data'):
        if a[field] != b[field]:
            raise ContractError(f'unmatched {field}')
    if a['model']['context'] != b['model']['context']:
        raise ContractError('unmatched context')
    if (a['model'] == b['model']) == (a['optimizer'] == b['optimizer']):
        raise ContractError('change either model width or optimizer, one at a time')


def _matched(run: dict, expected: dict) -> bool:
    budget = expected['budget']
    steps, batch = budget['max_steps'], budget['batch_size']
    schedule = [*range(0, steps, budget['eval_interval']), steps]
    return (run['recipe_digest'] == digest(expected) == digest(run['recipe'])
            and run['weights_digest'] is not None
            and run['accounting']['tokens_trained'] == steps * batch
            and run['accounting']['steps_completed'] == steps
            and len(run['steps']) == steps
            and all(s['step'] == i and s['tokens'] == batch and s['finite']
                    for i, s in enumerate(run['steps'], 1))
            and [e['step'] for e in run['evaluations']] == schedule
            and all(e['finite'] for e in run['evaluations']))


def compare(baseline: dict, candidate: dict, seeds: list[int], target: float) -> dict:
    started = time.monotonic_ns()
    _validate(baseline, candidate, seeds, target)
    arms = {'baseline': baseline, 'candidate': candidate}
    plan = {'templates': arms, 'seeds': seeds, 'target_loss': target,
            'sampler': 'paired-v1', 'order': 'alternate, baseline first on first pair'}
    plan_digest = digest(plan)
    pairs = []
    for i, seed in enumerate(seeds):
        order = list(arms) if i % 2 == 0 else list(reversed(arms))
        row = {'seed': seed, 'order': order, 'delta_loss': None}
        for name in order:
            row[name] = _measure(dict(arms[name], seed=seed), target)
        a, b = row['baseline'], row['candidate']
        if a['status'] == b['status'] == 'COMPLETED':
            x, y = a['run'], b['run']
            if not all(_matched(row[name]['run'], dict(arms[name], seed=seed)) for name in arms):
                row['reason'] = 'incomplete work or recipe drift'
            elif x['batch_digest'] != y['batch_digest']:
                row['reason'] = 'unmatched batches'
            else:
                row['delta_loss'] = y['final_validation_loss'] - x['final_validation_loss']
        else:
            row['reason'] = 'incomplete or nonconvergent pair'
        pairs.append(row)
    summary = summarize(pairs)
    return {
        'kind': 'lean-model-lab.paired-development', 'schema_version': 1,
        'version': __version__, 'python': platform.python_version(), 'platform': sys.platform,
        'machine': platform.machine(), 'kernel': platform.release(),
        'plan': plan, 'plan_digest': plan_digest, 'pairs': pairs, 'summary': summary,
        'measurement': 'One fresh process per arm. wall_ns includes launch, training, evaluation, '
                       'transfer and shutdown. Time to target starts at trainer entry and includes '
                       'setup and evaluations through first observed crossing. Trainer ceiling excludes '
                       'process overhead. Worker timeout adds 5 s. Peak RSS is Linux VmHWM before '
                       'serialization, including interpreter. Equal sampled targets do not imply equal FLOPs.',
        'comparison_ns': time.monotonic_ns() - started,
    }


def run_comparison_cli(args) -> int:
    if args.output.exists() or args.output.is_symlink():
        raise ContractError(f'output already exists: {args.output}')
    if bool(args.baseline) != bool(args.candidate):
        raise ContractError('supply both --baseline and --candidate or neither')
    if args.baseline:
        baseline, candidate = read_json(args.baseline), read_json(args.candidate)
    else:
        baseline, candidate = make_training_recipe(), make_training_recipe()
        candidate['optimizer'] = {'name': 'sgd', 'learning_rate': 0.02}
    seeds = [int(item) for item in args.seeds.split(',')]
    result = compare(baseline, candidate, seeds, args.target_loss)
    write_json_new(args.output, result)
    rows = []
    for pair in result['pairs']:
        row = {'seed': pair['seed'], 'delta_loss': pair['delta_loss'], 'reason': pair.get('reason')}
        for name in ('baseline', 'candidate'):
            arm = pair[name]
            row[name] = {k: arm[k] for k in ('status', 'time_to_target_ns', 'wall_ns', 'peak_rss_bytes')}
            row[name]['loss'] = arm.get('run', {}).get('final_validation_loss')
        rows.append(row)
    print(json.dumps({'pairs': rows, 'summary': result['summary'], 'measurement': result['measurement'],
                      'comparison_ns': result['comparison_ns'], 'artifact_digest': digest(result)}))
    return 3 if result['summary']['failed_seeds'] else 0
