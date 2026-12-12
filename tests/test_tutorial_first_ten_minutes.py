"""Replay only the tutorial's explicit model-free commands, without a shell or network."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://github.com/thepianistdirector/lean-model-lab.git'


class TutorialTest(unittest.TestCase):
    def test_first_run(self):
        started = time.monotonic()
        doc = (ROOT / 'docs/tutorials/first-ten-minutes.md').read_text()
        commands = [shlex.split(line[2:]) for block in re.findall(r'^```sh\n(.*?)^```', doc, re.M | re.S)
                    for line in block.splitlines() if line.startswith('$ ')]
        self.assertEqual(commands[:2], [['git', 'clone', URL], ['cd', 'lean-model-lab']])
        self.assertEqual([cmd[4:6] for cmd in commands[2:]],
                         [['doctor', '--json'], ['research', 'catalog'], ['research', 'propose'],
                          ['research', 'validate'], ['trace', 'validate'], ['train', 'create-recipe'],
                          ['train', 'run']])
        with tempfile.TemporaryDirectory() as folder:
            # Substitute a local copy for the network clone, then execute every CLI line.
            workspace = Path(folder) / commands[1][1]
            for name in ('src', 'workloads'):
                shutil.copytree(ROOT / name, workspace / name, ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copyfile(ROOT / 'WORKSPACE.json', workspace / 'WORKSPACE.json')
            results = []
            for cmd in commands[2:]:
                self.assertEqual(cmd[:4], ['PYTHONPATH=src', 'python3', '-m', 'lean_model_lab'])
                out = subprocess.check_output([sys.executable, *cmd[2:]], cwd=workspace,
                                              env=dict(os.environ, PYTHONPATH='src'), timeout=7)
                results.append(json.loads(out))
            self.assertFalse(results[0]['network_accessed'])
            self.assertTrue(results[1]['techniques'])
            self.assertEqual(results[2]['proposal_sha256'], results[3]['proposal_sha256'])
            self.assertEqual(results[4]['status'], 'VALID')
            self.assertEqual(results[-1]['status'], 'COMPLETED')
            run = json.loads((workspace / 'demo/run.json').read_text())
            self.assertEqual(run['accounting']['tokens_trained'], 960)
        self.assertLess(time.monotonic() - started, 60)
