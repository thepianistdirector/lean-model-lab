import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from lean_model_lab.contracts import ContractError, digest
from lean_model_lab.school import profile
from lean_model_lab.school_cost import study
from lean_model_lab.school_exchange import review, export, preview, apply, restore


class ExchangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = study(profile(), [1, 2])
        cls.state = review(cls.record)
        cls.state['notes'] = 'Private note for the teacher'

    def test_only_selected_data_leaves_the_machine(self):
        raw = export(self.record, self.state, [])
        self.assertEqual(raw, export(self.record, self.state, []))
        with ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual(set(z.namelist()), {'README.md', 'manifest.json', 'profile.json',
                                                  'summary.json', 'proposal.json'})
            content = b''.join(z.read(f) for f in z.namelist())
            for secret in [b'Private note', b'pt-02', b'wall_ns', b'predictions', b'library']:
                self.assertNotIn(secret, content)
            manifest = json.loads(z.read('manifest.json'))
            self.assertEqual(manifest['study_digest'], self.record['digest'])
            self.assertEqual(manifest['revision'], digest(self.state))
        with ZipFile(io.BytesIO(export(self.record, self.state, ['costs', 'regressions']))) as z:
            self.assertIn(b'pt-02', z.read('regressions.json'))
            self.assertIn(b'wall_ns', z.read('costs.json'))
        with self.assertRaises(ContractError):
            export(self.record, self.state, ['notes'])

    def test_preview_binds_method_and_manual_edits(self):
        with ZipFile(io.BytesIO(export(self.record, self.state, []))) as z:
            change = json.loads(z.read('proposal.json'))
        change['candidate'] = 'indexed'
        receipt = preview(self.state, change)
        self.assertEqual(receipt['before'], 'first')
        self.assertEqual(receipt['after'], 'indexed')
        new = apply(self.state, change, receipt['approval_digest'])
        self.assertEqual(new['notes'], self.state['notes'])
        self.assertEqual(self.state['candidate'], 'first')
        self.assertEqual(restore(new, self.state), self.state)
        with self.assertRaisesRegex(ContractError, 'stale'):
            preview(new, change)
        with self.assertRaisesRegex(ContractError, 'stale'):
            preview(dict(self.state, notes='edited'), change)
        with self.assertRaisesRegex(ContractError, 'approval'):
            apply(self.state, dict(change, candidate='full'), receipt['approval_digest'])
        with self.assertRaises(ContractError):
            preview(self.state, dict(change, floor=1))
        with self.assertRaises(ContractError):
            restore(new, dict(self.state, notes='not the parent'))

    def test_cli_does_not_apply_a_proposal_without_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'run.json'
            path = Path(tmp) / 'state.json'
            source.write_text(json.dumps(self.record))
            cmd = [sys.executable, '-m', 'lean_model_lab', 'school']
            subprocess.run(cmd + ['review', '--input', source, '--output', path], check=True, capture_output=True)
            old = path.read_bytes()
            change, dest = Path(tmp) / 'proposal.json', Path(tmp) / 'next.json'
            with ZipFile(io.BytesIO(export(self.record, json.loads(old), []))) as z:
                proposal = json.loads(z.read('proposal.json'))
            proposal['candidate'] = 'indexed'
            change.write_text(json.dumps(proposal))
            args = ['--input', path, '--proposal', change]
            receipt = json.loads(subprocess.check_output(cmd + ['preview', *args]))
            apply_cmd = cmd + ['apply', *args, '--output', dest]
            for approval in [[], ['--approve', '0' * 64]]:
                result = subprocess.run(apply_cmd + approval, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'approval does not match preview', result.stderr)
                self.assertFalse(dest.exists())
                self.assertEqual(path.read_bytes(), old)
            subprocess.run(apply_cmd + ['--approve', receipt['approval_digest']],
                           capture_output=True, check=True)
            self.assertEqual(json.loads(dest.read_bytes())['candidate'], 'indexed')
            self.assertEqual(path.read_bytes(), old)

    def test_export_keeps_completed_count_on_interruption(self):
        from unittest.mock import patch
        from lean_model_lab import school

        def interrupted(method, seed):
            if method == 'indexed' and seed == 3:
                return dict(method=method, error='interrupted', wall_ns=1)
            row = school._run(method, seed)
            return dict(row, wall_ns=row['setup_ns'] + row['predict_ns'])

        with patch.object(school, 'measure', side_effect=interrupted):
            record = study(profile(), [1, 2, 3, 4, 5, 6])
        with ZipFile(io.BytesIO(export(record, review(record), []))) as archive:
            summary = json.loads(archive.read('summary.json'))
        self.assertEqual(summary['indexed']['quality_delta'], {'result': 'INSUFFICIENT', 'pairs': 5})
