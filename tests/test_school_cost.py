import copy
import json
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
