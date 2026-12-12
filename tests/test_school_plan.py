"""Ensure each two-week demo has a falsifier and keeps real task identities."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SchoolPlanTests(unittest.TestCase):
    def test_first_year_connects_the_device_to_an_outside_check(self):
        roadmap = json.loads((ROOT / 'tanduna/roadmap.json').read_text())
        readme = (ROOT / 'README.md').read_text()
        for year in ('2029', '2031', '2036'):
            self.assertIn(year, str(roadmap))
            self.assertIn(year, readme)
        self.assertIn('synthetic loss differences', readme)
        for quarter in roadmap['quarters']:
            self.assertIn('agent', ' '.join(quarter['goals']).lower())

    def test_reviewable_pilots_link_to_real_quests_without_replacing_them(self):
        waves = json.loads((ROOT / 'tanduna/quarter-plan.json').read_text())['waves']
        active = {q['id'] for w in waves for q in w['quests']}
        for wave in waves:
            pilot = wave['pilot']
            self.assertTrue(set(pilot['related']) <= active)
            self.assertTrue(pilot['related'])
            for k in ('first_test', 'scope', 'excludes', 'command', 'agent', 'acceptance'):
                self.assertTrue(pilot[k])
            self.assertIn(pilot['acceptance'], (ROOT / 'ROADMAP.md').read_text())
