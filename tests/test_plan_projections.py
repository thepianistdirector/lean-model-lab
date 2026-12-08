"""Validation tests for contributor docs and the ambitious 12-month ROADMAP projection."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlanProjectionTests(unittest.TestCase):
    def test_required_contributor_docs_exist(self) -> None:
        for rel in ('AGENTS.md', 'PROGRESS.md', 'BLOCKERS.md', 'README.md', 'CONTRIBUTING.md', 'ROADMAP.md'):
            path = ROOT / rel
            self.assertTrue(path.is_file(), f'Missing required contributor file: {rel}')
            self.assertTrue(path.read_text(encoding='utf-8').strip(), f'Empty file: {rel}')

    def test_roadmap_opens_with_vision_conditions_and_quarterly_milestones(self) -> None:
        plan = json.loads((ROOT / 'plan' / 'tasks.json').read_text(encoding='utf-8'))
        direction = plan.get('direction')
        self.assertIsInstance(direction, dict, 'plan/tasks.json must define top-level direction')
        for field in ('whatChangesForUsers', 'northStar', 'firstUsers', 'v1Proof', 'outOfScope'):
            self.assertTrue(direction.get(field), f'direction.{field} must be non-empty')
        self.assertGreaterEqual(len(direction.get('whatMustBeTrue', [])), 3)
        milestones = direction.get('milestones', [])
        self.assertGreaterEqual(len(milestones), 5, 'direction.milestones must define the full M1-M5 arc')
        roadmap = (ROOT / 'ROADMAP.md').read_text(encoding='utf-8')
        self.assertIn('## 12-Month Vision: What Changes for Users', roadmap)
        self.assertIn('### What Must Be True to Hit This', roadmap)
        self.assertIn('## 12-Month Quarterly Roadmap & Milestones', roadmap)
        for item in milestones:
            self.assertIn(item['id'], roadmap)
            self.assertIn(item['title'], roadmap)
            self.assertTrue(item.get('userCanDo'), f"Milestone {item['id']} missing userCanDo")
            self.assertTrue(item.get('whatShips'), f"Milestone {item['id']} missing whatShips")
            self.assertTrue(item.get('observableOutcomes'), f"Milestone {item['id']} missing observableOutcomes")

    def test_plain_roadmap_is_rendered_and_kept_in_sync_with_readme(self) -> None:
        plan = json.loads((ROOT / 'plan' / 'tasks.json').read_text(encoding='utf-8'))
        plain = plan['direction'].get('plainRoadmap')
        self.assertIsInstance(plain, dict, 'direction.plainRoadmap must exist')
        self.assertTrue(plain.get('summary'), 'direction.plainRoadmap.summary must be non-empty')
        headings = [s['heading'] for s in plain.get('sections', [])]
        self.assertTrue(any(h.startswith('Next 3 months') for h in headings), 'plainRoadmap lacks a "Next 3 months" section')
        for later in ('The next 12 months', 'In 3 years', 'In 5 years'):
            self.assertNotIn(later, headings, 'long-term horizons live in tanduna/roadmap.json, not plainRoadmap')
        roadmap = (ROOT / 'ROADMAP.md').read_text(encoding='utf-8')
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('## The plan in plain words', roadmap)
        self.assertLess(roadmap.index('## The plan in plain words'), roadmap.index('## 12-Month Vision'))
        for section in plain['sections']:
            self.assertIn(f"### {section['heading']}", roadmap)
            self.assertIn(section['body'], roadmap)
            if section.get('inReadme'):
                self.assertIn(f"### {section['heading']}", readme, f"README lacks section {section['heading']}")
                self.assertIn(section['body'], readme, f"README section {section['heading']} is out of sync")
        self.assertTrue(all(s.get('inReadme') for s in plain['sections'] if s['heading'].startswith('Next 3')))

    def test_project_images_are_documented(self) -> None:
        assets = ROOT / 'docs' / 'assets' / 'tanduna'
        images = sorted(p.name for p in assets.glob('*.jpg'))
        self.assertIn('cover.jpg', images)
        self.assertGreaterEqual(len(images), 3)
        sizes = [(assets / name).stat().st_size for name in images]
        self.assertTrue(all(size <= 3 * 1024 * 1024 for size in sizes), 'each project image must stay within 3 MiB')
        self.assertLessEqual(sum(sizes), 8 * 1024 * 1024, 'project images must stay within 8 MiB in total')
        doc = (assets / 'IMAGES.md').read_text(encoding='utf-8')
        for name in images:
            self.assertIn(f'`{name}`', doc, f'IMAGES.md does not document {name}')
        self.assertIn('Prompt', doc)
        self.assertIn('Tool', doc)
        self.assertIn('docs/assets/tanduna/cover.jpg', (ROOT / 'README.md').read_text(encoding='utf-8'))

    def test_readme_covers_pitch_status_run_and_tanduna_contribution(self) -> None:
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('tanduna.com', readme)
        self.assertIn('CONTRIBUTING.md', readme)
        self.assertIn('unittest discover -s tests', readme)
        self.assertIn('AGPL-3.0', readme)


if __name__ == '__main__':
    unittest.main()
