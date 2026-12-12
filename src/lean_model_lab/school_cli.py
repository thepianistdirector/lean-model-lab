"""Command line for a synthetic local device study."""
import json
from pathlib import Path

from . import school
from .artifacts import write_json_new
from .contracts import ContractError, read_json


def configure(parser):
    parser.add_argument('operation', choices=['profile', 'suggest', 'compare', 'study', 'verify'])
    parser.add_argument('--memory-mib', type=int, default=32)
    parser.add_argument('--floor', type=int, default=90, help='minimum percent correct in each language')
    parser.add_argument('--candidate', choices=school.METHODS, help='override the local suggestion')
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--seeds', default='1,2,3,4,5', help='ordered seed list for study')
    parser.add_argument('--input', type=Path, help='study JSON for verify')
    parser.add_argument('--output', type=Path)


def execute(args):
    if args.output and (args.output.exists() or args.output.is_symlink()):
        raise ContractError('choose a fresh output path')
    plan = school.profile(args.memory_mib, args.floor)
    if args.operation == 'study':
        from .school_cost import study
        if not args.output:
            raise ContractError('study requires --output to retain every attempt')
        result = study(plan, [int(s) for s in args.seeds.split(',')], args.candidate or 'indexed')
        write_json_new(args.output, result)
        print(json.dumps(result['summary']))
        summary = result['summary']
        eligible = summary['arms'][result['plan']['methods'][1]]['eligible']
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
        result = school.compare(plan, args.candidate, args.seed)
    if args.output:
        write_json_new(args.output, result)
    print(json.dumps(result, ensure_ascii=False))
    return 3 if result.get('status') in ('FAILED', 'REJECTED', 'UNVERIFIED') else 0
