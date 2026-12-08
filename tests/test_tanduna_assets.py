"""Checks for the Tanduna quarter grouping and the project images listed for upload."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAVE_DATES = [
    ('2026-12-08', '2026-12-21'), ('2026-12-22', '2027-01-04'), ('2027-01-05', '2027-01-18'),
    ('2027-01-19', '2027-02-01'), ('2027-02-02', '2027-02-15'), ('2027-02-16', '2027-03-01'),
]


class QuarterPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = json.loads((ROOT / 'tanduna' / 'quarter-plan.json').read_text(encoding='utf-8'))
        quests = json.loads((ROOT / 'tanduna' / 'quests.json').read_text(encoding='utf-8'))['quests']
        self.quests = {q['id']: q for q in quests}

    def test_six_two_week_waves_with_plain_names(self) -> None:
        waves = self.plan['waves']
        self.assertEqual([(w['start'], w['end']) for w in waves], WAVE_DATES)
        for number, wave in enumerate(waves, 1):
            self.assertTrue(wave['name'].startswith(f'Wave {number} · '), wave['name'])
            self.assertIn(': ', wave['name'])
            self.assertTrue(wave['quests'], f'wave {number} is empty')

    def test_every_open_quest_is_placed_once_with_its_task_id(self) -> None:
        placed = [q for w in self.plan['waves'] for q in w['quests']]
        ids = [q['id'] for q in placed]
        self.assertEqual(len(ids), len(set(ids)), 'a quest is placed twice')
        open_ids = {k for k, q in self.quests.items() if q['status'] == 'OPEN'}
        self.assertEqual(set(ids), open_ids)
        for q in placed:
            self.assertRegex(q['taskId'], r'^tsk_[0-9a-f]{32}$')
        self.assertEqual(len({q['taskId'] for q in placed}), len(placed), 'a Tanduna task is reused')

    @staticmethod
    def _mismatched_task_ids(plan: dict, quests: dict) -> list[str]:
        return [q['id'] for w in plan['waves'] for q in w['quests']
                if quests[q['id']].get('tanduna_task_id') != q['taskId']]

    def test_task_ids_match_the_quest_catalog(self) -> None:
        self.assertEqual(self._mismatched_task_ids(self.plan, self.quests), [])
        swapped = json.loads(json.dumps(self.plan))
        first, second = swapped['waves'][0]['quests'][:2]
        first['taskId'], second['taskId'] = second['taskId'], first['taskId']
        self.assertEqual(self._mismatched_task_ids(swapped, self.quests), [first['id'], second['id']])

    def test_dependencies_never_point_to_a_later_wave(self) -> None:
        position = {}
        for index, wave in enumerate(self.plan['waves']):
            for order, q in enumerate(wave['quests']):
                position[q['id']] = (index, order)
        for qid, (wave, order) in position.items():
            for dep in self.quests[qid].get('depends_on', []):
                if dep in position:
                    self.assertLess(position[dep], (wave, order), f'{qid} is placed before its dependency {dep}')


class ProjectImagesTests(unittest.TestCase):
    def test_images_are_listed_for_upload_within_tanduna_limits(self) -> None:
        folder = ROOT / 'docs' / 'assets' / 'tanduna'
        listed = json.loads((folder / 'images.json').read_text(encoding='utf-8'))
        self.assertTrue(3 <= len(listed) <= 6)
        self.assertEqual([bool(i.get('cover')) for i in listed], [True] + [False] * (len(listed) - 1),
                         'exactly one cover, listed first')
        files = {p.name for p in folder.iterdir() if p.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}}
        self.assertEqual({i['file'] for i in listed}, files, 'images.json must list exactly the image files')
        sizes = [(folder / i['file']).stat().st_size for i in listed]
        self.assertTrue(all(size <= 3 * 1024 * 1024 for size in sizes))
        self.assertLessEqual(sum(sizes), 8 * 1024 * 1024)
        doc = (folder / 'IMAGES.md').read_text(encoding='utf-8')
        for image in listed:
            self.assertTrue(0 < len(image['altText']) <= 300)
            self.assertIn(f"`{image['file']}`", doc)
            self.assertIn(image['altText'], doc, 'alt text must match IMAGES.md')
        self.assertIn('docs/assets/tanduna/cover.jpg', (ROOT / 'README.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
