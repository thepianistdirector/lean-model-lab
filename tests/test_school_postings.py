"""Try to break the all-word alternative before checking its ledger."""
import copy
from itertools import product
import unittest

from lean_model_lab import school
from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.school_cost import study, verify
from lean_model_lab.school_replay import challenge, replay
from lean_model_lab.school_operations import call


class PostingsTests(unittest.TestCase):
    def test_stable_ties_unseen_and_empty_queries_across_languages(self):
        baseline, proposed = school._router('full'), school._router('postings')
        for lang in school.LANGUAGES:
            vocab = ['unknown'] + [w for l, s, _ in school.REFERENCES if l == lang for w in s.split()]
            for args in [(), *product(vocab, repeat=2)]:
                query = ' '.join(args)
                self.assertEqual(baseline(lang, query)[0], proposed(lang, query)[0], (lang, args))
        self.assertEqual(challenge('indexed')['lost'], ['es-21'])
        self.assertEqual(challenge('postings')['lost'], [])
        self.assertEqual(call('quality.challenge', {'candidate': 'postings'}), challenge('postings'))

    def test_count_scored_references_and_keep_both_prior_attempts_in_replay(self):
        record = study(school.profile(256), [1, 2], 'postings')
        self.assertEqual(record['version'], 'school-study-v2')
        self.assertEqual(record['plan']['methods'], ['first', 'indexed', 'postings'])
        self.assertEqual(len(record['trials']), 6)
        self.assertEqual(verify(record)['attempt_ns'], sum(r['total_ns'] for r in record['trials']))
        for r in record['trials'][-2:]:
            self.assertEqual(r['candidate']['correct'], r['baseline']['correct'])
            self.assertLess(r['candidate']['comparisons'], r['baseline']['comparisons'])
        report = replay(record)
        self.assertEqual(len(report['checks']), 6)
        self.assertEqual(report['new_workload']['method'], 'postings')
        self.assertEqual(report['new_workload']['lost'], [])
        self.assertFalse(report['independence_verified'])

    def test_version_cannot_erase_preceding_arm(self):
        source = study(school.profile(), [3, 4], 'postings')
        for mutate in [lambda r: r['plan']['methods'].pop(1),
                       lambda r: r.update(version='school-study-v1')]:
            record = copy.deepcopy(source)
            mutate(record)
            record['plan_digest'] = digest(record['plan'])
            record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
            with self.assertRaises(ContractError):
                verify(record)
