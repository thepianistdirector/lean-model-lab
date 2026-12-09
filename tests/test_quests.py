"""Validation tests for the Tanduna contributor quests catalog."""
from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / 'tools' / 'validate_quests.py'


def _load_validator():
    spec = importlib.util.spec_from_file_location('validate_quests_tool', VALIDATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class QuestsCatalogTests(unittest.TestCase):
    def test_quests_catalog_and_validator_exist_and_pass(self) -> None:
        self.assertTrue(VALIDATOR_PATH.is_file(), 'Missing tools/validate_quests.py')
        quests_path = ROOT / 'tanduna' / 'quests.json'
        self.assertTrue(quests_path.is_file(), 'Missing tanduna/quests.json')
        tool = _load_validator()
        data = json.loads(quests_path.read_text(encoding='utf-8'))
        errors = tool.validate_quests_data(data)
        self.assertEqual(errors, [], f'Unexpected quest validation errors: {errors}')
        self.assertTrue(6 <= len(data['quests']) <= 200)

    def test_validator_rejects_missing_fields_duplicates_and_bad_paths(self) -> None:
        tool = _load_validator()
        base = json.loads((ROOT / 'tanduna' / 'quests.json').read_text(encoding='utf-8'))

        bad_diff = copy.deepcopy(base)
        bad_diff['quests'][0]['difficulty'] = 'impossible'
        self.assertTrue(tool.validate_quests_data(bad_diff))

        unhashable_diff = copy.deepcopy(base)
        unhashable_diff['quests'][0]['difficulty'] = ['easy']
        self.assertTrue(tool.validate_quests_data(unhashable_diff))

        unhashable_milestone = copy.deepcopy(base)
        unhashable_milestone['quests'][0]['milestone'] = ['M2']
        self.assertTrue(tool.validate_quests_data(unhashable_milestone))

        null_labels_easy = copy.deepcopy(base)
        null_labels_easy['quests'][0]['labels'] = None
        self.assertTrue(tool.validate_quests_data(null_labels_easy))

        dup_id = copy.deepcopy(base)
        dup_id['quests'][1]['id'] = dup_id['quests'][0]['id']
        self.assertTrue(tool.validate_quests_data(dup_id))

        bad_path = copy.deepcopy(base)
        bad_path['quests'][0]['scope_paths'] = ['../outside.py']
        self.assertTrue(tool.validate_quests_data(bad_path))

        missing_label = copy.deepcopy(base)
        missing_label['quests'][0]['labels'] = ['enhancement']
        self.assertTrue(tool.validate_quests_data(missing_label))

        null_issue = copy.deepcopy(base)
        null_issue['quests'][0]['github_issue'] = None
        self.assertTrue(tool.validate_quests_data(null_issue))

        bad_issue_num = copy.deepcopy(base)
        bad_issue_num['quests'][0]['github_issue'] = 'https://github.com/thepianistdirector/lean-model-lab/issues/0'
        self.assertTrue(tool.validate_quests_data(bad_issue_num))

        for bad_status in (None, 'CLAIMED', ['DONE']):
            bad = copy.deepcopy(base)
            bad['quests'][0]['status'] = bad_status
            self.assertTrue(tool.validate_quests_data(bad), bad_status)

        no_status = copy.deepcopy(base)
        del no_status['quests'][0]['status']
        self.assertTrue(tool.validate_quests_data(no_status))

        dup_issue = copy.deepcopy(base)
        dup_issue['quests'][1]['github_issue'] = dup_issue['quests'][0]['github_issue']
        self.assertTrue(tool.validate_quests_data(dup_issue))



class QuestPlanningFieldTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_validator()
        self.base = json.loads((ROOT / 'tanduna' / 'quests.json').read_text(encoding='utf-8'))

    def _with(self, **fields):
        data = copy.deepcopy(self.base)
        data['quests'][-1].update(fields)
        return self.tool.validate_quests_data(data)

    def test_depends_on_must_name_other_known_quests(self) -> None:
        last = self.base['quests'][-1]['id']
        self.assertTrue(self._with(depends_on=['Q-999']))
        self.assertTrue(self._with(depends_on=[last]))
        self.assertTrue(self._with(depends_on='Q-002'))
        self.assertTrue(self._with(depends_on=[{}]), 'an unhashable dependency is reported, not raised')

    def test_tanduna_task_id_must_be_well_formed(self) -> None:
        self.assertTrue(self._with(tanduna_task_id='tsk_123'))
        self.assertTrue(self._with(tanduna_task_id=7))
        self.assertFalse(self._with(tanduna_task_id='tsk_' + '0' * 32))

    def test_dependency_cycles_are_rejected(self) -> None:
        data = copy.deepcopy(self.base)
        first, second = data['quests'][0], data['quests'][1]
        first['depends_on'] = [second['id']]
        second['depends_on'] = [first['id']]
        self.assertTrue(self.tool.validate_quests_data(data))

    def test_size_and_work_steps_are_checked_when_present(self) -> None:
        self.assertTrue(self._with(size='XL'))
        self.assertTrue(self._with(work_steps=[]))
        self.assertTrue(self._with(work_steps=['ok', '']))
        self.assertTrue(self._with(wave=''))

    def test_superseded_quests_name_an_open_replacement(self) -> None:
        data = copy.deepcopy(self.base)
        old, new = data['quests'][-2], data['quests'][-1]
        old['status'] = 'SUPERSEDED'
        old['superseded_by'] = new['id']
        new['status'] = 'OPEN'
        new['replaces'] = [old['id']]
        for q in data['quests']:
            q['depends_on'] = [d for d in q.get('depends_on', []) if d != old['id']]
        self.assertEqual(self.tool.validate_quests_data(data), [])

        missing = copy.deepcopy(data)
        del missing['quests'][-2]['superseded_by']
        self.assertTrue(self.tool.validate_quests_data(missing))

        unknown = copy.deepcopy(data)
        unknown['quests'][-2]['superseded_by'] = 'Q-999'
        self.assertTrue(self.tool.validate_quests_data(unknown))

        chained = copy.deepcopy(data)
        chained['quests'][-1]['status'] = 'SUPERSEDED'
        chained['quests'][-1]['superseded_by'] = chained['quests'][-2]['id']
        self.assertTrue(self.tool.validate_quests_data(chained))

        stray = copy.deepcopy(data)
        stray['quests'][-1]['superseded_by'] = stray['quests'][0]['id']
        self.assertTrue(self.tool.validate_quests_data(stray), 'only a superseded quest may name a replacement')

    def test_replaces_and_superseded_by_must_agree(self) -> None:
        data = copy.deepcopy(self.base)
        old, new = data['quests'][-2], data['quests'][-1]
        old['status'] = 'SUPERSEDED'
        old['superseded_by'] = new['id']
        new['status'] = 'OPEN'
        new['replaces'] = [old['id']]
        for q in data['quests']:
            q['depends_on'] = [d for d in q.get('depends_on', []) if d != old['id']]
        self.assertEqual(self.tool.validate_quests_data(data), [])

        forgotten = copy.deepcopy(data)
        forgotten['quests'][-1]['replaces'] = []
        self.assertTrue(self.tool.validate_quests_data(forgotten), 'a superseded quest missing from replaces')

        unclaimed = copy.deepcopy(data)
        unclaimed['quests'][-1]['replaces'] = [old['id'], unclaimed['quests'][0]['id']]
        self.assertTrue(self.tool.validate_quests_data(unclaimed), 'replaces names a quest that was not superseded by it')

        malformed = copy.deepcopy(data)
        malformed['quests'][-1]['replaces'] = old['id']
        self.assertTrue(self.tool.validate_quests_data(malformed), 'replaces must be a list')

        numeric = copy.deepcopy(data)
        numeric['quests'][-1]['replaces'] = 1
        self.assertTrue(self.tool.validate_quests_data(numeric), 'a non-list replaces is reported, not raised')

    def test_open_quests_never_depend_on_a_superseded_quest(self) -> None:
        data = copy.deepcopy(self.base)
        old, new = data['quests'][-2], data['quests'][-1]
        old['status'] = 'SUPERSEDED'
        old['superseded_by'] = new['id']
        for q in data['quests']:
            q['depends_on'] = [d for d in q.get('depends_on', []) if d != old['id']]
        first = next(q for q in data['quests'] if q['status'] == 'OPEN' and q is not new)
        first['depends_on'] = [old['id']]
        errors = self.tool.validate_quests_data(data)
        self.assertTrue(any('superseded' in e for e in errors), errors)

    def test_quest_count_upper_bound(self) -> None:
        data = copy.deepcopy(self.base)
        data['quests'] = data['quests'] * 10
        errors = self.tool.validate_quests_data(data)
        self.assertTrue(any('quest count' in e for e in errors))


if __name__ == '__main__':
    unittest.main()
