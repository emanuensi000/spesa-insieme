import json
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import offers
import conad_flyers as conad
import sync_flyers
from automatic_products import extract_blocks
from apply_catalog_updates import apply,seal


def listing(store='010154'):
    items=[]
    for slug,start,end in [('Spazio-Conad-Fascia3-Bis',1795129200000,1795906800000),('Spazio-Conad-Fascia2',1795993200000,1796770800000)]:
        items.append({'slug':slug,'promotions':'promozioni-nazionali','flyerFormat':'pdf','validFrom':start,'validTo':end,'link':{'href':f'https://www.conad.it/volantini/{slug}?anacanId={store}'}})
    return '<div data-flyers=\''+json.dumps(items)+'\'></div>'


class MultiStoreFlyerTests(unittest.TestCase):
    def test_only_pollio_and_current_edition_then_new_edition(self):
        self.assertEqual(conad.store_flyers(listing(),'2026-11-29')['slug'],'Spazio-Conad-Fascia3-Bis')
        self.assertEqual(conad.store_flyers(listing(),'2026-11-30')['slug'],'Spazio-Conad-Fascia2')
        with self.assertRaises(offers.FlyerNotFound):conad.store_flyers(listing('009894'),'2026-11-29')
        with self.assertRaises(offers.FlyerNotFound):conad.store_flyers(listing(),'2027-01-01')

    def test_price_description_and_normalized_region_exclude_unit_prices(self):
        flyer={'url':'https://www.conad.it/volantini/test','store_group':conad.STORE,'valid_from':'2026-11-20','valid_until':'2026-11-29','pages':['source'],'local_pages':['./flyers/test/page-01.jpg']}
        blocks=[(100,100,180,130,'PASTA DE CECCO 1 kg'),(110,135,180,165,'€ 1,25\n25'),(130,167,180,180,'€/kg 1,25')]
        products=extract_blocks(blocks,1000,1000,flyer,1)
        self.assertEqual(len(products),1);self.assertEqual(products[0]['price'],1.25)
        self.assertEqual(products[0]['name'],'PASTA DE CECCO 1 kg')
        self.assertEqual(products[0]['extraction'],'automatic')
        self.assertTrue(all(0<=v<=1 for v in products[0]['region']))
        self.assertEqual(extract_blocks([(100,135,180,165,'€ 1,25 € 2,50')]+blocks[:1],1000,1000,flyer,1),[])

    def test_existing_edition_does_not_download_images(self):
        old={'id':'946','pages':['stamped-image']}
        with patch.object(offers,'read_catalog',return_value={'flyers':[old]}),patch.object(offers,'current_flyer_cards',return_value={'url':'store'}),patch.object(offers,'fetch',return_value='html'),patch.object(offers,'parse_flyer',return_value=old),patch.object(sync_flyers,'download_flyers') as download:
            self.assertFalse(sync_flyers.sync_ipertriscount(Path('unused')))
            download.assert_not_called()

    def test_conad_existing_revision_does_not_fetch_pdf(self):
        data=conad.store_flyers(listing(),'2026-11-29')
        data.update(pdfUrl='https://www.conad.it/assets/flyer.pdf',lastModified=123)
        revision=hashlib.sha256((data['pdfUrl']+'123').encode()).hexdigest()
        with patch.object(conad,'store_flyers',return_value=data),patch.object(offers,'read_catalog',return_value={'source_revision':revision,'geometry_version':conad.GEOMETRY_VERSION}),patch.object(conad,'get') as fetch:
            self.assertFalse(conad.sync('unused',html='fixture'))
            fetch.assert_not_called()

    def test_ocr_dates_must_be_unambiguous(self):
        self.assertEqual(sync_flyers.validity('Dal 24 novembre al 1 dicembre 2026',2026),('2026-11-24','2026-12-01'))
        with self.assertRaises(ValueError):sync_flyers.validity('Offerte senza date',2026)

    def test_snapshot_integrity_and_manual_review_take_precedence(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);snapshot=root/'snapshot';public=root/'public'
            for p in [snapshot,public]:(p/'data').mkdir(parents=True)
            old={'flyers':[{'pages':['image']}],'offers':[{'id':'reviewed'}],'completeness':'reviewed'}
            new={**old,'offers':[{'id':'automatic'}],'completeness':'automatic'}
            offers.write_catalog(old,public/'data/offers.json');offers.write_catalog(new,snapshot/'data/offers.json');seal(snapshot)
            apply(snapshot,public)
            self.assertEqual(offers.read_catalog(public/'data/offers.json')['offers'],old['offers'])
            (snapshot/'data/offers.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'Checksum'):apply(snapshot,public)
            offers.write_catalog({'files':{'../escape':'hash'}},snapshot/'snapshot.json')
            with self.assertRaisesRegex(ValueError,'Percorso'):apply(snapshot,public)
