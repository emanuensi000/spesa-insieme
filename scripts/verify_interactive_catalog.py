"""Blocca il deploy di immagini prive di catalogo interattivo revisionato."""
import argparse
import json
import math
import re
from tempfile import NamedTemporaryFile
from pathlib import Path


def verify(path):
    catalog = json.loads(Path(path).read_text(encoding='utf-8'))
    products = catalog.get('offers', [])
    flyers = catalog.get('flyers', [])
    browse_only=(catalog.get('completeness')=='automatic' and flyers and all(f.get('store_id')=='conad-010154' and f.get('products_status')=='needs_review' and f.get('review_reason') for f in flyers))
    if catalog.get('completeness') not in {'reviewed','automatic'} or (not products and not browse_only) or not flyers:
        raise ValueError('La nuova edizione non ha ancora un catalogo prodotti revisionato e touch. Deploy interrotto: trascrivere e mappare prima i prodotti; il sito precedente resta pubblicato.')
    by_page = {}
    for flyer in flyers:
        pages, local = flyer.get('pages', []), flyer.get('local_pages', [])
        if not pages or len(local) != len(pages):
            raise ValueError('Pagine locali mancanti nel catalogo interattivo.')
        if browse_only and any(not isinstance(asset,str) or not re.fullmatch(r'\./flyers/[a-z0-9-]+/page-\d{2}\.jpg',asset) or not (Path(path).parent.parent/asset).is_file() for asset in local):
            raise ValueError('Edizione da revisionare: pagine locali mancanti.')
        for page, asset in enumerate(local, 1):
            by_page[(flyer.get('url'),page,asset)] = (flyer,pages[page-1])
    seen = set()
    covered = set()
    for product in products:
        page = product.get('page')
        region = product.get('region', [])
        flyer, source = by_page.get((product.get('flyer_url'),page,product.get('local_page')), ({},None))
        identity = (product.get('local_page'),product.get('id'))
        if (not flyer or not isinstance(page, int)
                or identity in seen or not product.get('id')
                or product.get('source_url') != source
                or not product.get('valid_from','') <= product.get('valid_until','')
                or len(region) != 4 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in region)):
            raise ValueError('Prodotto non associato alle immagini correnti o privo di area valida.')
        x, y, w, h = region
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x+w <= 1.000001 and y+h <= 1.000001):
            raise ValueError('Area touch fuori dalla pagina.')
        seen.add(identity)
        covered.add(flyer['local_pages'][0])
        if flyer.get('store_id')=='conad-010154' and product.get('geometry_status')!='ocr_text':
            def valid(r):
                return isinstance(r,list) and len(r)==4 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in r) and 0<=r[0]<1 and 0<=r[1]<1 and r[2]>0 and r[3]>0 and r[0]+r[2]<=1.000001 and r[1]+r[3]<=1.000001
            photo,price,zones=product.get('photo_region'),product.get('price_region'),product.get('touch_regions',[])
            if not valid(photo) or not valid(price) or len(zones)<2 or not all(valid(z) for z in zones):raise ValueError('Conad richiede foto e zone touch separate per prodotto e prezzo.')
            if photo==price:raise ValueError('Foto e prezzo Conad coincidono: ritaglio non valido.')
            def covers(r,p):return r[0]<=p[0]<=r[0]+r[2] and r[1]<=p[1]<=r[1]+r[3]
            if not all(any(covers(z,(r[0]+r[2]/2,r[1]+r[3]/2)) for z in zones) for r in [photo,price]):raise ValueError('Area touch Conad non copre prodotto e prezzo.')
            asset=product.get('photo_path','')
            if not re.fullmatch(r'\./flyers/conad-photo-[a-f0-9-]+/page-01\.jpg',asset) or not (Path(path).parent.parent/asset).is_file():raise ValueError('Foto separata Conad mancante.')
    if any(flyer['local_pages'][0] not in covered and flyer.get('products_status')!='needs_review' for flyer in flyers):
        raise ValueError('Ogni volantino deve avere prodotti interattivi.')
    print(f'Catalogo interattivo verificato: {len(products)} offerte, {len(by_page)} pagine.')
    return len(products)


def write_verified(catalog, path):
    from offers import write_catalog
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent,suffix='.json',delete=False) as file:
        staging = Path(file.name)
    try:
        write_catalog(catalog, staging)
        verify(staging)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalog', type=Path)
    try:
        verify(parser.parse_args().catalog)
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')
