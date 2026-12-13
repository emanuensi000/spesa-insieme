import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import offers
import conad_flyers as conad
import sync_flyers
from automatic_products import extract_blocks, offer_periods, join_conad_prices, EXTRACTION_VERSION
from apply_catalog_updates import apply,seal
from ipertriscount_ocr import apply_reviewed_periods


def listing(store='010154'):
    items=[]
    for slug,start,end in [('Spazio-Conad-Fascia3-Bis',1795129200000,1795906800000),('Spazio-Conad-Fascia2',1795993200000,1796770800000)]:
        items.append({'slug':slug,'promotions':'promozioni-nazionali','flyerFormat':'pdf','pdfUrl':f'https://www.conad.it/{slug}.pdf','validFrom':start,'validTo':end,'link':{'href':f'https://www.conad.it/volantini/{slug}?anacanId={store}'}})
    return '<div data-flyers=\''+json.dumps(items)+'\'></div>'


class MultiStoreFlyerTests(unittest.TestCase):
    def test_only_pollio_and_current_edition_then_new_edition(self):
        self.assertEqual(conad.store_flyers(listing(),'2026-11-29')['slug'],'Spazio-Conad-Fascia3-Bis')
        self.assertEqual(conad.store_flyers(listing(),'2026-11-30')['slug'],'Spazio-Conad-Fascia2')
        self.assertEqual(len(conad.store_flyers(listing(),'2026-11-29',all_editions=True)),2)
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

    def test_same_url_with_changed_image_is_a_new_edition(self):
        old={'id':'946','url':'official','pages':['stamped-image'],'files':[{'path':'page-01.jpg','sha256':'old'}],
             'extraction_version':EXTRACTION_VERSION}
        with patch.object(offers,'read_catalog',return_value={'flyers':[old]}), patch.object(sync_flyers,'download_flyers',return_value={'flyers':[old]}):
            self.assertFalse(sync_flyers.sync_ipertriscount(Path('unused')))
        changed={**old,'files':[{'path':'page-01.jpg','sha256':'new'}]}
        self.assertFalse(sync_flyers.same_images(old,changed,Path('unused')))

    def test_conad_existing_revision_does_not_fetch_pdf(self):
        data=conad.store_flyers(listing(),'2026-11-29')
        data.update(lastModified=123)
        prior={**data,'source_revision':conad.source_revision(data),'extraction_version':EXTRACTION_VERSION}
        catalog={'flyers':[prior],'offers':[{'flyer_url':prior['url']}],'geometry_version':conad.GEOMETRY_VERSION}
        with patch.object(conad,'store_flyers',return_value=[data]),patch.object(offers,'read_catalog',return_value=catalog),patch.object(conad,'get') as fetch:
            self.assertFalse(conad.sync('unused',html='fixture'))
            fetch.assert_not_called()

    def test_page_and_individual_periods_can_extend_beyond_cover(self):
        flyer={'valid_from':'2026-11-20','valid_until':'2026-11-29'}
        products=[{'region':[.1,.2,.2,.2]},{'region':[.6,.2,.2,.2]}]
        blocks=[(200,20,800,110,'DAL 27 NOVEMBRE AL 3 DICEMBRE'),
                (120,400,280,420,'FINO AL 1 DICEMBRE')]
        offer_periods(blocks,1000,1000,flyer,products)
        self.assertEqual([p['valid_until'] for p in products],['2026-12-01','2026-12-03'])
        self.assertEqual(products[1]['valid_from'],'2026-11-27')

    def test_dates_stay_with_the_printed_panel_and_booking_is_not_validity(self):
        flyer={'valid_from':'2026-11-30','valid_until':'2026-12-09'}
        products=[
            {'region':[.52,.10,.32,.28],'price_region':[.58,.24,.05,.04]},
            {'region':[.55,.10,.34,.28],'price_region':[.79,.34,.05,.04]},
        ]
        blocks=[(655,108,730,117,'Fino al 31 DICEMBRE 2026'),
                (180,815,680,835,'Fino al 6 dicembre 2026 si possono ordinare i prodotti')]
        offer_periods(blocks,1000,1000,flyer,products,[(640,80,900,450)])
        self.assertEqual([p['valid_until'] for p in products],['2026-12-09','2026-12-31'])
        footer=[(150,960,840,979,'oﬀ erta valida dal 25 Novembre al 23 Dicembre 2026')]
        offer_periods(footer,1000,1000,flyer,products)
        self.assertEqual({(p['valid_from'],p['valid_until']) for p in products},{('2026-11-25','2026-12-23')})

    def test_split_conad_price_excludes_unit_price(self):
        blocks=[(716,166,774,238,'YOGURT BIANCO\nMAGRO O INTERO\n500 g\n1,\n'),
                (742,193,778,237,'€\n39\n€/kg 2,78\n')]
        result=join_conad_prices(blocks,[(593,97,779,392)])
        self.assertEqual(result[0][4],'YOGURT BIANCO\nMAGRO O INTERO\n500 g')
        self.assertEqual(result[1][4],'€ 1,39')

    def test_tre_marie_period_is_limited_to_the_reviewed_flyer_panel(self):
        digest='10c4e838ab47b6178b82b909078b6dcb93f740a1105f55e0cde6a79fad333592'
        flyer={'files':[{'path':'page-04.jpg','sha256':digest}]}
        products=[dict(page=4,price_region=region,valid_from='2026-12-02',valid_until='2026-12-11')
                  for region in [(.78,.89,.06,.05),(.91,.89,.06,.05),(.78,.50,.06,.05)]]
        apply_reviewed_periods(flyer,products)
        self.assertEqual([p['valid_from'] for p in products],['2026-12-06','2026-12-06','2026-12-02'])
        self.assertEqual([p['valid_until'] for p in products],['2026-12-08','2026-12-08','2026-12-11'])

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
        self.assertEqual(sync_flyers.validity("Dal 2 all'11 Dicembre 2026",2026),('2026-12-02','2026-12-11'))

    def test_conad_geometry_failure_preserves_text_but_not_fake_photo(self):
        from conad_flyers import text_or_photo_products
        row={'name':'Pane','price':1.2,'description_region':[.1,.1,.2,.05],'price_region':[.1,.2,.1,.05], 'geometry_status':'needs_review','photo_path':'bad','photo_region':[.1,.2,.1,.05]}
        result=text_or_photo_products([row,{**row,'description_region':None}])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['geometry_status'],'ocr_text')
        self.assertNotIn('photo_path',result[0]);self.assertNotIn('photo_region',result[0])
        self.assertEqual(result[0]['price'],1.2)

    def test_report_hash_matches_catalog_when_reviewed_snapshot_wins(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);snapshot=root/'snapshot';public=root/'public'
            for path in [snapshot,public]:(path/'data').mkdir(parents=True)
            old={'flyers':[{'pages':['image']}],'offers':[{'id':'reviewed','valid_from':'2026-01-01','valid_until':'2026-12-31'}],'completeness':'reviewed'}
            new={**old,'offers':[{'id':'automatic','valid_from':'2026-01-01','valid_until':'2026-12-31'}],'completeness':'automatic'}
            offers.write_catalog(old,public/'data/offers.json');offers.write_catalog(new,snapshot/'data/offers.json')
            manifest={'checked_at':'2026-12-11T12:00:00Z','request_id':'test','status':'SUCCEEDED','stores':[{'store':'ipertriscount','status':'updated','version':hashlib.sha256((snapshot/'data/offers.json').read_bytes()).hexdigest()}]}
            offers.write_catalog(manifest,snapshot/'data/refresh-status.json');seal(snapshot);apply(snapshot,public)
            report=offers.read_catalog(public/'data/refresh-status.json')
            self.assertEqual(report['status'],'FAILED')
            self.assertEqual(report['stores'][0]['version'],hashlib.sha256((public/'data/offers.json').read_bytes()).hexdigest())
            self.assertEqual(offers.read_catalog(public/'data/offers.json')['offers'],old['offers'])
