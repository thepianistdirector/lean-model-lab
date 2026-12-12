import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lean_model_lab import school
from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.school_cost import study, verify
from lean_model_lab.school_lab import render


def cli(*args):
    return subprocess.run([sys.executable, '-m', 'lean_model_lab', 'school', *args],
                          capture_output=True, text=True, timeout=30)


class LabTests(unittest.TestCase):
    def test_first_run_and_offline_rebuild_without_changing_review(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'lab'
            result = cli('lab', '--memory-mib', '256', '--batches', '1000', '--output', out)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertEqual(json.loads(result.stdout)['decision'], 'UNRESOLVED')
            study_path = out / 'study.json'
            body = json.loads(study_path.read_bytes())
            self.assertEqual(verify(body)['rejected_trials'], 5)
            self.assertEqual(len(body['trials']), 15)
            saved = (out / 'report.html').read_bytes()
            for term in ('pt-02', 'es-21', '11/12', '1/2', '90%', '256 MiB', 'NULL',
                         '1,000', '15 pairs', 'Worker wall', 'Energy', 'Independent', body['digest']):
                self.assertIn(term.encode(), saved, term)
            self.assertIn(b'from the checkout root', saved)
            self.assertIn(b'--input school-run/study.json --output school-run/replay.json', saved)
            self.assertNotIn(b'<script', saved)
            self.assertNotIn(b'https://', saved)
            self.assertEqual(json.loads((out / 'review.json').read_bytes())['candidate'], 'first')
            with ZipFile(out / 'review.zip') as z:
                self.assertNotIn('costs.json', z.namelist())
                self.assertNotIn('regressions.json', z.namelist())
            before = {f.name: f.read_bytes() for f in out.iterdir()}
            again = cli('lab', '--batches', '1000', '--output', out)
            self.assertEqual(again.returncode, 2)
            self.assertIn('choose a fresh output path', again.stderr)
            self.assertEqual(before, {f.name: f.read_bytes() for f in out.iterdir()})
            target = out / 'copy.html'
            rebuilt = cli('report', '--input', study_path, '--output', target, '--batches', '1000')
            self.assertEqual(rebuilt.returncode, 0, rebuilt.stderr)
            self.assertEqual(target.read_bytes(), saved)

    def test_failures_are_visible_without_rendering_foreign_markup(self):
        def failed(m, s):
            return dict(method=m, wall_ns=1, error='<script>private</script>')
        with patch.object(school, 'measure', side_effect=failed):
            record = study(school.profile(), [1, 2])
        page = render(record, 10)
        self.assertNotIn('pt-02', page)
        self.assertNotIn('private', page)
        self.assertIn('FAILED', page)
        self.assertIn('INSUFFICIENT', page)
        self.assertIn('unavailable', page)
        record['summary']['failed_trials'] = 0
        record['digest'] = digest({k: v for k, v in record.items() if k != 'digest'})
        with self.assertRaises(ContractError):
            render(record, 10)

    def test_do_not_ignore_an_operator_constraint(self):
        for args in [('compare', '--review', 'selected.json'), ('report', '--floor', '93'),
                     ('call', '--memory-mib', '1'), ('lab', '--candidate', 'first')]:
            result = cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertIn('unsupported', result.stderr)

    def test_report_names_concurrent_blockers_at_both_lifetimes(self):
        def worker(method, seed):
            if method == 'indexed' and seed == 1:
                return dict(method=method, error='unavailable', wall_ns=1)
            row = school._run(method, seed)
            return dict(row, peak_bytes=None, wall_ns=row['setup_ns'] + row['predict_ns'])

        with patch.object(school, 'measure', side_effect=worker):
            record = study(school.profile(), [1, 2], 'postings')
        for batches in (10, 1000):
            block = render(record, batches).split('postings · UNRESOLVED')[1].split('</section>')[0]
            for term in ('NOT_FRESH', 'A trial failed', 'Reference fit is unknown',
                         'Candidate peak memory is missing', 'No supported cost projection'):
                self.assertIn(term, block)
