"""Paired CPU experiments must keep losses, missing work and failures visible."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.training import make_training_recipe
from lean_model_lab.training_ablation import compare, summarize


class AblationTests(unittest.TestCase):
    def setUp(self):
        self.a = make_training_recipe()
        self.a['budget'].update(max_steps=3, eval_interval=2)
        self.b = copy.deepcopy(self.a)
        self.b['optimizer'] = {'name': 'sgd', 'learning_rate': .02}

    def test_no_unmatched_launch(self):
        for field, change in [('budget', {'max_steps': 2}), ('budget', {'batch_size': 2}),
                              ('budget', {'max_wall_seconds': 5}), ('budget', {'eval_interval': 1}),
                              ('model', {'context': 2}), ('data', {'train': {'start': 1, 'end': 1300}})]:
            b = copy.deepcopy(self.b)
            b[field].update(change)
            with self.subTest(change=change), patch('subprocess.run') as launch:
                with self.assertRaises(ContractError):
                    compare(self.a, b, [1, 2], 2)
                launch.assert_not_called()
        for seeds in ([], [True, 2], [1, 1], [-1, 2], [1], list(range(65))):
            with self.assertRaises(ContractError):
                compare(self.a, self.b, seeds, 2)
        for target in (-1, float('inf'), float('nan'), True):
            with self.assertRaises(ContractError):
                compare(self.a, self.b, [1, 2], target)

    def test_matched_actual_seeds_regressions_and_costs(self):
        result = compare(self.a, self.b, [7, 3], 0)
        self.assertEqual(result['plan_digest'], digest(result['plan']))
        self.assertEqual([p['seed'] for p in result['pairs']], [7, 3])
        self.assertEqual(result['summary']['losses'], 2)
        self.assertEqual(result['summary']['interval'], 'INSUFFICIENT')
        for pair in result['pairs']:
            self.assertGreater(pair['delta_loss'], 0)
            for arm in ('baseline', 'candidate'):
                item = pair[arm]
                run = item['run']
                self.assertEqual(run['recipe']['seed'], pair['seed'])
                self.assertEqual(run['recipe_digest'], digest(run['recipe']))
                self.assertEqual(run['accounting']['tokens_trained'], 24)
                self.assertEqual(item['time_to_target_ns'], 'NOT_REACHED')
                self.assertGreater(item['wall_ns'], run['accounting']['total_ns'])
                self.assertIn('peak_rss_bytes', item)
                self.assertEqual([e['step'] for e in run['evaluations']], [0, 2, 3])
        self.assertNotEqual(self.a['seed'], 7)

    def test_width_change_shares_batches_and_records_target(self):
        b = copy.deepcopy(self.a)
        b['model']['hidden'] += 1
        r = compare(self.a, b, [1, 2], 9)
        for pair in r['pairs']:
            x, y = (pair[k] for k in ('baseline', 'candidate'))
            self.assertEqual(x['run']['batch_digest'], y['run']['batch_digest'])
            for arm in (x, y):
                self.assertGreater(arm['time_to_target_ns'], 0)
                self.assertLessEqual(arm['time_to_target_ns'], arm['wall_ns'])

    def test_failed_and_expired_arms_stay_in_output(self):
        for recipe in (self.a, self.b):
            recipe['budget']['max_wall_seconds'] = 1e-9
        r = compare(self.a, self.b, [1, 2], 2)
        self.assertEqual(r['summary']['failed_seeds'], [1, 2])
        self.assertTrue(all(p['delta_loss'] is None for p in r['pairs']))
        self.assertEqual(r['pairs'][0]['baseline']['run']['status'], 'BUDGET_EXHAUSTED')
        with patch('subprocess.run', side_effect=OSError('fixture')):
            r = compare(self.a, self.b, [1, 2], 2)
        self.assertEqual(len(r['pairs']), 2)
        self.assertEqual(r['pairs'][1]['candidate']['status'], 'FAILED')

    def test_missing_work_and_nonconvergence_cannot_win(self):
        from lean_model_lab.training_ablation import _measure

        def defect(recipe, target):
            item = _measure(recipe, target)
            if recipe['seed'] == 2:
                item['status'] = 'NONCONVERGENT'
            else:
                item['run']['evaluations'].pop(0)
            return item

        with patch('lean_model_lab.training_ablation._measure', side_effect=defect):
            result = compare(self.a, self.b, [1, 2], 1)
        self.assertEqual(result['summary']['failed_seeds'], [1, 2])
        self.assertIsNone(result['summary']['mean_delta'])
        self.assertEqual(result['pairs'][1]['candidate']['status'], 'NONCONVERGENT')

    def test_paired_bootstrap_and_signs(self):
        rows = [dict(seed=i, delta_loss=x) for i, x in enumerate([1, 2, -3, 1, 0])]
        s = summarize(rows)
        self.assertEqual((s['wins'], s['losses'], s['ties']), (1, 3, 1))
        self.assertEqual(s, summarize(rows))
        self.assertLess(s['interval'][0], s['mean_delta'])
        self.assertGreater(s['interval'][1], s['mean_delta'])
        self.assertEqual(summarize(rows + [dict(seed=5, delta_loss=None)])['interval'], 'INSUFFICIENT')

    def test_cli_no_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'pairs.json'
            cmd = [sys.executable, '-m', 'lean_model_lab', 'train', 'compare',
                   '--seeds', '1,2', '--output', str(path)]
            first = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(len(json.loads(first.stdout)['pairs']), 2)
            before = path.read_bytes()
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(path.read_bytes(), before)
