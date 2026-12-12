"""Closed, read-only school operations for local code, JSON and MCP stdio."""
from __future__ import annotations

from copy import deepcopy
import json
import re

from . import __version__, school
from .contracts import ContractError, keys, parse_json
from .school_replay import challenge

LIMIT = 16384
VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
_DEVICE = {'memory_mib': {'type': 'integer', 'minimum': 1, 'maximum': 4096, 'default': 32},
           'floor': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 90}}
_METHOD = {'type': 'string', 'enum': list(school.METHODS)}


def _tool(name, description, properties, required=()):
    return {'name': name, 'description': description,
            'annotations': {'readOnlyHint': True, 'openWorldHint': False},
            'inputSchema': {'type': 'object', 'properties': properties, 'required': list(required),
                            'additionalProperties': False}}


TOOLS = {t['name']: t for t in [
    _tool('workload.profile', 'Fix a worker memory ceiling and per-language floor.', _DEVICE),
    _tool('method.compose', 'Suggest a shortcut from reference prefixes. Treat as a hypothesis.', _DEVICE),
    _tool('quality.compare', 'Run two bounded CPU workers on 12 synthetic cases. Check eligibility.',
          {**_DEVICE, 'candidate': _METHOD, 'seed': {'type': 'integer', 'minimum': 0,
                                                    'maximum': 2**32 - 1, 'default': 1}}),
    _tool('quality.challenge', 'Check a candidate on four development requests, including known repair cases.',
          {'candidate': _METHOD}, ('candidate',)),
    _tool('review.propose', 'Return an editable suggestion for a revision. Never writes or approves.',
          {'revision': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'}, 'candidate': _METHOD},
          ('revision', 'candidate')),
]}


def call(name: str, arguments: dict) -> dict:
    """Local API. No file arguments, remote services or mutation operations."""
    if not isinstance(name, str) or name not in TOOLS or not isinstance(arguments, dict):
        raise ContractError('unknown operation or invalid arguments')
    schema = TOOLS[name]['inputSchema']
    if set(arguments) - schema['properties'].keys() or set(schema['required']) - arguments.keys():
        raise ContractError('unknown or missing argument')
    candidate = arguments.get('candidate')
    if 'candidate' in arguments and candidate not in school.METHODS:
        raise ContractError('unknown method')
    if name == 'quality.challenge':
        return challenge(candidate)
    if name == 'review.propose':
        revision = arguments['revision']
        if not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{64}', revision):
            raise ContractError('invalid review revision')
        return {'format': 'school-proposal-v1', 'revision': revision, 'candidate': candidate}
    plan = school.profile(arguments.get('memory_mib', 32), arguments.get('floor', 90))
    if name == 'workload.profile':
        return plan
    if name == 'method.compose':
        return school.suggest(plan)
    return school.compare(plan, candidate, arguments.get('seed', 1))


def once(stream):
    raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ContractError('request exceeds 16 KiB')
    try:
        request = parse_json(raw)
    except RecursionError as exc:
        raise ContractError('excessive nesting') from exc
    keys(request, {'name', 'arguments'}, 'operation')
    return call(**request)


# Keep the callable API stable while using portable MCP function names.
MCP_NAMES = {name.replace('.', '_'): name for name in TOOLS}


def _valid_initialization(params):
    client = params.get('clientInfo')
    version = params.get('protocolVersion')
    return (isinstance(version, str) and bool(version.strip())
            and isinstance(params.get('capabilities'), dict) and isinstance(client, dict)
            and all(isinstance(client.get(k), str) and client[k].strip()
                    for k in ('name', 'version')))


def serve(source, output):
    """Newline-delimited JSON-RPC on local stdio. No listener or credentials."""
    initialized = ready = False
    while raw := source.readline(LIMIT + 1):
        if len(raw) > LIMIT:
            while not raw.endswith(b'\n') and raw:
                raw = source.readline(LIMIT + 1)
            output.write(json.dumps(_error(None, -32600, 'request too large')) + '\n')
            output.flush()
            continue
        try:
            req = parse_json(raw)
        except (ValueError, RecursionError):
            req = None
            response = _error(None, -32700, 'invalid JSON')
        else:
            if not isinstance(req, dict) or req.get('jsonrpc') != '2.0' or not isinstance(req.get('method'), str):
                response = _error(None, -32600, 'invalid request')
            elif 'id' not in req:
                if initialized and req['method'] == 'notifications/initialized':
                    ready = True
                continue
            else:
                key, method, params = req['id'], req['method'], req.get('params', {})
                response = {'jsonrpc': '2.0', 'id': key}
                if type(key) not in (str, int):
                    response = _error(None, -32600, 'invalid request id')
                elif not isinstance(params, dict):
                    response = _error(key, -32602, 'expected named parameters')
                elif method == 'ping':
                    response['result'] = {}
                elif method == 'initialize' and not _valid_initialization(params):
                    response = _error(key, -32602, 'invalid client initialization')
                elif method == 'initialize' and not initialized:
                    requested = params.get('protocolVersion')
                    initialized = True
                    response['result'] = {
                        'protocolVersion': requested if requested in VERSIONS else VERSIONS[0],
                        'capabilities': {'tools': {}},
                        'serverInfo': {'name': 'lean-model-lab-school', 'version': __version__},
                    }
                elif not ready:
                    response = _error(key, -32002, 'initialize first')
                elif method == 'tools/list':
                    response['result'] = {'tools': [dict(deepcopy(TOOLS[k]), name=n)
                                                   for n, k in MCP_NAMES.items()]}
                elif method == 'tools/call':
                    name = params.get('name')
                    if not isinstance(name, str) or name not in MCP_NAMES:
                        response = _error(key, -32602, 'unknown tool')
                    else:
                        try:
                            content = json.dumps(call(MCP_NAMES[name], params.get('arguments', {})), allow_nan=False)
                            failed = False
                        except ContractError as exc:
                            content, failed = str(exc), True
                        response['result'] = {'content': [{'type': 'text', 'text': content}], 'isError': failed}
                else:
                    response = _error(key, -32601, 'method not found')
        output.write(json.dumps(response) + '\n')
        output.flush()


def _error(key, code, message):
    return {'jsonrpc': '2.0', 'id': key, 'error': {'code': code, 'message': message}}
