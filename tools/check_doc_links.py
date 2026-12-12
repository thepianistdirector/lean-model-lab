"""Check local Markdown destinations against the Git index, offline."""
import hashlib
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit

TARGET = re.compile(r'(?:\]\(\s*|^ {0,3}\[[^\]]+\]:\s*)(<[^>]+>|(?:[^\s()]|\([^()]*\))+)')
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')


# Both byte-for-byte third-party license snapshots refer to the upstream
# distribution. Report the missing file, but never rewrite archived evidence.
PROVENANCE = 'docs/research/quality-study/confirmation-14b/pdf-qa-provenance/'
ARCHIVED = {
    PROVENANCE + prefix + '/licenses/data/linux_x64/BUILD_LICENSES/libjpeg_turbo.md'
    for prefix in ('installed-metadata', 'license-files/pypdfium2-5.13.0.dist-info')
}
LICENSE_SHA256 = '96f5b328adbb78eeaaec6980d73fd558cb1e4d62560ed615646bc3cf5e532430'


def destinations(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r' {0,3}' + fence[0] + '{' + str(len(fence)) + r',}\s*', line):
                fence = None
            continue
        start = FENCE.match(line)
        if start:
            fence = start[1]
            continue
        line = re.sub(r'(`+).+?\1', '', line)
        for match in TARGET.finditer(line):
            target = match[1].strip('<>')
            try:
                parts = urlsplit(target)
            except ValueError:
                yield number, target, ''
                continue
            if not parts.scheme and not parts.netloc and parts.path and not parts.path.startswith('/'):
                yield number, target, unquote(parts.path)


def main():
    root = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip())
    paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
    known = set(paths)
    for path in paths:
        known.update(parent.as_posix() for parent in Path(path).parents)
    failed = False
    for name in paths:
        if not name.lower().endswith('.md') or name.startswith('plan/lineage/'):
            continue
        for number, target, path in destinations((root / name).read_text(encoding='utf-8')):
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            if not path or resolved not in known or not (root / resolved).exists():
                if (name in ARCHIVED and target == 'README.ijg' and number == 7
                        and hashlib.sha256((root / name).read_bytes()).hexdigest() == LICENSE_SHA256):
                    print(f'Archived upstream reference: {name}:{number} -> {target}')
                    continue
                print(f'{name}:{number} -> {target}')
                failed = True
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
