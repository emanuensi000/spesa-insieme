"""Trascrizione verificata di Gran Risparmio, 24 novembre–1 dicembre 2026."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import offers
from publish_flyer import publish

ROOT = Path(__file__).resolve().parents[1]
EDITION = '946-20261121'


def compile_catalog(archive):
    manifest = json.loads((archive / 'manifest.json').read_text(encoding='utf-8'))
    flyer = dict(manifest['flyers'][0])
    if (manifest.get('target_store') != offers.TARGET_STORE or len(manifest['flyers']) != 1
            or flyer['id'] != '946' or flyer['url'] != 'https://www.ipertriscount.it/volantini/946-gran-risparmio'
            or len(flyer['pages']) != 20
            or any(f'/946/20261121091818-page_{n:02d}.jpg' not in url for n, url in enumerate(flyer['pages'], 1))):
        raise ValueError('La mappa riguarda soltanto le immagini dell’edizione 946 del 21 novembre 2026.')
    boxes = json.loads((ROOT / f'data/flyer-boxes-{EDITION}.json').read_text())
    positions, products, rows = Counter(), [], []
    prefix = './flyers/' + flyer['archive_folder']
    for line, text in enumerate((ROOT / f'data/catalogo-{EDITION}.txt').read_text(encoding='utf-8').splitlines(), 1):
        if not text or text.startswith('#'):
            continue
        page, brand, name, size, price, category, conditions = text.split('|')
        start, end = '2026-11-24', '2026-12-01'
        if conditions == 'BLACK':
            start, end = '2026-11-27', '2026-11-29'
            conditions = 'Black Friday: offerta valida solo il 27, 28 e 29 novembre 2026. Verificare limiti per scontrino nel punto vendita.'
        elif conditions == 'SOLO1DIC':
            start = '2026-12-01'
            conditions = 'Offerta valida solo martedì 1 dicembre 2026.'
        row = dict(zip(offers.COLUMNS, [flyer['url'], flyer['store_group'], page, name, brand, size, price,
                                      f'{price.replace(".", ",")} €/kg' if size == 'al kg' else f'{price.replace(".", ",")} €/100 g' if size == '100 g' else '',
                                      category, start, end, conditions]))
        product = offers.validate_row(row, flyer, line)
        region = boxes[page][positions[page]]
        x, y, w, h = region
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1.000001 and y + h <= 1.000001):
            raise ValueError(f'Area non valida: pagina {page}, prodotto {name}')
        product.update(region=region, local_page=f'{prefix}/page-{int(page):02d}.jpg')
        positions[page] += 1
        products.append(product)
        rows.append(row)
    if dict(positions) != {page: len(regions) for page, regions in boxes.items()} or len({p['id'] for p in products}) != len(products):
        raise ValueError('Trascrizione incompleta, duplicata o non corrispondente alle aree.')
    # Archivia l'edizione precedente prima di sostituire il catalogo attivo.
    previous = offers.read_catalog()
    publish(archive, ROOT / 'public')
    history_path = ROOT / 'public/data/archived-offers.json'
    history = json.loads(history_path.read_text(encoding='utf-8'))
    for old_flyer in previous.get('flyers', []):
        if old_flyer.get('url') == flyer['url'] and old_flyer.get('pages') == flyer['pages']:
            continue
        local_pdf = old_flyer.get('local_pdf', '')
        if not local_pdf:
            continue
        folder = str(Path(local_pdf).parent).replace('\\', '/')
        folder = './' + folder.removeprefix('./')
        source = ROOT / 'public' / folder.removeprefix('./') / 'source.json'
        if source.exists() and not any(s['folder'] == folder for s in history.get('sources', [])):
            history.setdefault('sources', []).append({'folder': folder, **json.loads(source.read_text(encoding='utf-8'))})
    offers.write_catalog(history, history_path)
    flyer.update(local_pages=[f'{prefix}/page-{n:02d}.jpg' for n in range(1,21)], local_pdf=prefix+'/volantino.pdf',
                 valid_from='2026-11-24', valid_until='2026-12-01')
    source = {key:flyer.get(key) for key in ['url','pdf_url','store_group','valid_from','valid_until','pdf_note']}
    source['files'] = [{'name':item['path'],'bytes':item['size'],'sha256':item['sha256']} for item in flyer['files']]
    (ROOT / 'public/flyers' / flyer['archive_folder'] / 'source.json').write_text(json.dumps(source,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    catalog = dict(schema_version=1, store_group=flyer['store_group'], discovered_at=manifest['downloaded_at'], imported_at=offers.now(),
                   completeness='reviewed', reviewed_pages=list(range(1,21)), flyers=[flyer], offers=products,
                   analysis={'method':'Trascrizione visiva di tutte le 20 pagine ufficiali e mappatura delle singole aree prodotto',
                             'pages_reviewed':20,'note':'Varianti raggruppate; ripetizioni in copertina e retro mantenute. Prezzi finali stampati usati per gli sconti alle casse; nessuno sconto generale applicato automaticamente.'},
                   promotions=[
                       {'title':'Mercoledì: sconto 10% sulla spesa', 'page':1, 'text':'Riservato ai possessori Fidelity Card, comprese le offerte, nelle sedi indicate. Il mercoledì non si accettano buoni pasto. Lo sconto non viene applicato automaticamente alla stima.'},
                       {'title':'Acquista due prodotti petfood e ricevi un omaggio','page':19,'text':'Omaggio in cassa per l’animale; verificare disponibilità e condizioni nel punto vendita.'},
                       {'title':'Black Friday: 27, 28 e 29 novembre','page':20,'text':'Le offerte della sezione Black Friday valgono soltanto nelle tre giornate indicate. I limiti per scontrino sono disponibili nel punto vendita.'},
                       {'title':'Carta Dedicata a Te: coupon 15%','page':20,'text':'Coupon pari al 15% della spesa pagata con la carta, da spendere sulla spesa successiva. Verificare le condizioni nel punto vendita.'},
                       {'title':'Raccolta punti Aeternum','page':20,'text':'Dal 13 novembre 2026 al 31 gennaio 2027, regolamento nel punto vendita.'}])
    offers.write_catalog(catalog)
    with (ROOT / f'data/catalogo-{EDITION}.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=offers.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / f'data/flyer-regions-{EDITION}.json').write_text(json.dumps({p['id']:p['region'] for p in products},indent=2)+'\n')
    print(f'Catalogate {len(products)} offerte su 20 pagine. Black Friday: {sum(p["valid_from"]=="2026-11-27" for p in products)}; solo 1 dicembre: {sum(p["valid_from"]=="2026-12-01" for p in products)}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    compile_catalog(parser.parse_args().archive)
