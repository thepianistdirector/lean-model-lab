import copy
import unittest
from unittest.mock import patch

from lean_model_lab import school
from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.school_cost import study, verify
from lean_model_lab.school_decision import decide, project
from lean_model_lab.school_exchange import apply, preview, proposal, review


def measured(m, s):
    row = school._run(m, s)
    return dict(row, wall_ns=row['setup_ns'] + row['predict_ns'])


def choose(state, method):
    edit = proposal(state, method)
    return apply(state, edit, preview(state, edit)['approval_digest'])


class DecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(school, '_peak', return_value=1024**2), patch.object(
                school, 'measure', side_effect=measured):
            cls.source = study(school.profile(256), [1, 2, 3, 4, 5])

    def test_human_choice_faces_both_challenges_before_cost(self):
        state = review(self.source)
        state['notes'] = 'private'
        first = decide(self.source, state, 1000)
        self.assertEqual(first['decision'], 'REJECT')
        self.assertIn('pt-02', first['lost'])
        revised = choose(state, 'indexed')
        result = decide(self.source, revised, 1000000)
        self.assertIn('es-21', result['challenge']['lost'])
        self.assertEqual(result['decision'], 'REJECT')
        self.assertIsNone(result['projection'])
        self.assertNotIn('private', str(result))
        self.assertEqual(result['recovery'], proposal(revised, 'full'))
        reference = decide(self.source, choose(revised, 'full'), 1000)
        self.assertEqual(reference['decision'], 'KEEP_REFERENCE')
        self.assertEqual(reference['search_ns'], self.source['total_ns'])
        self.assertIsNone(reference['recovery'])

    def test_never_offer_an_unmeasured_or_over_budget_fallback(self):
        with patch.object(school, '_peak', return_value=None), patch.object(
                school, 'measure', side_effect=measured):
            record = study(school.profile(), [1, 2])
        result = decide(record, review(record), 10)
        self.assertIsNone(result['recovery'])
        self.assertEqual(result['reference'], 'UNKNOWN')
        with patch.object(school, '_peak', return_value=2 * 1024**2), patch.object(
                school, 'measure', side_effect=measured):
            tight = study(school.profile(1), [1, 2])
        result = decide(tight, choose(review(tight), 'full'), 10)
        self.assertEqual(result['decision'], 'STOP')
        self.assertIsNone(result['recovery'])

    def test_review_and_inputs_must_match(self):
        state = review(self.source)
        for batches in [0, True, 1000000001]:
            with self.assertRaises(ContractError):
                decide(self.source, state, batches)
        with self.assertRaises(ContractError):
            decide(self.source, dict(state, study_digest='a'*64), 1000)
        other = study(school.profile(256), [1, 2], 'full')
        result = decide(other, choose(review(other), 'indexed'), 5)
        self.assertEqual(result['decision'], 'UNTESTED')

    def test_total_charge_and_nulls(self):
        self.assertEqual(project(101, [10]*5, 10)['net_saving_ns'], -1)
        self.assertEqual(project(101, [10]*5, 11)['break_even_batches'], 11)
        self.assertIsNone(project(101, [10]*4, 20))
        self.assertIsNone(project(101, [-10, 10, 0, 10, -10], 20))
        self.assertIsNone(project(101, [-1]*5, 20))

    def test_missing_device_or_ambiguous_telemetry_is_invalid_even_when_rehashed(self):
        for mutate in [lambda x: x.pop('machine'), lambda x: x['machine'].update(extra='private'),
                       lambda x: x['trials'][0]['baseline'].update(hidden='note')]:
            record = copy.deepcopy(self.source)
            mutate(record)
            record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
            with self.assertRaises(ContractError):
                verify(record)

    def test_control_candidates_also_bound_reference_fit(self):
        for peak, expected in [(300 * 2**20, 'OUTSIDE_LIMITS'), (None, 'UNKNOWN')]:
            calls = 0
            def sample(method, seed):
                nonlocal calls
                calls += 1
                # The final pair has even seed, so the candidate runs first.
                return dict(measured(method, seed), peak_bytes=peak if calls == 7 else 2**20)
            with patch.object(school, 'measure', side_effect=sample):
                record = study(school.profile(256), [1, 2], 'full')
            decision = decide(record, choose(review(record), 'full'), 1000)
            self.assertEqual(decision['reference'], expected)
            self.assertEqual(decision['decision'], 'STOP' if expected == 'OUTSIDE_LIMITS' else 'UNRESOLVED')
            self.assertIsNone(decide(record, review(record), 10)['recovery'])

    def test_missing_peak_is_unresolved_even_with_a_tight_limit(self):
        with patch.object(school, '_peak', return_value=None), patch.object(
                school, 'measure', side_effect=measured):
            record = study(school.profile(1), [1, 2])
        result = decide(record, choose(review(record), 'full'), 10)
        self.assertEqual(result['decision'], 'UNRESOLVED')
        self.assertIsNone(result['recovery'])
