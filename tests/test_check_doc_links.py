import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / 'tools/check_doc_links.py'


class LinkTests(unittest.TestCase):
    def test_tracked_paths_and_line_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            (root / 'docs').mkdir()
            (root / 'plan/lineage').mkdir(parents=True)
            (root / 'plan/lineage/old.md').write_text('[history](missing)')
            (root / 'docs/page.md').write_text(
                '[here](#part) [www](https://example.org) [file](../a%20b.md#part)\n'
                '```md\n[fenced](ignore.md)\n```\n`[inline](ignore.md)`\n'
                '![plot](plot.png) [read](../gone.md)\n[paper]: paper.md\n')
            (root / 'a b.md').touch()
            archived = root / ('docs/research/quality-study/confirmation-14b/pdf-qa-provenance/'
                               'installed-metadata/licenses/data/linux_x64/BUILD_LICENSES/libjpeg_turbo.md')
            archived.parent.mkdir(parents=True)
            archived.write_text('\n' * 6 + '[altered](README.ijg)')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            result = subprocess.run([sys.executable, CHECK], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.splitlines(), ['docs/page.md:6 -> plot.png',
                                                           'docs/page.md:6 -> ../gone.md',
                                                           'docs/page.md:7 -> paper.md',
                                                           f'{archived.relative_to(root)}:7 -> README.ijg'])
