import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from lean_model_lab import school
from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.school_cost import study, verify, interval, crossover


class AccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = study(school.profile(256), [1, 2, 3, 4, 5], 'indexed')

    def test_all_search_costs_and_null_quality_are_visible(self):
        report = self.record
        self.assertEqual(verify(report), report['summary'])
        total = sum(r['total_ns'] for r in report['trials'])
        self.assertEqual(len(report['trials']), 10)
        summary = report['summary']
        self.assertEqual(summary['attempt_ns'], total)
        self.assertGreaterEqual(report['total_ns'], total)
        self.assertEqual(summary['rejected_trials'], 5)
        self.assertEqual(summary['arms']['indexed']['quality_delta']['interval'], [0, 0])
        self.assertEqual(summary['arms']['indexed']['quality_delta']['result'], 'NULL')
        self.assertEqual(summary['arms']['first']['quality_delta']['result'], 'REGRESSION')
        self.assertIsNone(summary['arms']['first']['projected_break_even_batches'])
        self.assertFalse(summary['independent_replication'])

    def test_edited_trial_cannot_disappear_or_change_cost(self):
        for mutate in [lambda r: r['trials'].pop(0),
                       lambda r: r['trials'][0]['candidate'].update(wall_ns=0),
                       lambda r: r['trials'][1]['candidate']['predictions'].pop(1),
                       lambda r: r['trials'][0].update(status='ELIGIBLE'),
                       lambda r: r['summary'].update(attempt_ns=1)]:
            value = copy.deepcopy(self.record)
            mutate(value)
            value['digest'] = digest({k: v for k, v in value.items() if k != 'digest'})
            with self.assertRaises(ContractError):
                verify(value)

    def test_no_cost_claim_with_missing_arms(self):
        with patch.object(school, 'measure', side_effect=lambda m, s: dict(method=m, error='fake', wall_ns=2)):
            record = study(school.profile(), [3, 4], 'indexed')
        self.assertEqual(record['summary']['failed_trials'], 4)
        self.assertEqual(len(record['trials']), 4)
        self.assertEqual(record['summary']['arms']['indexed']['quality_delta']['result'], 'INSUFFICIENT')
        self.assertIsNone(record['summary']['arms']['indexed']['projected_break_even_batches'])
        verify(json.loads(json.dumps(record, sort_keys=True)))

    def test_refuse_ambiguous_plan(self):
        for seeds in ([1, 1], [], [True, 1], [0] * 21):
            with self.assertRaises(ContractError):
                study(school.profile(), seeds, 'indexed')
        with self.assertRaises(ContractError):
            study(school.profile(), [1, 2], 'first')

    def test_uncertainty_and_cost_projection(self):
        self.assertEqual(interval([0] * 4)['result'], 'INSUFFICIENT')
        self.assertEqual(interval([0] * 5)['result'], 'NULL')
        self.assertEqual(interval([1, 2, 3, 4, 5]), interval([1, 2, 3, 4, 5]))
        self.assertEqual(crossover(101, 10), 11)
        self.assertIsNone(crossover(101, 0))
        self.assertIsNone(crossover(101, -1))

    def test_identity_control_measures_noise_without_projecting_adoption(self):
        from lean_model_lab.school_cost import _summary
        record = study(school.profile(256), [1, 2, 3, 4, 5], 'full')
        for row in record['trials']:
            if row['candidate']['method'] == 'full':
                row['status'] = 'ELIGIBLE'
                row['candidate'].update(predict_ns=10, wall_ns=50)
                row['baseline'].update(predict_ns=20, wall_ns=60)
        control = _summary(record['plan'], record['trials'])['arms']['full']
        self.assertEqual(control['worker_wall_delta_ns']['interval'], [-10, -10])
        self.assertIsNone(control['projected_break_even_batches'])

    def test_seed_and_telemetry_cannot_be_hidden(self):
        trial = self.record['trials'][0]
        for name in ['baseline', 'candidate']:
            self.assertTrue({'setup_ns', 'wall_ns', 'peak_bytes', 'evaluate_ns'} <= trial[name].keys())
        self.assertEqual(trial['energy'], 'UNAVAILABLE')
        for key in ['seed', 'evaluate_ns']:
            record = copy.deepcopy(self.record)
            if key == 'seed':
                record['trials'][0]['seed'] += 1
            else:
                del record['trials'][0]['candidate'][key]
            record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
            with self.assertRaises(ContractError):
                verify(record)

    def test_ties_with_one_missing_arm_do_not_establish_a_winner(self):
        original = school.measure
        def interrupted(method, seed):
            if method == 'indexed' and seed == 3:
                return dict(method=method, error='interrupted', wall_ns=1)
            return original(method, seed)
        with patch.object(school, 'measure', side_effect=interrupted):
            report = study(school.profile(256), [1, 2, 3, 4, 5, 6])
        arm = verify(report)['arms']['indexed']
        self.assertEqual(arm['failed_seeds'], [3])
        self.assertEqual(arm['quality_delta']['result'], 'INSUFFICIENT')
        self.assertIsNone(arm['projected_break_even_batches'])
        for metric in ('quality_delta', 'worker_wall_delta_ns'):
            self.assertEqual(arm[metric], {'result': 'INSUFFICIENT', 'pairs': 5})
        # Old interrupted reports discarded the count but retained the trials.
        report['version'] = 'school-study-v1'
        for metric in ('quality_delta', 'worker_wall_delta_ns'):
            report['summary']['arms']['indexed'][metric]['pairs'] = 0
        report['digest'] = digest({k: v for k, v in report.items() if k != 'digest'})
        self.assertEqual(verify(report)['arms']['indexed']['quality_delta']['pairs'], 5)

    def test_legacy_control_projection_is_verified_but_never_recommended(self):
        times = iter([20, 10] * 10)

        def measured(method, seed):
            row = school._run(method, seed)
            # The second full scan on odd seeds takes 10 ns less.
            ns = next(times)
            return dict(row, peak_bytes=1024, predict_ns=ns, wall_ns=row['setup_ns'] + ns)

        with patch.object(school, 'measure', side_effect=measured):
            old = study(school.profile(), [1, 3, 5, 7, 9], 'full')
        full = old['summary']['arms']['full']
        key = 'projected_break_even_batches'
        full[key] = crossover(old['summary']['attempt_ns'], 10)
        old['digest'] = digest({k: v for k, v in old.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'summary'):
            verify(old)
        old['version'] = 'school-study-v1'
        old['digest'] = digest({k: v for k, v in old.items() if k != 'digest'})
        saved = copy.deepcopy(old)
        self.assertIsNone(verify(old)['arms']['full'][key])
        self.assertEqual(old, saved)
        full[key] += 1
        old['digest'] = digest({k: v for k, v in old.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'summary'):
            verify(old)

    def test_legacy_reasons_cannot_be_substituted_in_new_records(self):
        record = copy.deepcopy(self.record)
        row = record['trials'][0]
        row['reasons'] = [r.removeprefix('candidate ') for r in row['reasons']]
        record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'trial verdict'):
            verify(record)
        record['version'] = 'school-study-v1'
        record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
        verify(record)

    def test_a_full_scan_cannot_claim_one_comparison(self):
        record = copy.deepcopy(self.record)
        arm = record['trials'][0]['baseline']
        item = next(p for p in arm['predictions'] if p['id'].startswith('es'))
        arm['comparisons'] -= item['comparisons'] - 1
        item['comparisons'] = 1
        record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'comparison'):
            verify(record)

    def test_early_two_method_study_and_wrong_version(self):
        # Produced by c9cb74b3, full control, odd seeds 1..9. Synthetic 100 ns
        # clock ticks, 1 MiB peaks, 200 ns workers, 100/50 ns predictions.
        path = Path(__file__).parent / 'fixtures' / 'school-study-v1.json'
        old = json.loads(path.read_text())
        self.assertEqual(old['version'], 'school-study-v1')
        self.assertIn('pt: below floor', old['trials'][0]['reasons'])
        field = 'projected_break_even_batches'
        self.assertGreater(old['summary']['arms']['full'][field], 0)
        self.assertIsNone(verify(old)['arms']['full'][field])
        old['version'] = 'school-study-v2'
        old['digest'] = digest({k: v for k, v in old.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'study version'):
            verify(old)

    def test_exploratory_cost_uses_trial_time(self):
        from lean_model_lab.school_cost import _summary
        rows = copy.deepcopy(self.record['trials'])
        for row in rows:
            row['total_ns'] = 10_000_000
            row['baseline']['predict_ns'] = 2_000_000
            row['candidate']['predict_ns'] = 1_000_000
            if row['candidate']['method'] == 'indexed':
                row['status'] = 'ELIGIBLE'
        result = _summary(self.record['plan'], rows)['arms']['indexed']
        self.assertEqual(result['projected_break_even_batches'], 100)
        guide = (Path(__file__).parents[1] / 'docs/SCHOOL-CPU.md').read_text()
        line = next(s for s in guide.splitlines() if 'break-even count' in s)
        self.assertIn('`attempt_ns`', line)
        self.assertIn('100 batches', line)
        self.assertNotIn('complete experiment', line)
