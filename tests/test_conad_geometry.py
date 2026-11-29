import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from conad_geometry import clusters,area,intersection,write_product_photos
from verify_interactive_catalog import verify


class ConadGeometryTests(unittest.TestCase):
    def test_reference_pdf_is_the_exact_edition_reviewed(self):
        c=json.loads((ROOT/'public/data/conad-offers.json').read_text(encoding='utf-8'))
        f=c['flyers'][0]
        self.assertEqual(hashlib.sha256((ROOT/'public'/f['local_pdf']).read_bytes()).hexdigest(),f['pdf_sha256'])
        self.assertEqual(verify(ROOT/'public/data/conad-offers.json'),348)

    def test_cover_product_points_are_not_price_crops(self):
        c=json.loads((ROOT/'public/data/conad-offers.json').read_text(encoding='utf-8'))
        # Punti letti dalla pagina originale, indipendenti dall'estrattore.
        cases=[('LAVAZZA',(.47,.80),(.13,.80)),('DE CECCO',(.83,.48),(.88,.81)),('GRANAROLO',(.17,.38),(.25,.59))]
        def inside(r,p):return r[0]<=p[0]<=r[0]+r[2] and r[1]<=p[1]<=r[1]+r[3]
        for name,photo,price in cases:
            p=next(o for o in c['offers'] if o['page']==1 and name in o['name'])
            self.assertTrue(inside(p['photo_region'],photo),name)
            self.assertFalse(inside(p['photo_region'],price),name)
            for point in [photo,price]:self.assertTrue(any(inside(r,point) for r in p['touch_regions']),name)
            self.assertNotEqual(p['photo_path'],p['local_page'])
            self.assertTrue((ROOT/'public'/p['photo_path']).is_file())

    def test_distant_fragment_groups_are_not_joined_by_an_empty_envelope(self):
        pieces=[(0,0,10,5),(0,5,5,10),(8,8,12,12)]
        self.assertEqual(len(clusters(pieces,gap=.1)),2)

    def test_build_rejects_the_price_as_product_photo(self):
        c=json.loads((ROOT/'public/data/conad-offers.json').read_text(encoding='utf-8'))
        c['offers'][0]['photo_region']=c['offers'][0]['price_region'][:]
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'catalog.json';path.write_text(json.dumps(c),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'coincidono'):verify(path)

    def test_photo_export_removes_pdf_price_text_and_keeps_the_product_image(self):
        import fitz
        with tempfile.TemporaryDirectory() as temp,fitz.open() as doc:
            page=doc.new_page(width=100,height=100)
            image=fitz.Pixmap(fitz.csRGB,20,20,bytes([200,50,40])*400,False)
            page.insert_image(fitz.Rect(10,10,90,90),pixmap=image)
            page.insert_text((25,50),'12.99',fontsize=15,color=(0,0,0))
            before=page.get_text();products=[{'id':'a'*24,'page':1,'photo_region':[.1,.1,.8,.8]}]
            write_product_photos(doc,products,temp,'b'*64)
            self.assertEqual(page.get_text(),before) # Non altera il volantino originale.
            photo=fitz.Pixmap(str(Path(temp)/products[0]['photo_path']))
            self.assertFalse(any(max(photo.samples[i:i+3])<80 for i in range(0,len(photo.samples),3)))
            self.assertGreater(photo.samples[0],150)
