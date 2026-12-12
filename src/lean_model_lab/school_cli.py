"""Command line for a synthetic local device study."""
import json
import sys
from pathlib import Path

from . import school
from .artifacts import write_json_new, write_new
from .contracts import ContractError, read_json


EXCHANGE = ('review', 'export', 'preview', 'apply', 'restore')
DEVICE = {'memory_mib', 'floor'}
FLAGS = {
    'profile': DEVICE, 'suggest': DEVICE,
    'compare': DEVICE | {'candidate', 'seed'}, 'study': DEVICE | {'candidate', 'seeds'},
    'lab': DEVICE | {'batches'}, 'report': {'input', 'batches'},
    'replay': {'input'}, 'verify': {'input'}, 'review': {'input'},
    'decide': {'input', 'review', 'batches'}, 'export': {'input', 'review', 'include'},
    'preview': {'input', 'proposal'}, 'apply': {'input', 'proposal', 'approve'},
    'restore': {'input', 'review'}, 'call': set(), 'mcp': set(),
}


def configure(parser):
    parser.add_argument('operation', choices=list(FLAGS))
    parser.add_argument('--memory-mib', type=int)
    parser.add_argument('--floor', type=int, help='minimum percent correct in each language')
    parser.add_argument('--candidate', choices=school.METHODS, help='override the local suggestion')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--seeds', help='ordered seed list for study')
    parser.add_argument('--input', type=Path, help='study or current review JSON')
    parser.add_argument('--batches', type=int, help='expected lifetime batches for lab, report or decide')
    parser.add_argument('--review', type=Path, help='local review for export or previous review for restore')
    parser.add_argument('--proposal', type=Path, help='returned method proposal')
    parser.add_argument('--approve', help='exact approval_digest from preview')
    parser.add_argument('--include', choices=['costs', 'regressions'], action='append')
    parser.add_argument('--output', type=Path)


def execute(args):
    allowed = FLAGS[args.operation]
    if args.operation not in ('call', 'mcp'):
        allowed = allowed | {'output'}
    for flag in set.union(*FLAGS.values(), {'output'}) - allowed:
        if getattr(args, flag) is not None:
            raise ContractError(f"unsupported --{flag.replace('_', '-')} for {args.operation}")
    if args.operation in ('call', 'mcp'):
        from .school_operations import once, serve
        if args.operation == 'call':
            print(json.dumps(once(sys.stdin.buffer)))
        else:
            serve(sys.stdin.buffer, sys.stdout)
        return 0
    if args.output and (args.output.exists() or args.output.is_symlink()):
        raise ContractError('choose a fresh output path')
    if args.operation in ('lab', 'report'):
        from .school_lab import lab, render
        if not args.output or args.batches is None:
            raise ContractError('supply --batches and a fresh --output')
        if args.operation == 'report':
            if not args.input:
                raise ContractError('report requires --input')
            page = render(read_json(args.input, max_bytes=2_000_000), args.batches)
            write_new(args.output, page.encode())
            print(json.dumps({'report': str(args.output)}))
            return 0
        result = lab(args.output, _device(args), args.batches)
        print(json.dumps(result))
        return 0 if result['decision'] in ('NO_COST_CASE', 'REPLAY_REQUIRED') else 3
    if args.operation in EXCHANGE:
        return _exchange(args)
    if args.operation == 'decide':
        from .school_decision import decide
        if not args.input or not args.review or not args.output or args.batches is None:
            raise ContractError('decide requires --input, --review, --batches and a fresh --output')
        result = decide(read_json(args.input, max_bytes=2_000_000),
                        read_json(args.review, max_bytes=64_000), args.batches)
        write_json_new(args.output, result)
        print(json.dumps(result))
        return 0 if result['decision'] in ('KEEP_REFERENCE', 'REPLAY_REQUIRED') else 3
    plan = _device(args)
    if args.operation == 'replay':
        from .school_replay import cli_result, replay
        if not args.input or not args.output:
            raise ContractError('replay requires --input and a fresh --output')
        report = replay(read_json(args.input, max_bytes=2_000_000))
        write_json_new(args.output, report)
        verdict = cli_result(report)
        print(json.dumps(verdict))
        return 0 if (verdict['predictions'] == 'AGREES'
                     and set(verdict['reference_fit'].values()) == {'FITS'}
                     and set(verdict['correction_fit']) == {'AGREES'}
                     and verdict['new_workload'] == 'NO_COUNTEREXAMPLE') else 3
    if args.operation == 'study':
        from .school_cost import study
        if not args.output:
            raise ContractError('study requires --output to retain every attempt')
        seeds = args.seeds if args.seeds is not None else '1,2,3,4,5'
        result = study(plan, [int(s) for s in seeds.split(',')], args.candidate or 'indexed')
        write_json_new(args.output, result)
        print(json.dumps(result['summary']))
        summary = result['summary']
        eligible = summary['arms'][result['plan']['methods'][-1]]['eligible']
        return 0 if eligible and not summary['failed_trials'] else 3
    elif args.operation == 'verify':
        from .school_cost import verify
        if not args.input:
            raise ContractError('verify requires --input')
        result = verify(read_json(args.input))
    elif args.operation == 'profile':
        result = plan
    elif args.operation == 'suggest':
        result = school.suggest(plan)
    else:
        result = school.compare(plan, args.candidate, 1 if args.seed is None else args.seed)
    if args.output:
        write_json_new(args.output, result)
    print(json.dumps(result, ensure_ascii=False))
    return 3 if result.get('status') in ('FAILED', 'REJECTED', 'UNVERIFIED') else 0


def _device(args):
    return school.profile(32 if args.memory_mib is None else args.memory_mib,
                          90 if args.floor is None else args.floor)


def _exchange(args):
    from . import school_exchange as exchange

    def load(path):
        if path is None:
            raise ContractError('supply the required input and review or proposal file')
        return read_json(path, max_bytes=2_000_000)

    if args.operation != 'preview' and not args.output:
        raise ContractError('choose a new --output file')
    value = load(args.input)
    if args.operation == 'review':
        result = exchange.review(value)
    elif args.operation == 'export':
        data = exchange.export(value, load(args.review), args.include or [])
        write_new(args.output, data)
        print(json.dumps({'bytes': len(data), 'optional': args.include or []}))
        return 0
    elif args.operation == 'preview':
        result = exchange.preview(value, load(args.proposal))
    elif args.operation == 'apply':
        result = exchange.apply(value, load(args.proposal), args.approve)
    else:
        result = exchange.restore(value, load(args.review))
    if args.output:
        write_json_new(args.output, result)
    print(json.dumps({'candidate': result['candidate']} if 'notes' in result else result))
    return 0
