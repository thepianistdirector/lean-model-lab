"""Version 1 adversarial mutations of real, deterministic development ledgers."""
import copy
import unittest

from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.training import make_training_recipe, run_training
from lean_model_lab.training_evidence import audit_pair, audit_run


class TrainingDefectsV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recipe = make_training_recipe()
        recipe['budget'].update(max_steps=3, eval_interval=2)
        cls.good = run_training(recipe)
        cls.other = run_training(dict(recipe, optimizer={'name': 'sgd', 'learning_rate': .02}))

    def test_valid_unmodified_pair(self):
        original = copy.deepcopy(self.good)
        self.assertEqual(audit_pair(self.good, self.other)['status'], 'VERIFIED')
        self.assertEqual(original, self.good)
        with self.assertRaises(TypeError):
            audit_run(self.good, min_steps=0)

    def test_defects_v1(self):
        cases = [
            ('zero optimizer steps', lambda r: r['steps'].clear()),
            ('zero held-out', lambda r: r['evaluations'].clear()),
            ('step sequence', lambda r: r['steps'].pop(1)),
            ('step sequence', lambda r: r['steps'][1].update(step=1)),
            ('evaluation schedule', lambda r: r['evaluations'].pop(1)),
            ('eval_ns', lambda r: r['evaluations'][0].pop('eval_ns')),
            ('eval_ns', lambda r: r['evaluations'][1].update(eval_ns=0)),
            ('eval_ns', lambda r: r['accounting'].update(eval_ns=0)),
            ('total_ns', lambda r: r['accounting'].update(total_ns=r['accounting']['train_ns'])),
            ('non-finite', lambda r: r['steps'][0].update(finite=False)),
            ('non-finite', lambda r: r['steps'][1].update(train_loss=float('nan'))),
            ('non-finite', lambda r: r['evaluations'][1].update(validation_loss=float('inf'))),
            ('non-finite', lambda r: r['evaluations'][0].update(finite=1)),
            ('tokens', lambda r: r['steps'][1].update(tokens=0)),
            ('tokens_trained', lambda r: r['accounting'].update(tokens_trained=4)),
            ('validation_examples', lambda r: r['accounting'].update(validation_examples=1)),
            ('curve_digest', lambda r: r['steps'][1].update(train_loss=.01)),
            ('final_validation_loss', lambda r: r.update(final_validation_loss=.01)),
            ('recipe_digest', lambda r: r['recipe'].update(seed=0)),
            ('weights_digest', lambda r: r.update(weights_digest=None)),
            ('status', lambda r: r.update(status='FAILED')),
            ('schema', lambda r: r.update(schema_version=True)),
            ('step sequence', lambda r: r['steps'].__setitem__(0, None)),
        ]
        for reason, mutate in cases:
            with self.subTest(reason=reason):
                run = copy.deepcopy(self.good)
                mutate(run)
                with self.assertRaisesRegex(ContractError, reason):
                    audit_run(run)

    def test_rehashed_leakage_and_overrun(self):
        for key, patch, reason in [
                ('data', {'validation': {'start': 0, 'end': 32}}, 'overlap'),
                ('data', {'validation': {'start': 1700, 'end': 1710},
                          'corpus': self.good['recipe']['data']['corpus'][:1700] +
                          self.good['recipe']['data']['corpus'][:10]}, 'leaks'),
                ('budget', {'max_wall_seconds': 1e-9}, 'wall')]:
            run = copy.deepcopy(self.good)
            run['recipe'][key].update(patch)
            run['recipe_digest'] = digest(run['recipe'])
            with self.assertRaisesRegex(ContractError, reason):
                audit_run(run)

    def test_paired_sampling_cannot_mix_with_legacy_or_changed_batches(self):
        a, b = copy.deepcopy(self.good), copy.deepcopy(self.other)
        for item in (a, b):
            item.update(sampler='paired-v1', batch_digest='0' * 64)
        with self.assertRaisesRegex(ContractError, 'elapsed_ns'):
            audit_run(a)
        for item in (a, b):
            for i, event in enumerate(item['evaluations'], 1):
                event['elapsed_ns'] = item['accounting']['total_ns'] * i // 3
        audit_pair(a, b)
        with self.assertRaisesRegex(ContractError, 'sampler'):
            audit_pair(a, self.other)
        b['batch_digest'] = '1' * 64
        with self.assertRaisesRegex(ContractError, 'batches'):
            audit_pair(a, b)

    def test_two_individually_valid_runs_can_be_unmatched(self):
        for k, change, why in [('budget', {'batch_size': 4}, 'budget'),
                               ('budget', {'eval_interval': 1}, 'budget'),
                               ('budget', {'max_wall_seconds': 59}, 'budget'),
                               ('data', {'train': {'start': 1, 'end': 1676}}, 'data')]:
            recipe = copy.deepcopy(self.other['recipe'])
            recipe[k].update(change)
            with self.assertRaisesRegex(ContractError, why):
                audit_pair(self.good, run_training(recipe))
        with self.assertRaisesRegex(ContractError, 'seed'):
            audit_pair(self.good, run_training(dict(self.other['recipe'], seed=11)))
