"""Real subprocess protocol without a client account, network or provider."""
import json
import subprocess
import sys
import unittest

from lean_model_lab.contracts import ContractError
from lean_model_lab.school import profile
from lean_model_lab.school_operations import call


class OperationsTests(unittest.TestCase):
    def test_callable_and_json_api(self):
        request = {'name': 'workload.profile', 'arguments': {'memory_mib': 64}}
        result = subprocess.run([sys.executable, '-m', 'lean_model_lab', 'school', 'call'],
                                input=json.dumps(request), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), profile(64))
        self.assertEqual(call(**request), profile(64))
        self.assertEqual(call('method.compose', {})['candidate'], 'first')
        self.assertEqual(call('quality.compare', {})['status'], 'REJECTED')
        self.assertEqual(call('quality.challenge', {'candidate': 'indexed'})['status'], 'COUNTEREXAMPLE')

    def test_agent_cannot_read_files_or_approve_an_edit(self):
        for name, args in [('review.apply', {}), ('review.propose', {'revision': 'old'}),
                           ('quality.compare', {'output': 'x'}), ('workload.profile', {'floor': False}),
                           ('method.compose', {'corpus': 'private'}), ('quality.challenge', {})]:
            with self.assertRaises(ContractError):
                call(name, args)
        revision = '1' * 64
        self.assertEqual(call('review.propose', {'revision': revision, 'candidate': 'indexed'}),
                         {'format': 'school-proposal-v1', 'revision': revision, 'candidate': 'indexed'})

    def test_stdio_readonly_protocol_and_recovery(self):
        def message(number, method, params):
            return json.dumps({'jsonrpc': '2.0', 'id': number, 'method': method, 'params': params})
        seq = [message(0, 'tools/list', {}),
               message(1, 'initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                                         'clientInfo': {'name': 'local fixture', 'version': '1'}}),
               '{"jsonrpc":"2.0","method":"notifications/initialized"}',
               message(2, 'tools/list', {}), '{', 'x' * 18000,
               message(3, 'tools/call', {'name': 'quality_compare', 'arguments': {'output': 'x'}}),
               message(4, 'tools/call', {'name': 'quality_compare', 'arguments': {'seed': 7}}),
               message(5, 'tools/call', {'name': 'review.apply', 'arguments': {}})]
        proc = subprocess.run([sys.executable, '-m', 'lean_model_lab', 'school', 'mcp'],
                              input='\n'.join(seq)+'\n', text=True, capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(len(rows), 8)
        self.assertIn('error', rows[0])
        self.assertEqual(rows[1]['result']['protocolVersion'], '2025-06-18')
        tools = rows[2]['result']['tools']
        self.assertEqual(len(tools), 5)
        self.assertTrue(all(t['annotations']['readOnlyHint'] for t in tools))
        self.assertEqual(rows[3]['error']['code'], -32700)
        self.assertEqual(rows.pop(4)['error']['code'], -32600)
        self.assertTrue(rows[4]['result']['isError'])
        self.assertEqual(json.loads(rows[5]['result']['content'][0]['text'])['status'], 'REJECTED')
        self.assertIn('error', rows[6])

    def test_invalid_initialization_does_not_establish_a_session(self):
        from io import BytesIO, StringIO
        from lean_model_lab.school_operations import serve
        good = dict(protocolVersion='2025-06-18', capabilities={},
                    clientInfo={'name': 'local test', 'version': '1'})
        for bad in [{}, dict(good, capabilities=[]), dict(good, clientInfo={}),
                    dict(good, protocolVersion=None)]:
            init = dict(jsonrpc='2.0', id=1, method='initialize', params=bad)
            ready = dict(jsonrpc='2.0', method='notifications/initialized')
            listing = dict(jsonrpc='2.0', id=2, method='tools/list')
            messages = [init, ready, listing, dict(init, params=good), ready, listing]
            output = StringIO()
            serve(BytesIO(('\n'.join(map(json.dumps, messages))+'\n').encode()), output)
            result = list(map(json.loads, output.getvalue().splitlines()))
            self.assertEqual(result[0]['error']['code'], -32602)
            self.assertIn('error', result[1])
            self.assertEqual(len(result[3]['result']['tools']), 5)
            for tool in result[3]['result']['tools']:
                self.assertRegex(tool['name'], r'^[a-z_]+$')
