"""Blocca il deploy di immagini prive di catalogo interattivo revisionato."""
import argparse
import json
import math
import re
from pathlib import Path


def verify(path):
    catalog = json.loads(Path(path).read_text(encoding='utf-8'))
    products = catalog.get('offers', [])
    flyers = catalog.get('flyers', [])
    if catalog.get('completeness') not in {'reviewed','automatic'} or not products or len(flyers) != 1:
        raise ValueError('La nuova edizione non ha ancora un catalogo prodotti revisionato e touch. Deploy interrotto: trascrivere e mappare prima i prodotti; il sito precedente resta pubblicato.')
    flyer = flyers[0]
    pages, local = flyer.get('pages', []), flyer.get('local_pages', [])
    if not pages or len(local) != len(pages):
        raise ValueError('Pagine locali mancanti nel catalogo interattivo.')
    seen = set()
    for product in products:
        page = product.get('page')
        region = product.get('region', [])
        if (not isinstance(page, int) or not 1 <= page <= len(pages)
                or product.get('id') in seen or not product.get('id')
                or product.get('flyer_url') != flyer.get('url')
                or product.get('local_page') != local[page - 1]
                or product.get('source_url') != pages[page - 1]
                or len(region) != 4 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in region)):
            raise ValueError('Prodotto non associato alle immagini correnti o privo di area valida.')
        x, y, w, h = region
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x+w <= 1.000001 and y+h <= 1.000001):
            raise ValueError('Area touch fuori dalla pagina.')
        seen.add(product['id'])
        if flyer.get('store_id')=='conad-010154':
            def valid(r):
                return isinstance(r,list) and len(r)==4 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in r) and 0<=r[0]<1 and 0<=r[1]<1 and r[2]>0 and r[3]>0 and r[0]+r[2]<=1.000001 and r[1]+r[3]<=1.000001
            photo,price,zones=product.get('photo_region'),product.get('price_region'),product.get('touch_regions',[])
            if not valid(photo) or not valid(price) or len(zones)<2 or not all(valid(z) for z in zones):raise ValueError('Conad richiede foto e zone touch separate per prodotto e prezzo.')
            if photo==price:raise ValueError('Foto e prezzo Conad coincidono: ritaglio non valido.')
            def covers(r,p):return r[0]<=p[0]<=r[0]+r[2] and r[1]<=p[1]<=r[1]+r[3]
            if not all(any(covers(z,(r[0]+r[2]/2,r[1]+r[3]/2)) for z in zones) for r in [photo,price]):raise ValueError('Area touch Conad non copre prodotto e prezzo.')
            asset=product.get('photo_path','')
            if not re.fullmatch(r'\./flyers/conad-photo-[a-f0-9-]+/page-01\.jpg',asset) or not (Path(path).parent.parent/asset).is_file():raise ValueError('Foto separata Conad mancante.')
    print(f'Catalogo interattivo verificato: {len(products)} offerte, {len(pages)} pagine.')
    return len(products)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalog', type=Path)
    try:
        verify(parser.parse_args().catalog)
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')
