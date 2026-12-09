#!/usr/bin/env python3
"""Validate tanduna/quests.json schema and contributor quest invariants."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
QUEST_ID_RE = re.compile(r'^Q-\d{3}$')
GITHUB_ISSUE_RE = re.compile(r'^https://github\.com/thepianistdirector/lean-model-lab/issues/[1-9]\d*$')
DIFFICULTIES = {'easy', 'medium', 'hard'}
MILESTONES = {'M2', 'M3', 'M4', 'M5'}
STATUSES = {'OPEN', 'DONE', 'SUPERSEDED'}
REQUIRED_TOP_KEYS = {'schema_version', 'project', 'repo', 'tanduna_url', 'quests'}
REQUIRED_QUEST_KEYS = {
    'id',
    'title',
    'objective',
    'acceptance_criteria',
    'scope_paths',
    'test_command',
    'expected_deliverable',
    'difficulty',
    'milestone',
    'labels',
    'github_issue',
    'status',
}


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


MIN_QUESTS = 6
MAX_QUESTS = 200
SIZES = {'S', 'M', 'L'}


def _check_planning_fields(label: str, q: dict, errors: list[str]) -> None:
    """Optional planning fields: wave, size, work_steps, depends_on."""
    if 'wave' in q and not _nonempty_str(q['wave']):
        errors.append(f'{label}: wave must be a non-empty string when present')
    if 'size' in q and (not isinstance(q['size'], str) or q['size'] not in SIZES):
        errors.append(f'{label}: size must be one of {sorted(SIZES)} when present')
    if 'work_steps' in q:
        steps = q['work_steps']
        if not isinstance(steps, list) or not steps or not all(_nonempty_str(s) for s in steps):
            errors.append(f'{label}: work_steps must be a non-empty list of strings when present')
    if 'depends_on' in q:
        deps = q['depends_on']
        if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
            errors.append(f'{label}: depends_on must be a list of quest ids when present')
    task_id = q.get('tanduna_task_id')
    if task_id is not None and not (isinstance(task_id, str) and re.fullmatch(r'tsk_[0-9a-f]{32}', task_id)):
        errors.append(f'{label}: tanduna_task_id must look like tsk_ followed by 32 hex digits')


def _check_dependencies(quests: list, errors: list[str]) -> None:
    ids = {q.get('id') for q in quests if isinstance(q.get('id'), str)}
    graph: dict[str, list[str]] = {}
    for q in quests:
        deps = q.get('depends_on', [])
        qid = q.get('id')
        if not isinstance(qid, str) or not isinstance(deps, list):
            continue
        for dep in deps:
            if not isinstance(dep, str):
                continue  # reported by the field check
            if dep == qid:
                errors.append(f'{qid}: depends_on must not name the quest itself')
            elif dep not in ids:
                errors.append(f'{qid}: depends_on names unknown quest {dep!r}')
        graph[qid] = [dep for dep in deps if isinstance(dep, str) and dep in ids and dep != qid]
    state: dict[str, int] = {}

    def visit(node: str) -> bool:
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1 or (state.get(nxt) is None and visit(nxt)):
                return True
        state[node] = 2
        return False

    for node in graph:
        if state.get(node) is None and visit(node):
            errors.append('depends_on contains a dependency cycle')
            return


def _check_supersession(quests: list, errors: list[str]) -> None:
    """A SUPERSEDED quest and its replacement name each other; nothing open builds on it."""
    status = {q.get('id'): q.get('status') for q in quests if isinstance(q.get('id'), str)}
    by_id = {q.get('id'): q for q in quests if isinstance(q.get('id'), str)}
    for q in quests:
        qid = q.get('id')
        if 'replaces' not in q:
            continue
        replaced = q['replaces']
        if not isinstance(replaced, list) or not all(isinstance(r, str) for r in replaced):
            errors.append(f'{qid}: replaces must be a list of quest ids')
            continue
        for r in replaced:
            if status.get(r) != 'SUPERSEDED' or by_id[r].get('superseded_by') != qid:
                errors.append(f'{qid}: replaces names {r}, which is not superseded by {qid}')
    for q in quests:
        qid = q.get('id')
        replacement = q.get('superseded_by')
        if q.get('status') == 'SUPERSEDED':
            if not isinstance(replacement, str) or replacement not in status or replacement == qid:
                errors.append(f'{qid}: a SUPERSEDED quest must name its replacement in superseded_by')
            elif status[replacement] == 'SUPERSEDED':
                errors.append(f'{qid}: superseded_by must name a quest that is not itself superseded')
            elif not isinstance(by_id[replacement].get('replaces'), list) or qid not in by_id[replacement]['replaces']:
                errors.append(f'{qid}: its replacement {replacement} must list it in replaces')
        elif 'superseded_by' in q:
            errors.append(f'{qid}: only a SUPERSEDED quest may set superseded_by')
        if q.get('status') == 'OPEN' and isinstance(q.get('depends_on'), list):
            for dep in q['depends_on']:
                if isinstance(dep, str) and status.get(dep) == 'SUPERSEDED':
                    errors.append(f'{qid}: depends_on names superseded quest {dep}; use its replacement')


def _is_safe_rel_path(value: Any) -> bool:
    if not _nonempty_str(value):
        return False
    if value.startswith('/') or value.startswith('\\'):
        return False
    parts = Path(value).parts
    return bool(parts) and '..' not in parts


def validate_quests_data(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ['top level must be a JSON object']
    missing_top = sorted(REQUIRED_TOP_KEYS - set(data))
    if missing_top:
        errors.append(f'missing top-level keys: {", ".join(missing_top)}')
    if data.get('schema_version') != 1:
        errors.append('schema_version must be 1')
    if data.get('project') != 'lean-model-lab':
        errors.append('project must be lean-model-lab')
    if not _nonempty_str(data.get('repo')) or not str(data.get('repo')).startswith('https://github.com/'):
        errors.append('repo must be an https://github.com/ URL')
    if not _nonempty_str(data.get('tanduna_url')) or not str(data.get('tanduna_url')).startswith('https://tanduna.com/'):
        errors.append('tanduna_url must be an https://tanduna.com/ URL')

    quests = data.get('quests')
    if not isinstance(quests, list) or not all(isinstance(q, dict) for q in quests):
        return errors + ['quests must be a list of objects']
    if not MIN_QUESTS <= len(quests) <= MAX_QUESTS:
        errors.append(f'quest count must be between {MIN_QUESTS} and {MAX_QUESTS} (found {len(quests)})')

    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    seen_issues: set[str] = set()
    for idx, q in enumerate(quests):
        label = str(q.get('id', f'quests[{idx}]'))
        missing = sorted(REQUIRED_QUEST_KEYS - set(q))
        if missing:
            errors.append(f'{label}: missing keys: {", ".join(missing)}')
            continue
        qid = q['id']
        if not isinstance(qid, str) or not QUEST_ID_RE.fullmatch(qid):
            errors.append(f'{label}: id must match Q-NNN')
        elif qid in seen_ids:
            errors.append(f'{label}: duplicate quest id')
        else:
            seen_ids.add(qid)

        title = q['title']
        if not _nonempty_str(title):
            errors.append(f'{label}: title must be non-empty')
        else:
            norm = title.strip().lower()
            if norm in seen_titles:
                errors.append(f'{label}: duplicate quest title')
            seen_titles.add(norm)

        for field in ('objective', 'test_command', 'expected_deliverable'):
            if not _nonempty_str(q[field]):
                errors.append(f'{label}: {field} must be a non-empty string')

        criteria = q['acceptance_criteria']
        if not isinstance(criteria, list) or not criteria or not all(_nonempty_str(c) for c in criteria):
            errors.append(f'{label}: acceptance_criteria must be a non-empty list of strings')

        paths = q['scope_paths']
        if not isinstance(paths, list) or not paths or not all(_is_safe_rel_path(p) for p in paths):
            errors.append(f'{label}: scope_paths must be a non-empty list of safe relative paths')

        difficulty = q['difficulty']
        if not isinstance(difficulty, str) or difficulty not in DIFFICULTIES:
            errors.append(f'{label}: difficulty must be one of {sorted(DIFFICULTIES)}')

        milestone = q['milestone']
        if not isinstance(milestone, str) or milestone not in MILESTONES:
            errors.append(f'{label}: milestone must be one of {sorted(MILESTONES)}')

        labels = q['labels']
        if not isinstance(labels, list) or not all(_nonempty_str(lb) for lb in labels) or 'quest' not in labels:
            errors.append(f'{label}: labels must be a string list containing "quest"')
        elif difficulty == 'easy' and 'good first issue' not in labels:
            errors.append(f'{label}: easy quests must include "good first issue" label')

        status = q['status']
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(f'{label}: status must be one of {sorted(STATUSES)}')

        gh_issue = q['github_issue']
        if not isinstance(gh_issue, str) or not GITHUB_ISSUE_RE.fullmatch(gh_issue):
            errors.append(f'{label}: github_issue must be a positive numeric GitHub issue URL for lean-model-lab')
        elif gh_issue in seen_issues:
            errors.append(f'{label}: duplicate github_issue URL')
        else:
            seen_issues.add(gh_issue)

        _check_planning_fields(label, q, errors)

    _check_dependencies(quests, errors)
    _check_supersession(quests, errors)
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    quests_path = args.root.resolve() / 'tanduna' / 'quests.json'
    if not quests_path.is_file():
        print(f'FAIL: missing {quests_path}')
        return 1
    try:
        data = json.loads(quests_path.read_text(encoding='utf-8'))
    except ValueError as exc:
        print(f'FAIL: invalid JSON in {quests_path}: {exc}')
        return 1
    errors = validate_quests_data(data)
    if errors:
        print(f'FAIL: {len(errors)} errors\n' + '\n'.join(f'- {e}' for e in errors))
        return 1
    print(f"PASS: {len(data['quests'])} Tanduna contributor quests validated in tanduna/quests.json")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
