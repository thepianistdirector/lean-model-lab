"""A fixed, synthetic development task for testing local routing shortcuts."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import random
import subprocess
import sys
import time

from .contracts import ContractError, canonical_bytes, digest, integer, keys, parse_json

# Reference phrases and development requests are separate. Labels are used
# only after prediction. A shared Portuguese prefix makes truncation risky.
REFERENCES = (
    ('es', 'horario clase', 'schedule'), ('es', 'biblioteca libro', 'library'),
    ('es', 'comedor menú', 'meals'), ('es', 'autobús ruta', 'transport'),
    ('es', 'beca solicitud', 'aid'), ('es', 'salud enfermería', 'health'),
    ('es', 'matrícula curso', 'enrollment'), ('es', 'deportes equipo', 'sports'),
    ('es', 'contraseña cuenta', 'support'), ('es', 'examen fecha', 'exams'),
    ('pt', 'cartão biblioteca', 'library'), ('pt', 'cartão almoço', 'meals'),
)
REQUESTS = (
    ('es-01', 'horario de clase', 'schedule'), ('es-02', 'biblioteca devolver libro', 'library'),
    ('es-03', 'comedor menú semanal', 'meals'), ('es-04', 'autobús de mi ruta', 'transport'),
    ('es-05', 'beca nueva solicitud', 'aid'), ('es-06', 'salud consultar enfermería', 'health'),
    ('es-07', 'matrícula nuevo curso', 'enrollment'), ('es-08', 'deportes unirse al equipo', 'sports'),
    ('es-09', 'contraseña de mi cuenta', 'support'), ('es-10', 'examen próxima fecha', 'exams'),
    ('pt-01', 'cartão da biblioteca', 'library'), ('pt-02', 'cartão do almoço', 'meals'),
)
METHODS = ('full', 'first', 'indexed', 'postings')
LANGUAGES = ('es', 'pt')


def profile(memory_mib=32, floor=90):
    """A device acceptance limit, not an OS allocation or a training grant."""
    integer(memory_mib, 1, 4096, 'memory_mib')
    integer(floor, 1, 100, 'floor')
    return {'schema_version': 1, 'task': 'school-routing-v1', 'memory_mib': memory_mib,
            'floor_percent': floor, 'fixture_digest': digest([REFERENCES, REQUESTS])}


def validate(plan):
    keys(plan, set(profile()), 'profile')
    if digest(plan) != digest(profile(plan['memory_mib'], plan['floor_percent'])):
        raise ContractError('profile or fixture drift')


def suggest(plan):
    """The cheap heuristic looks at reference phrases, never development labels."""
    validate(plan)
    prefixes = {(lang, phrase.split()[0]) for lang, phrase, _ in REFERENCES}
    collisions = len(REFERENCES) - len(prefixes)
    return {'candidate': 'first' if len(prefixes) * 5 >= 4 * len(REFERENCES) else 'indexed',
            'prefix_collisions': collisions, 'status': 'HYPOTHESIS',
            'reason': 'Most reference prefixes are unique. Test collisions in every language.',
            'profile_digest': digest(plan)}


def _router(method):
    if method not in METHODS:
        raise ContractError('unknown routing method')
    examples = defaultdict(list)
    index = defaultdict(list)
    for lang, phrase, label in REFERENCES:
        record = (frozenset(phrase.split()), label)
        examples[lang].append(record)
        if method == 'postings':
            for token in record[0]:
                index[lang, token].append(len(examples[lang]) - 1)
        elif method != 'full':
            index[lang, phrase.split()[0]].append(record)

    def predict(lang, query):
        words = query.casefold().split()
        options = examples[lang]
        if method == 'postings':
            # Only a reference sharing a word can score above zero. Preserve
            # source order for ties. A zero-overlap query needs the fallback.
            hits = {i for token in words for i in index.get((lang, token), ())}
            if hits:
                options = [options[i] for i in sorted(hits)]
        elif method != 'full':
            options = index.get((lang, words[0] if words else ''), options)
            if method == 'first':
                options = options[:1]
        # Nearest reference by shared word count, stable ties in source order.
        tokens = set(words)
        best = max(options, key=lambda item: len(item[0] & tokens))
        return best[1], len(options)

    return predict


def _peak():
    if sys.platform == 'linux':
        try:
            for line in Path('/proc/self/status').read_text().splitlines():
                if line.startswith('VmHWM:') and line.endswith(' kB'):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError):
            pass
    return None


def _work(seed):
    integer(seed, 0, 2**32 - 1, 'seed')
    rows = list(REQUESTS)
    random.Random(seed).shuffle(rows)
    return rows


def _run(method, seed):
    start = time.perf_counter_ns()
    predict = _router(method)
    work = _work(seed)
    ready = time.perf_counter_ns()
    rows = []
    for uid, query, _ in work:
        label, count = predict(uid[:2], query)
        rows.append({'id': uid, 'label': label, 'comparisons': count})
    done = time.perf_counter_ns()
    return {'method': method, 'work_digest': digest(work), 'predictions': rows,
            'setup_ns': ready - start, 'predict_ns': done - ready, 'peak_bytes': _peak()}


def measure(method, seed):
    """Measure each arm in a clean interpreter, including zipapp execution."""
    code = ('import sys,json; sys.path.insert(0,sys.argv[1]); '
            'from lean_model_lab.school import _run; '
            'print(json.dumps(_run(sys.argv[2],int(sys.argv[3]))))')
    start = time.perf_counter_ns()
    try:
        process = subprocess.run([sys.executable, '-I', '-c', code,
                                  str(Path(__file__).resolve().parents[1]), method, str(seed)],
                                 capture_output=True, timeout=5, check=True)
        row = parse_json(process.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        row = {'method': method, 'error': type(exc).__name__}
    row['wall_ns'] = time.perf_counter_ns() - start
    return row


def _score(arm, work):
    start = time.perf_counter_ns()
    rows = arm['predictions']
    if arm['work_digest'] != digest(work) or [row['id'] for row in rows] != [w[0] for w in work]:
        raise ContractError('work changed or missing')
    slices = {lang: {'correct': 0, 'count': 0} for lang in LANGUAGES}
    for row, (uid, _, expected) in zip(rows, work):
        group = slices[uid[:2]]
        group['count'] += 1
        group['correct'] += int(row['label'] == expected)
    arm.update(slices=slices, correct=sum(s['correct'] for s in slices.values()),
               comparisons=sum(row['comparisons'] for row in rows))
    arm['evaluate_ns'] = time.perf_counter_ns() - start


def compare(plan, candidate=None, seed=1):
    start = time.perf_counter_ns()
    validate(plan)
    plan = plan.copy()
    recommendation = suggest(plan)
    if candidate is None:
        candidate = recommendation['candidate']
    if candidate not in METHODS:
        raise ContractError('unknown routing method')
    integer(seed, 0, 2**32 - 1, 'seed')
    methods = {'baseline': 'full', 'candidate': candidate}
    order = list(methods) if seed % 2 else list(reversed(methods))
    attempts = {k: measure(methods[k], seed) for k in order}
    return _assess(plan, candidate, seed, attempts, start)


def _assess(plan, candidate, seed, attempts, start):
    methods = {'baseline': 'full', 'candidate': candidate}
    order = list(methods) if seed % 2 else list(reversed(methods))
    work = _work(seed)
    recommendation = suggest(plan)
    reasons, regressions, unknown, errors = [], [], [], []
    for name in order:
        arm = attempts[name]
        if 'error' in arm:
            errors.append(f"{name}: {arm['error']}")
            continue
        _score(arm, work)
        if arm['method'] != methods[name]:
            raise ContractError('method drift')
        for lang, group in arm['slices'].items():
            if not group['count'] or 100 * group['correct'] < plan['floor_percent'] * group['count']:
                reasons.append(f'{name} {lang}: below floor')
        if arm['peak_bytes'] is None:
            unknown.append(f'{name}: peak memory unavailable')
        elif arm['peak_bytes'] > plan['memory_mib'] * 1024**2:
            reasons.append(f'{name}: over memory budget')
    if not errors:
        a, b = attempts['baseline'], attempts['candidate']
        for left, right, (uid, _, expected) in zip(a['predictions'], b['predictions'], work):
            if left['label'] == expected != right['label']:
                regressions.append({'id': uid, 'expected': expected, 'observed': right['label']})
        if regressions:
            reasons.append('lost a correct answer')
    if errors:
        status = 'FAILED'
    elif reasons:
        status = 'REJECTED'
    elif unknown:
        status = 'UNVERIFIED'
    else:
        status = 'ELIGIBLE'
    return {'schema_version': 1, 'profile': plan, 'profile_digest': digest(plan),
            'suggestion': recommendation, 'seed': seed, 'order': order, **attempts, 'status': status,
            'regressions': regressions, 'reasons': errors + reasons + unknown,
            'energy': 'UNAVAILABLE', 'total_ns': time.perf_counter_ns() - start,
            'scope': 'Synthetic development only. Eligibility does not establish a speedup.'}
