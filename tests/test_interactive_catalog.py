import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from verify_interactive_catalog import verify


class InteractiveCatalogTests(unittest.TestCase):
    def test_current_reviewed_catalog_is_deployable(self):
        self.assertEqual(verify(Path(__file__).resolve().parents[1]/'public/data/offers.json'),578)

    def test_unmapped_new_edition_cannot_replace_the_published_app(self):
        original=json.loads((Path(__file__).resolve().parents[1]/'public/data/offers.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'offers.json'
            for mutate in [lambda c:c.update(offers=[],completeness='partial'),lambda c:c['offers'][0].update(region=[]),lambda c:c['offers'][0].update(local_page='./flyers/wrong/page-01.jpg'),lambda c:c['offers'][0].update(region=[.9,.9,.5,.5])]:
                catalog=copy.deepcopy(original);mutate(catalog);path.write_text(json.dumps(catalog),encoding='utf-8')
                with self.assertRaises(ValueError):verify(path)
