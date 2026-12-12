"""Offline acceptance checks for a bilingual routing experiment."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from lean_model_lab.contracts import ContractError
from lean_model_lab import school


def inline_worker(method, seed):
    row = school._run(method, seed)
    return dict(row, wall_ns=row['setup_ns'] + row['predict_ns'] + 1)


class SchoolTests(unittest.TestCase):
    def test_cheaper_shortcut_fails_even_when_the_pool_passes(self):
        plan = school.profile()
        self.assertEqual(school.suggest(plan)['candidate'], 'first')
        result = school.compare(plan, 'first')
        self.assertEqual(result['status'], 'REJECTED')
        a, b = result['baseline'], result['candidate']
        self.assertEqual(a['correct'], 12)
        self.assertEqual(b['correct'], 11)
        self.assertLess(b['comparisons'], a['comparisons'])
        self.assertEqual(b['slices']['pt'], {'correct': 1, 'count': 2})
        self.assertEqual(result['regressions'][0]['id'], 'pt-02')
        self.assertIn('candidate pt: below floor', result['reasons'])
        self.assertEqual(a['work_digest'], b['work_digest'])

    def test_correction_matches_every_reference_answer(self):
        with patch.object(school, 'measure', side_effect=inline_worker), patch.object(
                school, '_peak', return_value=2 * 1024**2):
            result = school.compare(school.profile(256), 'indexed')
        self.assertEqual(result['regressions'], [])
        self.assertEqual(result['candidate']['correct'], 12)
        self.assertEqual(result['status'], 'ELIGIBLE')
        for name in ('baseline', 'candidate'):
            arm = result[name]
            self.assertGreater(arm['wall_ns'], arm['predict_ns'])
            self.assertEqual(len(arm['predictions']), 12)

    def test_fit_requires_measured_memory(self):
        with patch.object(school, 'measure', side_effect=inline_worker), patch.object(
                school, '_peak', return_value=2 * 1024**2):
            result = school.compare(school.profile(1), 'indexed')
        self.assertEqual(result['status'], 'REJECTED')

    def test_missing_linux_peak_cannot_establish_eligibility(self):
        with patch.object(sys, 'platform', 'linux'), patch.object(
                school, 'measure', side_effect=inline_worker):
            for response in ('VmRSS: 100 kB', PermissionError()):
                with self.subTest(response=response), patch.object(
                        Path, 'read_text', side_effect=[response, response]):
                    result = school.compare(school.profile(256), 'indexed')
                    self.assertEqual(result['candidate']['correct'], 12)
                    self.assertEqual(result['status'], 'UNVERIFIED')
                    for arm in ('baseline', 'candidate'):
                        self.assertIsNone(result[arm]['peak_bytes'])

    def test_bad_input_and_missing_work_fail_closed(self):
        for kwargs in (dict(memory_mib=True), dict(floor=101), dict(floor=0), dict(memory_mib=0)):
            with self.assertRaises(ContractError):
                school.profile(**kwargs)
        with self.assertRaises(ContractError):
            school.compare(school.profile(), 'unknown')
        arm = school._run('first', 1)
        arm['predictions'].pop()
        with patch.object(school, 'measure', return_value=arm):
            with self.assertRaisesRegex(ContractError, 'work'):
                school.compare(school.profile(), 'first')

    def test_cli_refusal_is_saved_and_correction_needs_new_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report.json'
            cmd = [sys.executable, '-m', 'lean_model_lab', 'school', 'compare', '--output', str(path)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 3, result.stderr)
            saved = path.read_bytes()
            self.assertEqual(json.loads(saved)['status'], 'REJECTED')
            again = subprocess.run(cmd + ['--candidate', 'indexed'], capture_output=True)
            self.assertEqual(again.returncode, 2)
            self.assertEqual(path.read_bytes(), saved)

    def test_saved_profile_and_floor_reason_are_unambiguous(self):
        plan = school.profile()
        result = school.compare(plan)
        plan['memory_mib'] = 1
        self.assertEqual(result['profile']['memory_mib'], 32)
        self.assertIn('candidate pt: below floor', result['reasons'])

    def test_same_identifier_with_changed_input_breaks_work_identity(self):
        original = school._run('full', 7)
        changed = list(school.REQUESTS)
        uid, _, label = changed[0]
        changed[0] = (uid, 'different input', label)
        with patch.object(school, 'REQUESTS', tuple(changed)):
            with self.assertRaisesRegex(ContractError, 'work changed'):
                school._score(original, school._work(7))
        self.assertEqual(school._run('full', 7)['predictions'], original['predictions'])
