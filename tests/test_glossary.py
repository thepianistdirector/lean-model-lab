import re
import unittest
from pathlib import Path

REQUIRED = set('recipe|workload|proposal|freeze|falsifier|paired arms|admission|evidence bundle|'
               'workbench|study|ledger|UNAVAILABLE|NOT_IMPLEMENTED|quality gate|full-cost accounting|'
               'seed|held-out split|baseline|candidate|reproduction|pre-registration|negative result|'
               'catalog|technique family|BackendAdapter'.split('|'))


def missing(text):
    return REQUIRED - set(re.findall(r'^- \*\*(.+?)\*\* .+', text, re.M))


class GlossaryTests(unittest.TestCase):
    def test_definitions(self):
        doc = (Path(__file__).resolve().parents[1] / 'docs/GLOSSARY.md').read_text()
        self.assertFalse(missing(doc))
        self.assertEqual(missing(doc.replace('**ledger**', 'record')), {'ledger'})
