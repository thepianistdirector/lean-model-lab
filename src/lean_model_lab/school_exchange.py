"""Offline method proposals. Nothing in a returned file grants write access."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import re
from zipfile import ZipFile, ZipInfo

from .contracts import ContractError, canonical_bytes, digest, keys
from .school import METHODS
from .school_cost import verify


def review(study):
    verify(study)
    return {'format': 'school-review-v1', 'study_digest': study['digest'],
            'candidate': study['plan']['methods'][0], 'notes': '', 'parent': None}


def _validate(state):
    keys(state, {'format', 'study_digest', 'candidate', 'notes', 'parent'}, 'review')
    if (state['format'] != 'school-review-v1' or state['candidate'] not in METHODS
            or not isinstance(state['notes'], str) or len(state['notes']) > 4096):
        raise ContractError('invalid review')
    for value in [state['study_digest']] + ([] if state['parent'] is None else [state['parent']]):
        if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
            raise ContractError('invalid review digest')


def proposal(state, candidate):
    _validate(state)
    if candidate not in METHODS:
        raise ContractError('unknown candidate')
    return {'format': 'school-proposal-v1', 'revision': digest(state), 'candidate': candidate}


def preview(state, change):
    _validate(state)
    keys(change, {'format', 'revision', 'candidate'}, 'method proposal')
    if change != proposal(state, change['candidate']):
        raise ContractError('stale or invalid proposal, export a fresh review')
    if state['candidate'] == change['candidate']:
        raise ContractError('no method change')
    return {'before': state['candidate'], 'after': change['candidate'],
            'revision': digest(state), 'approval_digest': digest(change)}


def apply(state, change, approval_digest):
    result = preview(state, change)
    if result['approval_digest'] != approval_digest:
        raise ContractError('approval does not match preview')
    return dict(state, candidate=result['after'], parent=digest(state))


def restore(current, previous):
    _validate(current)
    _validate(previous)
    if current['parent'] != digest(previous):
        raise ContractError('previous review does not match parent')
    return deepcopy(previous)


def export(study, state, include):
    """Build a review copy by positive selection. Never send raw ledger objects."""
    _validate(state)
    if state['study_digest'] != study['digest']:
        raise ContractError('review belongs to a different study')
    if not isinstance(include, list) or any(k not in ('costs', 'regressions') for k in include):
        raise ContractError('unknown export selection')
    summary = verify(study)
    trial_rows = study['trials']
    items = {
        'profile.json': study['plan']['profile'],
        'summary.json': {m: {'eligible': row['eligible'], 'quality_delta': row['quality_delta']}
                         for m, row in summary['arms'].items()},
        'proposal.json': proposal(state, state['candidate']),
    }
    if 'costs' in include:
        fields = ('wall_ns', 'setup_ns', 'predict_ns', 'evaluate_ns', 'peak_bytes')
        items['costs.json'] = {'attempt_ns': summary['attempt_ns'], 'total_ns': study['total_ns'],
            'trials': [{'seed': trial['seed'], 'status': trial['status'],
                        'method': trial['candidate']['method'], 'total_ns': trial['total_ns'],
                        **{arm: {f: trial[arm].get(f) for f in fields}
                           for arm in ('baseline', 'candidate')}} for trial in trial_rows]}
    if 'regressions' in include:
        items['regressions.json'] = [{'seed': t['seed'], 'method': t['candidate']['method'],
                                      'regressions': t['regressions']} for t in trial_rows]
    content = {name: canonical_bytes(value) + b'\n' for name, value in items.items()}
    content['README.md'] = (
        '# School routing review\n\nSynthetic development only. This selection cannot replay a study.\n\n'
        'Compare candidate minus baseline errors across shuffled seeds. NULL does not prove parity. '
        'Fit requires both worker peaks and the floor for each language.\n\n'
        'Edit only candidate in a copy of proposal.json. Options are full (reference), '
        'first (shortcut), indexed (prefix collisions) or postings (all matching words). '
        'Return only that copy. '
        'The owner previews the revision and decides whether to create a new local review. '
        'Changing a proposed method never changes a recorded result.\n').encode()
    content['manifest.json'] = canonical_bytes({
        'format': 'school-exchange-v1', 'study_digest': study['digest'], 'revision': digest(state),
        'sha256': {name: sha256(raw).hexdigest() for name, raw in content.items()},
    }) + b'\n'
    stream = BytesIO()
    with ZipFile(stream, 'w') as archive:
        for name in sorted(content):
            archive.writestr(ZipInfo(name), content[name])
    return stream.getvalue()
