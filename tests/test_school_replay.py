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
