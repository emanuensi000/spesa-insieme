import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import sync_flyers as pipeline
from automatic_products import ReviewRequired
from catalog_quality import validate_candidate

class RefreshPipelineTests(unittest.TestCase):
    def run_pipeline(self, outcomes):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);public=root/'public';(public/'data').mkdir(parents=True);(public/'flyers').mkdir()
            original={'offers':[{'id':'old','valid_from':'2026-01-01','valid_until':'2026-12-31','price':1,'name':'Pane'}],'flyers':[]}
            for name in ['offers','conad-offers','archived-offers']:
                pipeline.offers.write_catalog(original,public/f'data/{name}.json')
            def action(key):
                def run(public):
                    if outcomes[key]=='error':raise OSError('Synthetic source unavailable')
                    if outcomes[key]=='unchanged':return False
                    name='offers' if key=='ipertriscount' else 'conad-offers'
                    pipeline.offers.write_catalog({**original,'offers':[{**original['offers'][0],'id':'new'}]},public/f'data/{name}.json')
                    return True
                return run
            with patch.object(pipeline.offers,'ROOT',root),patch.object(pipeline,'sync_ipertriscount',side_effect=action('ipertriscount')),patch.object(pipeline.conad_flyers,'sync',side_effect=action('conad')),patch.object(pipeline,'verify'):
                pipeline.main()
            snapshot=root/'.cache/flyer-sync-output'
            report=json.loads((snapshot/'data/refresh-status.json').read_text())
            data={n:json.loads((snapshot/f'data/{n}.json').read_text()) for n in ['offers','conad-offers']}
            return report,data
    def test_partial_success_preserves_failed_store(self):
        report,data=self.run_pipeline({'ipertriscount':'updated','conad':'error'})
        self.assertEqual(report['status'],'PARTIAL_SUCCESS')
        self.assertEqual(data['offers']['offers'][0]['id'],'new')
        self.assertEqual(data['conad-offers']['offers'][0]['id'],'old')
        self.assertEqual(report['stores'][0]['added'],1)
    def test_failed_and_no_changes_are_real_outcomes(self):
        self.assertEqual(self.run_pipeline({'ipertriscount':'error','conad':'error'})[0]['status'],'FAILED')
        report,_=self.run_pipeline({'ipertriscount':'unchanged','conad':'unchanged'})
        self.assertEqual(report['status'],'NO_CHANGES')
        self.assertTrue(all(s['added']==0 and s['modified']==0 for s in report['stores']))
    def test_dates_cross_year_and_ambiguity(self):
        self.assertEqual(pipeline.validity('Dal 27 dicembre al 6 gennaio 2027'),('2026-12-27','2027-01-06'))
        self.assertEqual(pipeline.validity('Dal 27 dicembre 2026 al 6 gennaio'),('2026-12-27','2027-01-06'))
        with self.assertRaises(ReviewRequired):pipeline.validity('Dal 1 marzo al 8 marzo')
        with self.assertRaises(ReviewRequired):pipeline.validity('Dal 1 marzo al 8 marzo 2026 e 10 marzo 2026')
    def test_incomplete_candidate_is_quarantined(self):
        row={'id':'one','name':'Pane','price':1,'valid_from':'2026-03-01','valid_until':'2026-03-08','page':1}
        with self.assertRaises(ReviewRequired):validate_candidate([row],{'pages':['a','b','c']})
        with self.assertRaises(ReviewRequired):validate_candidate([{**row,'price':-1}],{'pages':['a']})
        self.assertEqual(validate_candidate([row],{'pages':['a']})['accepted'],1)
