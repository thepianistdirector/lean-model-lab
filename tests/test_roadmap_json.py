"""Shape and sync checks for the long-term roadmap published to Tanduna (tanduna/roadmap.json)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HORIZONS = ('5 years', '3 years', '12 months')
QUARTERS = (('Q1 · Dec 2026–Feb 2027', 'now'), ('Q2 · Mar–May 2027', 'next'),
            ('Q3 · Jun–Aug 2027', 'later'), ('Q4 · Sep–Nov 2027', 'later'))


def _load() -> dict:
    return json.loads((ROOT / 'tanduna' / 'roadmap.json').read_text(encoding='utf-8'))


def _check_goals(test: unittest.TestCase, goals: list, where: str) -> None:
    test.assertIsInstance(goals, list, where)
    test.assertTrue(1 <= len(goals) <= 8, f'{where}: 1 to 8 goals required')
    for goal in goals:
        test.assertIsInstance(goal, str, where)
        test.assertTrue(0 < len(goal) <= 240, f'{where}: goal longer than 240 characters')


class RoadmapJsonShapeTests(unittest.TestCase):
    def test_exact_top_level_shape(self) -> None:
        data = _load()
        self.assertEqual(set(data), {'vision', 'horizons', 'quarters'})
        self.assertTrue(0 < len(data['vision']) <= 1200)

    def test_horizons(self) -> None:
        horizons = _load()['horizons']
        self.assertEqual([h['label'] for h in horizons], list(HORIZONS))
        for h in horizons:
            self.assertEqual(set(h), {'label', 'summary', 'goals'})
            self.assertTrue(0 < len(h['summary']) <= 800, h['label'])
            _check_goals(self, h['goals'], h['label'])

    def test_quarters(self) -> None:
        quarters = _load()['quarters']
        self.assertEqual([(q['label'], q['status']) for q in quarters], list(QUARTERS))
        for q in quarters:
            self.assertEqual(set(q), {'label', 'status', 'theme', 'summary', 'goals'})
            self.assertTrue(0 < len(q['theme']) <= 120, q['label'])
            self.assertTrue(0 < len(q['summary']) <= 800, q['label'])
            _check_goals(self, q['goals'], q['label'])


class RoadmapJsonSyncTests(unittest.TestCase):
    def test_roadmap_md_renders_every_part(self) -> None:
        data = _load()
        roadmap = (ROOT / 'ROADMAP.md').read_text(encoding='utf-8')
        self.assertIn('## Long-term roadmap', roadmap)
        self.assertIn(data['vision'], roadmap)
        for part in data['horizons'] + data['quarters']:
            self.assertIn(part['label'], roadmap)
            self.assertIn(part['summary'], roadmap)
            for goal in part['goals']:
                self.assertIn(goal, roadmap)

    def test_readme_carries_vision_and_horizons(self) -> None:
        data = _load()
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn(data['vision'], readme)
        for h in data['horizons']:
            self.assertIn(h['summary'], readme, f"README lacks the {h['label']} summary")
        for q in data['quarters']:
            self.assertIn(q['summary'], readme, f"README lacks the {q['label']} summary")


class RoadmapJsonValidatorTests(unittest.TestCase):
    def test_empty_roadmap_json_is_a_validation_error_not_a_skipped_check(self) -> None:
        import shutil
        import sys
        import tempfile
        sys.path.insert(0, str(ROOT / 'tools'))
        from validate_plan import validate_repository
        with tempfile.TemporaryDirectory(dir=ROOT / '.cache') as raw:
            fixture = Path(raw)
            for name in ('plan', 'tanduna'):
                shutil.copytree(ROOT / name, fixture / name)
            for name in ('README.md', 'ROADMAP.md', 'TASKS.md'):
                shutil.copy2(ROOT / name, fixture / name)
            self.assertFalse([e for e in validate_repository(fixture) if 'projection' in e])
            (fixture / 'tanduna' / 'roadmap.json').write_text('{}', encoding='utf-8')
            errors = validate_repository(fixture)
            self.assertTrue(any(e.startswith('cannot render generated projections') for e in errors), errors)


if __name__ == '__main__':
    unittest.main()
