"""Archivio scaricabile della sede Casal Bertone; non modifica il catalogo revisionato."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import offers
from flyer_pdf import image_pdf


def image_extension(data):
    if data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
        return '.jpg'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return '.webp'
    raise ValueError('La pagina scaricata non è un JPEG, PNG o WebP valido (possibile risposta HTML).')


def download_flyers(output):
    output = Path(output).resolve()
    # Il comando archivio non può usare la directory pubblica come destinazione.
    public = (offers.ROOT / 'public').resolve()
    if output == public or public in output.parents or output in public.parents:
        raise ValueError('Usa una cartella archivio separata dalla directory pubblica.')
    cards = offers.current_flyer_cards(output.parent / 'flyer-diagnostics')
    if len(cards) > 5:
        raise ValueError('Troppi volantini nella card della sede: verifica manuale richiesta.')
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {'schema_version': 1, 'target_store': offers.TARGET_STORE,
                'store_url': 'https://www.ipertriscount.it' + offers.TARGET_STORE_PATH,
                'listing_url': offers.SOURCE, 'downloaded_at': offers.now(), 'flyers': []}
    staged = []
    with TemporaryDirectory(prefix='casal-bertone-', dir=output.parent) as temporary:
        for url, label in sorted(cards.items()):
            flyer = offers.parse_flyer(offers.fetch(url), url, group_confirmed=True)
            # La pagina negozio usa il link ufficiale ?view=flyer&id=... . Se le
            # immagini sono esattamente quelle revisionate, mantieni il riferimento
            # canonico già usato dal catalogo e annota il link effettivo della fonte.
            for known in offers.read_catalog().get('flyers', []):
                if known.get('id') == flyer['id'] and known.get('pages') == flyer['pages'] and known.get('url') != flyer['url']:
                    flyer['source_detail_url'] = flyer['url']
                    flyer['url'] = known['url']
                    break
            flyer['store_group'] = label
            if len(flyer['pages']) > 99:
                raise ValueError('Numero di pagine anomalo: verifica manuale richiesta.')
            folder = Path(temporary) / flyer['id']
            folder.mkdir()
            files, pages = [], []
            for index, source in enumerate(flyer['pages'], 1):
                data = offers.fetch_bytes(source, limit=10_000_000, accept='image/*')
                extension = image_extension(data)
                path = folder / f'page-{index:02d}.jpg'
                if extension == '.jpg':
                    path.write_bytes(data)
                else:
                    from PIL import Image
                    with Image.open(BytesIO(data),formats=('PNG','WEBP')) as image:
                        image.convert('RGB').save(path,quality=92)
                    data = path.read_bytes()
                pages.append(path)
                files.append({'path': path.name, 'source_url': source, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
            pdf = None
            if flyer.get('pdf_url'):
                try:
                    candidate = offers.fetch_bytes(flyer['pdf_url'], limit=40_000_000, accept='application/pdf')
                    if candidate.startswith(b'%PDF-') and b'%%EOF' in candidate[-1024:]:
                        pdf = candidate
                except (OSError, ValueError):
                    pass
            if pdf is not None:
                flyer['pdf_note'] = 'PDF scaricato dal collegamento ufficiale.'
            elif all(page.suffix == '.jpg' for page in pages):
                pdf = bytes(image_pdf(pages))
                flyer['pdf_note'] = 'PDF assemblato localmente dalle immagini JPEG ufficiali, senza ricompressione; PDF remoto non disponibile o non valido.'
            else:
                flyer['pdf_note'] = 'PDF remoto non disponibile; consultare le pagine immagine scaricate.'
            if pdf is not None:
                (folder / 'volantino.pdf').write_bytes(pdf)
                files.append({'path': 'volantino.pdf', 'size': len(pdf), 'sha256': hashlib.sha256(pdf).hexdigest()})
            # Gli ID del sito vengono riutilizzati: l'hash distingue edizioni differenti.
            fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]
            edition = f"{flyer['id']}-{fingerprint}"
            flyer.update(archive_folder=edition, files=files)
            manifest['flyers'].append(flyer)
            staged.append((folder, edition, files))
        output.mkdir(parents=True, exist_ok=True)
        for folder, edition, files in staged:
            destination = output / edition
            if destination.exists():
                for item in files:
                    if hashlib.sha256((destination / item['path']).read_bytes()).hexdigest() != item['sha256']:
                        raise ValueError('Un archivio esistente non corrisponde ai checksum: nessuna sovrascrittura.')
            else:
                folder.rename(destination)
        offers.write_catalog(manifest, output / 'manifest.json')
        (output / 'LEGGIMI.txt').write_text(
            'Volantini Ipertriscount - Casal Bertone, Via di Portonaccio 72.\n'
            'manifest.json contiene fonte, sede, pagine e checksum. Ogni cartella contiene le immagini e, quando disponibile, volantino.pdf.\n'
            'Il PDF può essere assemblato dalle immagini ufficiali: vedere pdf_note nel manifest.\n'
            'Questo scarico non trascrive i prodotti e non sostituisce il catalogo pubblicato nell’app.\n', encoding='utf-8')
    print(f"Scaricati {len(manifest['flyers'])} volantini, {sum(len(f['pages']) for f in manifest['flyers'])} pagine per {offers.TARGET_STORE}.")
    print(f'Archivio: {output}')
    return manifest
