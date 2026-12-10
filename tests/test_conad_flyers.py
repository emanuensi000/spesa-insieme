import json
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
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

    def test_download_retry_and_type_integrity(self):
        class Response:
            url='https://www.conad.it/assets/test.pdf'
            headers={'Content-Type':'application/pdf','Content-Length':'9'}
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,limit):return b'%PDF-test'
        url=Response.url
        with patch.object(conad,'urlopen',side_effect=[HTTPError(url,503,'Transient',{},None),Response()]),patch.object(conad.time,'sleep') as delay:
            self.assertEqual(conad.get(url,'application/pdf'),b'%PDF-test')
            delay.assert_called_once_with(1)
        for headers in [{'Content-Type':'text/html'},{'Content-Type':'application/pdf','Content-Length':'100'}]:
            response=Response();response.headers=headers
            with patch.object(conad,'urlopen',return_value=response),self.assertRaises(ValueError):conad.get(url,'application/pdf')

    def test_long_retry_after_is_respected_without_immediate_retry(self):
        url='https://www.conad.it/assets/test.pdf'
        with patch.object(conad,'urlopen',side_effect=HTTPError(url,429,'Rate limit',{'Retry-After':'120'},None)) as fetch,patch.object(conad.time,'sleep') as delay:
            with self.assertRaises(HTTPError):conad.get(url,'application/pdf')
            fetch.assert_called_once();delay.assert_not_called()
