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
