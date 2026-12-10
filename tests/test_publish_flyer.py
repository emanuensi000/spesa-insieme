import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from publish_flyer import publish
import offers


class PublishFlyerTests(unittest.TestCase):
    def test_same_images_keep_touch_regions_when_download_folder_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);archive=root/'archive';public=root/'public';folder='946-'+'b'*16
            (archive/folder).mkdir(parents=True);(public/'data').mkdir(parents=True)
            page=archive/folder/'page-01.jpg';page.write_bytes(b'verified page')
            region=[.1,.2,.3,.4]
            flyer={'id':'946','title':'Reviewed edition','url':'same-url','pages':['same-image'],'store_group':'same-group'}
            product={'id':'item','page':1,'region':region,'price':.45,'local_page':'./flyers/old/page-01.jpg'}
            offers.write_catalog({'flyers':[flyer],'offers':[product],'completeness':'reviewed','reviewed_pages':[1]},public/'data/offers.json')
            offers.write_catalog({'target_store':offers.TARGET_STORE,'downloaded_at':'now','flyers':[{**flyer,'store_group':'Casal Bertone – Fonte Nuova – Guidonia – Viterbo','archive_folder':folder,'files':[{'path':page.name,'sha256':hashlib.sha256(page.read_bytes()).hexdigest()}]}]},archive/'manifest.json')
            publish(archive,public)
            current=offers.read_catalog(public/'data/offers.json')
            self.assertEqual(current['completeness'],'reviewed')
            self.assertEqual(current['offers'][0]['region'],region)
            self.assertEqual(current['offers'][0]['price'],.45)
            self.assertEqual(current['offers'][0]['local_page'],current['flyers'][0]['local_pages'][0])
            self.assertEqual(current['offers'][0]['store_group'],current['flyers'][0]['store_group'])
            # Anche a URL invariato, pixel nuovi non possono riutilizzare le vecchie aree.
            offers.write_catalog({'offers':[],'local_pages':[]},public/'data/archived-offers.json')
            manifest=offers.read_catalog(archive/'manifest.json');page.write_bytes(b'changed page')
            manifest['flyers'][0]['files'][0]['sha256']=hashlib.sha256(page.read_bytes()).hexdigest()
            offers.write_catalog(manifest,archive/'manifest.json');publish(archive,public)
            self.assertEqual(offers.read_catalog(public/'data/offers.json')['offers'],[])

    def test_new_edition_archives_products_and_rejects_corrupt_download(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive, public = root / 'archive', root / 'public'
            folder = '946-' + 'a' * 16
            (archive / folder).mkdir(parents=True)
            (public / 'data').mkdir(parents=True)
            page = archive / folder / 'page-01.jpg'
            page.write_bytes(b'original page')
            old = {'id': 'old-product', 'local_page': './flyers/old/page-01.jpg'}
            catalog = {'flyers': [{'id': '946', 'url': 'old', 'pages': ['old-page']}], 'offers': [old], 'promotions': [{'title': 'old'}]}
            offers.write_catalog(catalog, public / 'data/offers.json')
            offers.write_catalog({'offers': [], 'local_pages': []}, public / 'data/archived-offers.json')
            flyer = {'id': '946', 'title': 'New edition', 'url': 'new', 'pages': ['new-page'], 'store_group': 'new group', 'archive_folder': folder, 'files': [{'path': page.name, 'sha256': hashlib.sha256(page.read_bytes()).hexdigest()}]}
            offers.write_catalog({'target_store': offers.TARGET_STORE, 'downloaded_at': 'now', 'flyers': [flyer]}, archive / 'manifest.json')
            publish(archive, public)
            result = offers.read_catalog(public / 'data/offers.json')
            self.assertEqual(result['offers'], [])
            self.assertEqual(result['promotions'], [])
            self.assertEqual(result['flyers'][0]['pages'], ['new-page'])
            self.assertEqual((public / result['flyers'][0]['local_pages'][0]).read_bytes(), b'original page')
            history = offers.read_catalog(public / 'data/archived-offers.json')
            self.assertEqual(history['offers'], [old])
            publish(archive, public)
            self.assertEqual(offers.read_catalog(public / 'data/archived-offers.json'), history)
            before = (public / 'data/offers.json').read_bytes()
            page.write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                publish(archive, public)
            self.assertEqual((public / 'data/offers.json').read_bytes(), before)

    def test_conad_cannot_contaminate_iper_catalog(self):
        # Conad has its own adapter and catalog; this legacy publisher is Iper-only.
        from conad_flyers import STORE
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);archive=root/'archive';public=root/'public'
            archive.mkdir();(public/'data').mkdir(parents=True)
            offers.write_catalog({'offers':[{'id':'iper-product'}]},public/'data/offers.json')
            before=(public/'data/offers.json').read_bytes()
            offers.write_catalog({'target_store':STORE,'flyers':[{'id':'conad'}]},archive/'manifest.json')
            with self.assertRaises(ValueError):publish(archive,public)
            self.assertEqual((public/'data/offers.json').read_bytes(),before)
