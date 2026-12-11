"""Integra un archivio verificato nella build, conservando le offerte storiche."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

import offers


def install_flyer(archive, public, flyer):
    flyer = dict(flyer)
    folder = flyer['archive_folder']
    if not re.fullmatch(r'\d+-[a-f0-9]{16}', folder):
        raise ValueError('Cartella edizione non valida.')
    for item in flyer['files']:
        if not re.fullmatch(r'page-\d{2}\.jpg|volantino\.pdf', item['path']):
            raise ValueError('Formato file non supportato nella pubblicazione.')
        if hashlib.sha256((archive / folder / item['path']).read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('Checksum archivio non valido.')
    prefix = './flyers/' + folder
    flyer['local_pages'] = [f'{prefix}/page-{n:02d}.jpg' for n in range(1, len(flyer['pages']) + 1)]
    files = {item['path'] for item in flyer['files']}
    if any(Path(path).name not in files for path in flyer['local_pages']):
        raise ValueError('Archivio incompleto.')
    if 'volantino.pdf' in files:
        flyer['local_pdf'] = prefix + '/volantino.pdf'
    destination = public / 'flyers' / folder
    shutil.copytree(archive / folder, destination, dirs_exist_ok=True)
    return flyer


def publish(archive, public):
    archive, public = Path(archive), Path(public)
    manifest = json.loads((archive / 'manifest.json').read_text())
    if manifest['target_store'] != offers.TARGET_STORE or len(manifest['flyers']) != 1:
        raise ValueError('La pubblicazione richiede un solo volantino verificato di Casal Bertone.')
    flyer = install_flyer(archive, public, manifest['flyers'][0])
    catalog_path = public / 'data/offers.json'
    catalog = offers.read_catalog(catalog_path)
    previous = catalog.get('flyers', [])
    unchanged = len(previous) == 1 and all(previous[0].get(key) == flyer.get(key) for key in ('url', 'pages'))
    if unchanged:
        image_hashes = lambda value: {item['path']:item['sha256'] for item in value.get('files',[]) if item['path'].startswith('page-')}
        old_hashes = image_hashes(previous[0])
        if old_hashes and old_hashes != image_hashes(flyer):
            unchanged = False
    if not unchanged:
        history_path = public / 'data/archived-offers.json'
        history = json.loads(history_path.read_text())
        old = catalog.get('offers', [])
        existing = {json.dumps(item, sort_keys=True) for item in history['offers']}
        history['offers'].extend(item for item in old if json.dumps(item, sort_keys=True) not in existing)
        history['local_pages'] = sorted(set(history['local_pages']) | {item['local_page'] for item in old if item.get('local_page')})
        offers.write_catalog(history, history_path)
        catalog.update(offers=[], promotions=[], completeness='partial', reviewed_pages=[], imported_at=None, analysis=None)
    else:
        for key in ('valid_from', 'valid_until'):
            if key in previous[0]:
                flyer[key] = previous[0][key]
        # Il PDF ufficiale può cambiare byte senza cambiare le pagine: conserva
        # le aree già revisionate, aggiornando soltanto i riferimenti locali.
        for product in catalog.get('offers', []):
            product['local_page'] = flyer['local_pages'][product['page'] - 1]
            product['store_group'] = flyer['store_group']
    catalog.update(flyers=[flyer], store_group=flyer['store_group'], discovered_at=manifest['downloaded_at'])
    offers.write_catalog(catalog, catalog_path)
    print(f"Volantino pubblicato nella build: {flyer['title']} ({len(flyer['pages'])} pagine).")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--public', required=True, type=Path)
    args = parser.parse_args()
    publish(args.archive, args.public)
