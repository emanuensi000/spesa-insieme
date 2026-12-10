import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import conad_flyers as conad
import offers

def listing(store='010154',host='www.conad.it',end=1796770800000):
    item={'slug':'Spazio-Conad-Fascia2','promotions':'promozioni-nazionali','flyerFormat':'pdf','validFrom':1795993200000,'validTo':end,'link':{'href':f'https://{host}/volantini/test?anacanId={store}'}}
    return '<div data-flyers=\''+json.dumps([item])+'\'></div>'
class ConadTests(unittest.TestCase):
    def test_exact_store(self):
        self.assertIn('010154',conad.store_flyers(listing(),'2026-12-01')['url'])
        for content in [listing('010155'),listing(host='evil.test')]:
            with self.assertRaises(offers.FlyerNotFound):conad.store_flyers(content,'2026-12-01')
    def test_expired_excluded_future_separate(self):
        with self.assertRaises(offers.FlyerNotFound):conad.store_flyers(listing(),'2027-01-01')
        self.assertGreater(conad.store_flyers(listing(),'2026-11-01')['valid_from'],'2026-11-01')
    def test_foreign_download_rejected(self):
        for url in ['https://evil.test/a.pdf','http://www.conad.it/a.pdf','https://www.conad.it@evil.test/a.pdf']:
            with self.assertRaises(ValueError):conad.get(url)
    def test_exact_city_token_without_generic_mentions(self):
        def card(label):return f'<article><a href="/volantini/20001-offerte">Sfoglia</a><div>{label}</div></article>'
        self.assertEqual(len(offers.flyer_links(card('Casal Bertone - Fonte Nuova - Guidonia - Viterbo'))),1)
        with self.assertRaises(ValueError):offers.flyer_links(card('Offerte anche per Casal Bertone'))
