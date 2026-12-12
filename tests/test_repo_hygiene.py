"""Repository hygiene checks for license header and review model allowlist."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RepoHygieneTests(unittest.TestCase):
    def test_license_is_agpl3_without_leading_whitespace(self) -> None:
        text = (ROOT / 'LICENSE').read_text(encoding='utf-8')
        self.assertTrue(
            text.startswith('GNU AFFERO GENERAL PUBLIC LICENSE\n'),
            'LICENSE must start immediately with GNU AFFERO GENERAL PUBLIC LICENSE (no leading whitespace)',
        )
        self.assertIn('Version 3, 19 November 2007', text)
        self.assertIn('Free Software Foundation, Inc.', text)

    def test_review_models_allowlist_maps_current_families(self) -> None:
        allowlist_path = ROOT / '.github' / 'review-models.json'
        self.assertTrue(allowlist_path.is_file(), 'Missing .github/review-models.json')
        data = json.loads(allowlist_path.read_text(encoding='utf-8'))
        models = data.get('models')
        self.assertIsInstance(models, dict, '.github/review-models.json must contain a "models" object')
        self.assertEqual(models.get('claude-opus-5-5'), 'anthropic')
        self.assertEqual(models.get('gpt-6.3-astra'), 'openai')
        self.assertEqual({k for k, v in models.items() if v == 'openai'}, {'gpt-6.3-astra'})
        for legacy in ('gpt-6.2-astra', 'gpt', 'gpt-6.3', 'GPT-6.3-Astra'):
            with self.subTest(model=legacy):
                self.assertNotIn(legacy, models)
        # Cross-family consumers compare these exact family values.
        self.assertNotEqual(models['gpt-6.3-astra'], models['claude-opus-5-5'])
        for suffix in ('', '-high', '-medium'):
            self.assertEqual(models['gemini-4-neon' + suffix], 'google')


if __name__ == '__main__':
    unittest.main()
