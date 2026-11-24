"""Compila l'edizione 20001 (13–23 novembre 2026) dalle fonti locali verificate."""
import csv
import hashlib
import json
from pathlib import Path

import offers
from flyer_regions_20001 import page_regions
from flyer_pdf import image_pdf

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "./flyers/20001-20261112"




def main():
    flyer = json.loads((ROOT / 'data/flyer-20001.json').read_text(encoding='utf-8'))
    if (flyer['id'] != '20001' or flyer['store_group'] != offers.GROUP
            or len(flyer['pages']) != 20
            or any(f'/20001/20261112080058-page_{n:02d}.jpg' not in url
                   for n, url in enumerate(flyer['pages'], 1))):
        raise ValueError("La trascrizione richiede esclusivamente l'edizione 20001 verificata.")
    boxes, positions, rows, products = page_regions(), {}, [], []
    for line, text in enumerate((ROOT / 'data/catalogo-20001.txt').read_text(encoding='utf-8').splitlines(), 1):
        if not text or text.startswith('#'):
            continue
        fields = text.split('|')
        if len(fields) not in (6, 7):
            raise ValueError(f'Riga {line}: numero di campi inatteso')
        page, brand, name, size, price, category = fields[:6]
        conditions = fields[6] if len(fields) == 7 else ''
        special = conditions.startswith('SOLO23;')
        if special:
            conditions = 'Solo lunedì 23 novembre 2026; ' + conditions.removeprefix('SOLO23; ')
        unit = f"{price.replace('.', ',')} €/kg" if size == 'al kg' else f"{price.replace('.', ',')} €/100 g" if size == '100 g' else ''
        row = dict(zip(offers.COLUMNS, [flyer['url'], offers.GROUP, page, name, brand, size, price, unit, category,
                                       '2026-11-23' if special else '2026-11-13', '2026-11-23', conditions]))
        product = offers.validate_row(row, flyer, line)
        page = int(page)
        position = positions.get(page, 0)
        product.update(region=boxes[page][position], local_page=f'{FOLDER}/page-{page:02d}.jpg')
        positions[page] = position + 1
        rows.append(row)
        products.append(product)
    if len({p['id'] for p in products}) != len(products):
        raise ValueError('Offerte duplicate')
    if positions != {page: len(regions) for page, regions in boxes.items()}:
        raise ValueError(f'Ritagli e trascrizione non corrispondono: {positions}')
    flyer.update(local_pages=[f'{FOLDER}/page-{n:02d}.jpg' for n in range(1,21)], local_pdf=f'{FOLDER}/volantino.pdf')
    folder = ROOT / 'public' / FOLDER.removeprefix('./')
    (folder / 'volantino.pdf').write_bytes(image_pdf([ROOT / 'public' / p.removeprefix('./') for p in flyer['local_pages']]))
    manifest = {key: flyer[key] for key in ['url', 'pdf_url', 'listing_url', 'store_group', 'valid_from', 'valid_until']}
    manifest['pdf_note'] = 'PDF assemblato localmente dalle 20 immagini JPEG ufficiali senza ricompressione; il download PDF del sito ha restituito una pagina HTML di verifica.'
    manifest['files'] = [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                         for p in sorted(folder.iterdir()) if p.suffix in ['.jpg', '.pdf']]
    (folder / 'source.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (ROOT / 'data/catalogo-20001.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=offers.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / 'data/flyer-regions-20001.json').write_text(json.dumps({p['id']: p['region'] for p in products}, indent=2) + '\n', encoding='utf-8')
    catalog = dict(schema_version=1, store_group=offers.GROUP, discovered_at=offers.now(), imported_at=offers.now(),
                   completeness='reviewed', reviewed_pages=list(range(1,21)), flyers=[flyer], offers=products,
                   analysis={'method': 'Trascrizione visiva delle 20 pagine ufficiali con controllo di prezzi, formati e condizioni',
                             'pages_reviewed': 20, 'product_pages': list(range(1,21)), 'initiative_pages': [7,18,19,20],
                             'note': 'Varianti della stessa offerta raggruppate; ripetizioni in copertina e sul retro conservate con la propria pagina di origine.'},
                   promotions=[
                       {'title': 'Mercoledì: sconto 10% sulla spesa, comprese le offerte', 'text': 'Riservato ai possessori Fidelity Card nei tre punti vendita indicati. Il mercoledì non si accettano buoni pasto. Lo sconto non è applicato automaticamente ai prezzi della lista.', 'page': 1},
                       {'title': 'Acquista 2 prodotti petfood e ricevi un omaggio', 'text': 'Omaggio in cassa per il tuo animale; verificare disponibilità e condizioni nel punto vendita.', 'page': 19},
                       {'title': 'Raccolta punti Aeternum', 'text': 'Dal 13 novembre 2026 al 31 gennaio 2027 per i possessori Fidelity Card; lunedì punti doppi. Regolamento nel punto vendita.', 'page': 20},
                       {'title': 'Carta Dedicata a Te: coupon del 15%', 'text': 'Coupon pari al 15% della spesa pagata con Carta Dedicata a Te, da spendere sulla spesa successiva. Verificare condizioni nel punto vendita.', 'page': 20},
                   ])
    offers.write_catalog(catalog)
    print(f'Catalogo 20001: {len(products)} offerte, 20 pagine e PDF offline.')


if __name__ == '__main__':
    main()
