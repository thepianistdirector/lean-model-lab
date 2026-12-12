"""Command line for a synthetic local device study."""
import json
from pathlib import Path

from . import school
from .artifacts import write_json_new
from .contracts import ContractError


def configure(parser):
    parser.add_argument('operation', choices=['profile', 'suggest', 'compare'])
    parser.add_argument('--memory-mib', type=int, default=32)
    parser.add_argument('--floor', type=int, default=90, help='minimum percent correct in each language')
    parser.add_argument('--candidate', choices=school.METHODS, help='override the local suggestion')
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--output', type=Path)


def execute(args):
    if args.output and (args.output.exists() or args.output.is_symlink()):
        raise ContractError('choose a fresh output path')
    plan = school.profile(args.memory_mib, args.floor)
    if args.operation == 'profile':
        result = plan
    elif args.operation == 'suggest':
        result = school.suggest(plan)
    else:
        result = school.compare(plan, args.candidate, args.seed)
    if args.output:
        write_json_new(args.output, result)
    print(json.dumps(result, ensure_ascii=False))
    return 3 if result.get('status') in ('FAILED', 'REJECTED', 'UNVERIFIED') else 0
