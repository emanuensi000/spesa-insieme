import importlib
import json
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
download = importlib.import_module('flyer_download')
offers = download.offers
URL = 'https://www.ipertriscount.it/volantini/946-gran-risparmio'
LABEL = 'Casal Bertone - Fonte Nuova - Guidonia - Viterbo'


def card(identifier=946, label=LABEL, store=17):
    return (f'<div><a href="/volantini/{identifier}-gran-risparmio">Volantino</a>'
            f'<div class="text-evidence">{label}</div><span>'
            f'<a href="/punti-vendita/{store}-negozio">Sede ufficiale</a></span></div>')


def detail(stamp='20261121091818'):
    return '<h1>Gran Risparmio!</h1>' + ''.join(
        f'<img src="/media/com_myegojwt/contents/flyers/946/{stamp}-page_{n:02d}.jpg?mcb=1">' for n in [1, 1, 2]
    ) + '<a href="/index.php?id=946&amp;pdf=1">PDF</a>'


def store_page(address='Via di Portonaccio, 72'):
    return (f'<main><div>{address}<br>00159 Roma</div><h2>Promozioni in corso</h2>'
            '<div class="flyerlist-item flex-item"><a href="/punti-vendita?view=flyer&amp;id=946">'
            '<h4>Gran Risparmio!</h4></a><div class="text-small text-col1">'+LABEL+'</div></div></main>')


class FlyerDownloadTests(unittest.TestCase):
    def test_card_label_confirms_store_when_listing_omits_store_links(self):
        target=card().replace('<a href="/punti-vendita/17-negozio">Sede ufficiale</a>','')
        html=card(935,'Ponte di Nona - Romanina',5)+target+card(947,'Altre sedi',16)
        self.assertEqual(offers.flyer_cards(html),{URL:LABEL})
        self.assertEqual(offers.flyer_cards(target.replace(LABEL,'CASAL  BERTONE – Fonte Nuova – Viterbo')),{URL:'CASAL BERTONE – Fonte Nuova – Viterbo'})

    def test_label_does_not_accept_partial_names_or_an_unrelated_global_heading(self):
        for label in ['Non Casal Bertone','Casal Bertone Sud','Casal Bertone Centro','Altre sedi']:
            html=card(label=label).replace('<a href="/punti-vendita/17-negozio">Sede ufficiale</a>','')
            with self.assertRaises(offers.FlyerNotFound):offers.flyer_cards('<h1>Casal Bertone</h1>'+html)

    def test_item_style_store_url_is_supported(self):
        self.assertEqual(offers.flyer_links(card().replace('/punti-vendita/17-','/punti-vendita/item/17-')),[URL])

    def test_incomplete_listing_is_retried_and_diagnostics_are_kept(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(offers,'fetch',side_effect=['<html><title>Elenco in aggiornamento</title></html>',card()]) as fetch,patch.object(offers.time,'sleep') as delay:
                self.assertEqual(offers.current_flyer_cards(Path(temporary)),{URL:LABEL})
                self.assertEqual(fetch.call_count,2);delay.assert_called_once_with(5)
            record=json.loads((Path(temporary)/'listing-diagnostics.json').read_text(encoding='utf-8'))['attempts'][0]
            self.assertEqual(record['titles'],['Elenco in aggiornamento'])
            self.assertEqual(record['store_paths'],[])

    def test_permanently_missing_store_still_fails_without_fallback_to_other_store(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(offers,'fetch',return_value=card(935,'Ponte di Nona',5)) as fetch,patch.object(offers.time,'sleep'):
                with self.assertRaises(offers.FlyerNotFound):offers.current_flyer_cards(Path(temporary))
                self.assertEqual(fetch.call_count,4)
            self.assertEqual(len(json.loads((Path(temporary)/'listing-diagnostics.json').read_text())['attempts']),4)

    def test_official_store_promotions_use_the_actual_query_link(self):
        self.assertEqual(offers.store_flyer_cards(store_page()),{'https://www.ipertriscount.it/punti-vendita?view=flyer&id=946':LABEL})

    def test_store_address_must_be_confirmed_in_main_content(self):
        for html in [store_page('Via diversa, 17'),'<aside>Via di Portonaccio, 72</aside>'+store_page('Via diversa, 17')]:
            with self.assertRaises(offers.FlyerNotFound):offers.store_flyer_cards(html)

    def test_store_page_is_used_only_after_incomplete_listing_retries(self):
        with patch.object(offers,'fetch',side_effect=['<p>In aggiornamento</p>']*3+[store_page()]) as fetch,patch.object(offers.time,'sleep'):
            self.assertEqual(offers.current_flyer_cards(),{'https://www.ipertriscount.it/punti-vendita?view=flyer&id=946':LABEL})
            self.assertEqual(fetch.call_args_list[-1].args[0],'https://www.ipertriscount.it'+offers.TARGET_STORE_PATH)

    def test_detail_supports_official_store_query_urls(self):
        flyer=offers.parse_flyer(detail(),'https://www.ipertriscount.it/punti-vendita?view=flyer&id=946',group_confirmed=True)
        self.assertEqual(flyer['id'],'946');self.assertEqual(len(flyer['pages']),2)

    def test_store_card_cannot_redirect_to_foreign_flyer_origins(self):
        with self.assertRaises(ValueError):offers.store_flyer_cards(store_page().replace('/punti-vendita?view=flyer','https://evil.test/punti-vendita?view=flyer'))

    def test_query_reference_is_canonicalized_only_for_the_same_reviewed_images(self):
        query='https://www.ipertriscount.it/punti-vendita?view=flyer&id=946'
        flyer=offers.parse_flyer(detail(),query,group_confirmed=True)
        jpeg=(ROOT/'public/flyers/20001-20261112/page-01.jpg').read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            for same in [True,False]:
                known={**flyer,'url':URL,'pages':flyer['pages'] if same else ['different-edition']}
                with patch.object(offers,'current_flyer_cards',return_value={query:LABEL}),patch.object(offers,'fetch',return_value=detail()),patch.object(offers,'fetch_bytes',return_value=jpeg),patch.object(offers,'read_catalog',return_value={'flyers':[known]}):
                    manifest=download.download_flyers(Path(temporary)/str(same))
                self.assertEqual(manifest['flyers'][0]['url'],URL if same else query)

    def test_human_verification_page_is_reported_without_retry_or_bypass(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(offers,'fetch',return_value='<title>Just a moment</title><script src="/cf-chl-test"></script>') as fetch,patch.object(offers.time,'sleep') as delay:
                with self.assertRaisesRegex(ValueError,'verifica del visitatore'):offers.current_flyer_cards(Path(temporary))
                self.assertEqual(fetch.call_count,1);delay.assert_not_called()

    def test_store_id_survives_changed_group_label_and_excludes_other_cards(self):
        html = card(935, 'Ponte di Nona - Romanina', 5) + card() + card(947, 'Altre sedi', 16)
        self.assertEqual(offers.flyer_cards(html), {URL: LABEL})
        self.assertEqual(offers.flyer_links(html), [URL])
        self.assertEqual(offers.flyer_cards(card(label='Nuovo raggruppamento commerciale')), {URL: 'Nuovo raggruppamento commerciale'})

    def test_store_name_in_unrelated_text_does_not_authorize_another_card(self):
        with self.assertRaises(ValueError):
            offers.flyer_links('<p>Offerte anche per Casal Bertone</p>' + card(935, offers.GROUP, 5))
        with self.assertRaises(ValueError):
            offers.flyer_links(card(store=18))

    def test_ambiguous_card_and_foreign_store_origin_are_rejected(self):
        with self.assertRaises(ValueError):
            offers.flyer_links(card().replace('</span>', '</span><a href="/volantini/947-altro">Altro</a>'))
        with self.assertRaises(ValueError):
            offers.flyer_links(card().replace('href="/punti-vendita/', 'href="https://evil.test/punti-vendita/'))

    def test_download_archives_pages_checksums_and_pdf_without_changing_catalog(self):
        jpeg = (ROOT / 'public/flyers/20001-20261112/page-01.jpg').read_bytes()
        original = (ROOT / 'public/data/offers.json').read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'archive'
            def fetch(url):
                return card() if url == offers.SOURCE else detail()
            def binary(url, **kwargs):
                return b'<html>PDF non disponibile</html>' if 'pdf=1' in url else jpeg
            with patch.object(offers, 'fetch', side_effect=fetch), patch.object(offers, 'fetch_bytes', side_effect=binary):
                manifest = download.download_flyers(output)
                repeated = download.download_flyers(output)
            flyer = manifest['flyers'][0]
            self.assertEqual(flyer['store_group'], LABEL)
            self.assertEqual(len(flyer['pages']), 2)
            self.assertEqual(flyer['archive_folder'], repeated['flyers'][0]['archive_folder'])
            self.assertIn('assemblato', flyer['pdf_note'])
            for item in flyer['files']:
                data = (output / flyer['archive_folder'] / item['path']).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), item['sha256'])
            pdf = (output / flyer['archive_folder'] / 'volantino.pdf').read_bytes()
            self.assertTrue(pdf.startswith(b'%PDF-'))
            self.assertIn(b'/Count 2', pdf)
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['target_store'], offers.TARGET_STORE)
        self.assertEqual((ROOT / 'public/data/offers.json').read_bytes(), original)

    def test_reused_source_id_with_changed_images_creates_distinct_editions(self):
        jpeg = (ROOT / 'public/flyers/20001-20261112/page-01.jpg').read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            manifests = []
            for stamp in ['20261121091818', '20261201091818']:
                with patch.object(offers, 'fetch', side_effect=lambda url: card() if url == offers.SOURCE else detail(stamp)), patch.object(offers, 'fetch_bytes', return_value=jpeg):
                    manifests.append(download.download_flyers(Path(temporary) / 'archive'))
            first, second = [m['flyers'][0]['archive_folder'] for m in manifests]
            self.assertNotEqual(first, second)
            self.assertTrue((Path(temporary) / 'archive' / first / 'page-01.jpg').is_file())

    def test_invalid_image_does_not_replace_a_previous_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'archive'
            output.mkdir()
            manifest = output / 'manifest.json'
            manifest.write_text('previous archive', encoding='utf-8')
            with patch.object(offers, 'fetch', side_effect=lambda url: card() if url == offers.SOURCE else detail()), patch.object(offers, 'fetch_bytes', return_value=b'<html>unavailable</html>'):
                with self.assertRaises(ValueError):
                    download.download_flyers(output)
            self.assertEqual(manifest.read_text(), 'previous archive')

    def test_public_output_is_rejected_before_any_network_request(self):
        with patch.object(offers, 'fetch') as fetch:
            for output in [ROOT, ROOT / 'public', ROOT / 'public/flyers/new']:
                with self.assertRaises(ValueError):
                    download.download_flyers(output)
            fetch.assert_not_called()

    def test_truncated_jpeg_does_not_produce_a_pdf(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'invalid.jpg'
            path.write_bytes(b'\xff\xd8\xff\xd9')
            with self.assertRaises(ValueError):
                download.image_pdf([path])

    def test_transient_http_error_is_retried_but_forbidden_is_not(self):
        class Response:
            url = offers.SOURCE
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return b'OK'
        error = HTTPError(offers.SOURCE, 503, 'Temporary', {}, None)
        with patch.object(offers, 'urlopen', side_effect=[error, Response()]) as request, patch.object(offers.time, 'sleep'):
            self.assertEqual(offers.fetch_bytes(offers.SOURCE), b'OK')
            self.assertEqual(request.call_count, 2)
        with patch.object(offers, 'urlopen', side_effect=HTTPError(offers.SOURCE, 403, 'Forbidden', {}, None)) as request:
            with self.assertRaises(HTTPError): offers.fetch_bytes(offers.SOURCE)
            self.assertEqual(request.call_count, 1)

    def test_changed_group_csv_validation_uses_the_discovered_card(self):
        flyer = {'url': URL, 'pages': [URL], 'store_group': LABEL}
        row = dict(zip(offers.COLUMNS, [URL, LABEL, '1', 'Pane', '', '1 kg', '1.50', '', 'Pane', '2026-11-24', '2026-12-01', '']))
        self.assertEqual(offers.validate_row(row, flyer, 2)['store_group'], LABEL)
        with self.assertRaises(ValueError): offers.validate_row({**row, 'store_group': offers.GROUP}, flyer, 2)


if __name__ == '__main__':
    unittest.main()
