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
        self.assertEqual(record['version'], 'school-study-v3')
        legacy = dict(record, version='school-study-v2')
        legacy['digest'] = digest({k: v for k, v in legacy.items() if k != 'digest'})
        self.assertEqual(verify(legacy), verify(record))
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

    def test_design_examples_cannot_authorize_replay(self):
        from lean_model_lab.school_decision import decide
        from lean_model_lab.school_exchange import review
        record = study(school.profile(256), [1, 2], 'postings')
        outcome = decide(record, dict(review(record), candidate='postings'), 1000)
        self.assertEqual(outcome['challenge']['status'], 'NOT_FRESH')
        self.assertEqual(outcome['decision'], 'UNRESOLVED')
        self.assertIsNone(outcome['projection'])
        result = replay(record)
        self.assertEqual(result['new_workload']['status'], 'NOT_FRESH')

    def test_replay_exit_preserves_development_warning(self):
        from pathlib import Path
        import json
        import subprocess
        import sys
        import tempfile
        record = study(school.profile(256), [1, 2], 'postings')
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp) / 'input.json', Path(tmp) / 'output.json'
            old.write_text(json.dumps(record))
            proc = subprocess.run([sys.executable, '-m', 'lean_model_lab', 'school', 'replay',
                                   '--input', old, '--output', new], capture_output=True)
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)['new_workload'], 'NOT_FRESH')
            self.assertEqual(json.loads(new.read_bytes())['new_workload']['status'], 'NOT_FRESH')

    def test_development_examples_do_not_hide_failed_or_unmeasured_trials(self):
        from unittest.mock import patch
        from lean_model_lab.school_decision import decide
        from lean_model_lab.school_exchange import review

        def worker(method, seed):
            if method == 'first' and seed == 1:
                return dict(method=method, error='interrupted', wall_ns=1)
            row = school._run(method, seed)
            return dict(row, peak_bytes=None, wall_ns=row['setup_ns'] + row['predict_ns'])

        with patch.object(school, 'measure', side_effect=worker):
            record = study(school.profile(), [1, 2], 'postings')
        result = decide(record, dict(review(record), candidate='postings'), 1000)
        self.assertEqual(result['decision'], 'UNRESOLVED')
        self.assertIsNone(result['projection'])
        self.assertIsNone(result['recovery'])
        self.assertEqual(set(result['issues']), {'NOT_FRESH', 'FAILED_TRIAL',
                                                'REFERENCE_UNKNOWN', 'CANDIDATE_PEAK_UNKNOWN'})

    def test_early_postings_study_and_wrong_version(self):
        import json
        from pathlib import Path
        # Producer 001bac6, postings, seeds 1 and 2. Synthetic clock and
        # peaks match the v1 fixture. The early v2 floor labels lack arm names.
        path = Path(__file__).parent / 'fixtures' / 'school-study-v2.json'
        old = json.loads(path.read_text())
        self.assertEqual(old['version'], 'school-study-v2')
        self.assertIn('pt: below floor', old['trials'][0]['reasons'])
        self.assertEqual(verify(old), old['summary'])
        old['version'] = 'school-study-v1'
        old['digest'] = digest({k: v for k, v in old.items() if k != 'digest'})
        with self.assertRaisesRegex(ContractError, 'study version'):
            verify(old)

    def test_postings_needs_its_own_review_and_proposal(self):
        from pathlib import Path
        from lean_model_lab.school_decision import decide
        from lean_model_lab.school_exchange import apply, preview, proposal, review

        import json
        fixtures = Path(__file__).parent / 'fixtures'
        previous = review(json.loads((fixtures / 'school-study-v1.json').read_text()))
        record = json.loads((fixtures / 'school-study-v2.json').read_text())
        fresh = review(record)
        with self.assertRaisesRegex(ContractError, 'another study'):
            decide(record, previous, 1000)
        with self.assertRaisesRegex(ContractError, 'stale'):
            preview(fresh, proposal(previous, 'postings'))
        change = proposal(fresh, 'postings')
        updated = apply(fresh, change, preview(fresh, change)['approval_digest'])
        self.assertEqual(decide(record, updated, 1000)['decision'], 'UNRESOLVED')
        guide = (Path(__file__).parents[1] / 'docs/SCHOOL-CPU.md').read_text()
        steps = guide.split('## Try a different index')[1]
        for op in ('review', 'export', 'preview', 'apply', 'decide'):
            self.assertIn('school ' + op + ' ', steps)
        self.assertIn('school decide --input "$postings_dir/all.json" --review "$postings_dir/chosen.json"', steps)
