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

    def test_explicit_conad_browse_only_has_local_pages_and_not_fake_products(self):
        with tempfile.TemporaryDirectory() as temp:
            public=Path(temp);(public/'data').mkdir();(public/'flyers/test').mkdir(parents=True)
            asset=public/'flyers/test/page-01.jpg';asset.write_bytes(b'fixture')
            catalog={'completeness':'automatic','offers':[],'flyers':[{'store_id':'conad-010154','products_status':'needs_review','review_reason':'Insufficient coverage','pages':['source'],'local_pages':['./flyers/test/page-01.jpg'],'url':'source'}]}
            path=public/'data/conad-offers.json';path.write_text(json.dumps(catalog))
            self.assertEqual(verify(path),0)
            asset.unlink()
            with self.assertRaises(ValueError):verify(path)
