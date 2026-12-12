import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from lean_model_lab.contracts import ContractError
from lean_model_lab.school import profile
from lean_model_lab.school_cost import study
from lean_model_lab.school_replay import replay, challenge, assess_portability


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = study(profile(256), [1, 2])

    def test_corrupt_input_rejected_before_workers_start(self):
        bad = copy.deepcopy(self.record)
        bad['plan']['seeds'].reverse()
        with patch('lean_model_lab.school.measure') as worker:
            with self.assertRaises(ContractError):
                replay(bad)
            worker.assert_not_called()

    def test_good_replay_does_not_imply_generalization(self):
        result = replay(self.record)
        self.assertEqual(result['predictions'], 'AGREES')
        self.assertFalse(result['independence_verified'])
        self.assertEqual(result['new_workload']['status'], 'COUNTEREXAMPLE')
        self.assertNotEqual(result['new_workload']['digest'], self.record['plan']['profile']['fixture_digest'])
        self.assertEqual(len(result['rerun']['trials']), 4)
        self.assertEqual(result['original'], self.record['digest'])

    def test_missing_measurements_and_actual_failure_differ(self):
        self.assertEqual(assess_portability('ELIGIBLE', 'FAILED'), 'COULD_NOT_RUN')
        self.assertEqual(assess_portability('ELIGIBLE', 'UNVERIFIED'), 'UNVERIFIED')
        self.assertEqual(assess_portability('ELIGIBLE', 'REJECTED'), 'DISAGREES')
        self.assertEqual(assess_portability('REJECTED', 'REJECTED'), 'NO_ORIGINAL_FIT')
        self.assertEqual(assess_portability('ELIGIBLE', 'ELIGIBLE'), 'AGREES')

    def test_fresh_examples_include_a_negative_control(self):
        self.assertEqual(challenge('full')['status'], 'NO_COUNTEREXAMPLE')
        result = challenge('indexed')
        self.assertEqual(result['examples'][0]['candidate'], 'meals')
        self.assertEqual(result['examples'][0]['expected'], 'aid')
        self.assertEqual(result['examples'][0]['baseline'], 'aid')

    def test_cli_retains_disagreement_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp) / 'original.json', Path(tmp) / 'new.json'
            old.write_text(json.dumps(self.record))
            cmd = [sys.executable, '-m', 'lean_model_lab', 'school', 'replay',
                   '--input', old, '--output', new]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 3)
            before = new.read_bytes()
            self.assertEqual(json.loads(before)['new_workload']['status'], 'COUNTEREXAMPLE')
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            self.assertEqual(before, new.read_bytes())

    def test_changed_work_digest_refused_before_launch_even_if_rehashed(self):
        from lean_model_lab.contracts import digest
        value = copy.deepcopy(self.record)
        value['trials'][0]['baseline']['work_digest'] = 'a' * 64
        value['digest'] = digest({k: v for k, v in value.items() if k != 'digest'})
        with patch('lean_model_lab.school.measure') as worker, self.assertRaises(ContractError):
            replay(value)
        worker.assert_not_called()

    def test_local_disagreement_survives_a_failed_second_worker(self):
        from lean_model_lab import school
        original = school._run
        def changed(method, seed):
            row = original(method, seed)
            if method == 'full':
                row['predictions'][0]['label'] = 'other'
            return row
        def blocked(method, seed):
            if method != 'full':
                return dict(method=method, error='blocked', wall_ns=1)
            row = changed(method, seed)
            return dict(row, wall_ns=row['setup_ns'] + row['predict_ns'])
        with patch.object(school, '_run', changed), patch.object(school, 'measure', blocked):
            result = replay(self.record)
        self.assertEqual(result['predictions'], 'DISAGREES')
        self.assertEqual(result['checks'][0]['predictions'], 'DISAGREES')
        self.assertEqual(result['checks'][0]['fit'], 'COULD_NOT_RUN')
        self.assertEqual(result['rerun']['summary']['failed_trials'], 4)
        self.assertTrue(result['reconstruction_mismatches'])
        # A worker disagreement also survives when local reconstruction agrees.
        with patch.object(school, 'measure', blocked):
            workers = replay(self.record)
        self.assertFalse(workers['reconstruction_mismatches'])
        self.assertEqual(workers['checks'][0]['predictions'], 'DISAGREES')

    def test_impossible_comparison_count_stops_before_replay(self):
        from lean_model_lab.contracts import digest
        bad = copy.deepcopy(self.record)
        arm = bad['trials'][0]['baseline']
        item = next(p for p in arm['predictions'] if p['id'].startswith('es'))
        self.assertEqual(item['comparisons'], 10)
        item['comparisons'] = 1
        arm['comparisons'] -= 9
        bad['digest'] = digest({k: v for k, v in bad.items() if k != 'digest'})
        with patch('lean_model_lab.school.measure') as worker:
            with self.assertRaisesRegex(ContractError, 'comparison'):
                replay(bad)
            worker.assert_not_called()

    def test_every_full_scan_must_fit_on_both_machines(self):
        import argparse
        from contextlib import redirect_stdout
        from io import StringIO
        from lean_model_lab import school, school_cli

        def sample(peak):
            peaks = iter([peak] + [1024] * 7)

            def worker(method, seed):
                row = school._run(method, seed)
                return dict(row, peak_bytes=next(peaks), wall_ns=row['setup_ns'] + row['predict_ns'])

            with patch.object(school, 'measure', side_effect=worker):
                return study(profile(32), [1, 2], 'full')

        parser = argparse.ArgumentParser()
        school_cli.configure(parser)
        good = sample(1024)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'source.json'
            for peak, status in [(None, 'UNKNOWN'), (33 * 1024**2, 'OUTSIDE_LIMITS'), (1024, 'FITS')]:
                # Only the full scan paired with the rejected shortcut changes.
                other = sample(peak)
                for side in ('original', 'rerun'):
                    with self.subTest(status=status, side=side):
                        before, after = (other, good) if side == 'original' else (good, other)
                        src.write_text(json.dumps(before))
                        dst = Path(tmp) / (side + status + '.json')
                        args = parser.parse_args(['replay', '--input', str(src), '--output', str(dst)])
                        with patch('lean_model_lab.school_replay.study', return_value=after), \
                                redirect_stdout(StringIO()) as out:
                            code = school_cli.execute(args)
                        self.assertEqual(code, 0 if status == 'FITS' else 3)
                        saved = json.loads(dst.read_text())
                        self.assertEqual(saved['reference_fit'][side], status)
                        self.assertEqual(saved['predictions'], 'AGREES')
                        self.assertEqual(json.loads(out.getvalue())['reference_fit'], saved['reference_fit'])
