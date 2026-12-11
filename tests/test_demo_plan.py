"""Keep the contributor view tied to the published task identities."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DemoPlanTests(unittest.TestCase):
    def test_every_demo_has_a_stop_rule_and_reviewable_quests(self):
        waves = json.loads((ROOT / 'tanduna/quarter-plan.json').read_text())['waves']
        catalog = json.loads((ROOT / 'tanduna/quests.json').read_text())['quests']
        quests = {q['id']: q for q in catalog}
        for wave in waves:
            self.assertTrue(wave.get('demo'))
            self.assertTrue(wave.get('reject_if'))
            for entry in wave['quests']:
                q = quests[entry['id']]
                self.assertEqual(q['title'], entry['title'])
                self.assertEqual(q['wave'], wave['name'])
                self.assertTrue(q['first_test'])
                self.assertTrue(q['excludes'])
                self.assertGreater(q['max_changed_lines'], 0)
                self.assertTrue(q['work_steps'])
                for dependency in q['depends_on']:
                    self.assertEqual(quests[dependency]['status'], 'OPEN')
                for step in q['work_steps']:
                    for old in catalog:
                        if old['status'] == 'SUPERSEDED':
                            self.assertNotIn(old['id'], step)

    def test_two_studies_need_the_practice_data_and_evidence_chain(self):
        catalog = json.loads((ROOT / 'tanduna/quests.json').read_text())['quests']
        for q in catalog:
            if q['id'] in ('Q-043', 'Q-092'):
                self.assertTrue({'Q-031', 'Q-034', 'Q-075', 'Q-076'} <= set(q['depends_on']))
