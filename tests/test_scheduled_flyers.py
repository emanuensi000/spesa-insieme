import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import scheduled_flyers
import offers


class ScheduledFlyerTests(unittest.TestCase):
    def test_download_success_is_the_only_case_marked_downloaded(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'output'
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output)), patch.object(scheduled_flyers, 'download_flyers'):
                scheduled_flyers.main()
            self.assertEqual(output.read_text().strip(), 'downloaded=true')

    def test_real_provider_challenge_is_deferred_without_a_fake_download(self):
        with tempfile.TemporaryDirectory() as temporary:
            output, summary = Path(temporary) / 'output', Path(temporary) / 'summary'
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary)), patch.object(scheduled_flyers, 'download_flyers', side_effect=offers.ProviderVerificationRequired('Verifica richiesta')):
                scheduled_flyers.main()
            self.assertEqual(output.read_text().strip(), 'downloaded=false')
            self.assertIn('Nessun nuovo volantino scaricato', summary.read_text(encoding='utf-8'))

    def test_parser_and_network_errors_are_not_hidden(self):
        for error in [ValueError('Sede errata'), OSError('Connessione interrotta')]:
            with patch.object(scheduled_flyers, 'download_flyers', side_effect=error):
                with self.assertRaises(type(error)):
                    scheduled_flyers.main()

    def test_observed_github_challenge_stops_before_retry_or_alternate_source(self):
        with patch.object(offers, 'fetch', return_value='<title>One moment, please...</title><h1>Loader</h1>') as fetch, patch.object(offers.time, 'sleep') as sleep:
            with self.assertRaises(offers.ProviderVerificationRequired):
                offers.current_flyer_cards()
            fetch.assert_called_once_with(offers.SOURCE)
            sleep.assert_not_called()
