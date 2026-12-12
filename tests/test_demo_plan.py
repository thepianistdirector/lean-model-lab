"""Keep the contributor view tied to the published task identities."""
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DemoPlanTests(unittest.TestCase):
    def check_dependencies(self, q, quests):
        for dependency in q['depends_on']:
            self.assertIn(dependency, quests)
            self.assertIn(quests[dependency]['status'], ('OPEN', 'DONE'))

    def test_completed_prerequisite_still_satisfies_an_open_study(self):
        edge = {'depends_on': ['Q-008']}
        self.check_dependencies(edge, {'Q-008': {'status': 'DONE'}})
        for invalid in [{}, {'Q-008': {'status': 'SUPERSEDED'}}]:
            with self.assertRaises(AssertionError):
                self.check_dependencies(edge, invalid)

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
                self.check_dependencies(q, quests)
                for step in q['work_steps']:
                    for old in catalog:
                        if old['status'] == 'SUPERSEDED':
                            self.assertNotIn(old['id'], step)

    def test_two_studies_need_the_practice_data_and_evidence_chain(self):
        catalog = json.loads((ROOT / 'tanduna/quests.json').read_text())['quests']
        for q in catalog:
            if q['id'] in ('Q-043', 'Q-092'):
                self.assertTrue({'Q-031', 'Q-034', 'Q-075', 'Q-076'} <= set(q['depends_on']))

    def test_review_guidance_depends_on_the_builder(self):
        guide = (ROOT / 'CONTRIBUTING.md').read_text()
        model_file = '.github/review-models.json'
        models = json.loads((ROOT / model_file).read_text())['models']
        self.assertIn('](' + model_file + ')', guide)
        rule = next(line for line in guide.splitlines() if model_file in line)
        examples = re.findall(r'`((?:gpt-|claude-|gemini-)[^`]+)`', rule)
        self.assertEqual(len(examples), 2)
        self.assertEqual({models[name] for name in examples}, {'anthropic', 'google'})
        self.assertNotIn('/pull/', rule)
        self.assertIn('two independent', guide)
        self.assertIn('builder’s family', guide)
        self.assertIn('current head SHA', guide)
        self.assertIn('high or higher', guide)
