"""Controllo indipendente delle due sedi, snapshot persistente senza push automatici."""
import json
import re
import shutil
from datetime import date,datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

import offers
import conad_flyers
from automatic_products import extract_pdf,page_blocks,ReviewRequired
from flyer_download import download_flyers
from publish_flyer import publish
from scheduled_flyers import append_env
from verify_interactive_catalog import verify
from apply_catalog_updates import apply,seal


def validity(text, year=None):
    months='gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split()
    year=year or datetime.now(ZoneInfo('Europe/Rome')).year
    found=re.findall(r'\b(\d{1,2})\s+('+'|'.join(months)+r')(?:\s+(20\d{2}))?\b',text.casefold())
    dates=sorted({date(int(y or year),months.index(m)+1,int(d)).isoformat() for d,m,y in found})
    if len(dates)<2 or (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days>62:
        raise ReviewRequired('Date della nuova edizione non riconosciute o ambigue: verificare prima di pubblicare.')
    return dates[0],dates[-1]


def sync_ipertriscount(public):
    public=Path(public);previous=offers.read_catalog(public/'data/offers.json')
    cards=offers.current_flyer_cards(offers.ROOT/'.cache/flyer-diagnostics')
    current=[offers.parse_flyer(offers.fetch(url),url,group_confirmed=True) for url in cards]
    old=previous.get('flyers',[])
    if len(current)==len(old) and all(any(f['id']==p.get('id') and f['pages']==p.get('pages') for p in old) for f in current):
        print('Ipertriscount: edizione già acquisita; nessuna immagine riscaricata.')
        return False
    with TemporaryDirectory() as temp:
        root=Path(temp);archive=root/'archive';staging=root/'public'
        (staging/'data').mkdir(parents=True)
        shutil.copy2(public/'data/offers.json',staging/'data/offers.json')
        shutil.copy2(public/'data/archived-offers.json',staging/'data/archived-offers.json')
        download_flyers(archive);publish(archive,staging)
        catalog=offers.read_catalog(staging/'data/offers.json');flyer=catalog['flyers'][0]
        import fitz
        with fitz.open(staging/flyer['local_pdf']) as document:
            first=' '.join(b[4] for b in page_blocks(document[0],ocr=True))
            flyer['valid_from'],flyer['valid_until']=validity(first)
            products=extract_pdf(document,flyer,ocr=True)
            if not products:raise ReviewRequired('Prodotti Triscount non leggibili: nuova edizione da revisionare.')
        catalog.update(offers=products,completeness='automatic',reviewed_pages=[])
        offers.write_catalog(catalog,staging/'data/offers.json');verify(staging/'data/offers.json')
        shutil.copytree(staging/'flyers',public/'flyers',dirs_exist_ok=True)
        shutil.copytree(staging/'data',public/'data',dirs_exist_ok=True)
    return True


def main():
    snapshot=offers.ROOT/'.cache/flyer-sync-output';report=[];failed=False
    with TemporaryDirectory() as temp:
        public=Path(temp)/'public';public.mkdir()
        for folder in ['data','flyers']:
            shutil.copytree(offers.ROOT/'public'/folder,public/folder)
        apply(snapshot,public)
        for key,sync in [('ipertriscount',sync_ipertriscount),('conad',conad_flyers.sync)]:
            try:
                changed=sync(public)
                report.append({'store':key,'status':'updated' if changed else 'unchanged'})
            except ReviewRequired as error:
                report.append({'store':key,'status':'needs_review','reason':str(error)})
                print(f'::warning::{key}: nuova edizione da revisionare; catalogo precedente conservato.')
            except offers.ProviderVerificationRequired as error:
                report.append({'store':key,'status':'deferred','reason':str(error)})
                print(f'::warning::{key}: verifica richiesta dalla fonte; controllo rinviato.')
            except HTTPError as error:
                deferred=error.code in {403,406,429};failed=failed or not deferred
                report.append({'store':key,'status':'deferred' if deferred else 'error','reason':f'HTTP {error.code}'})
                print(f"{key}: HTTP {error.code}; {'controllo rinviato' if deferred else 'errore'}.")
            except (ValueError,OSError,KeyError,RuntimeError) as error:
                failed=True;report.append({'store':key,'status':'error','reason':str(error)})
                print(f'Errore {key}: {error}')
        changed=any(r['status']=='updated' for r in report)
        if changed and not failed:
            for path in ['data/offers.json','data/conad-offers.json']:
                verify(public/path)
            snapshot.mkdir(parents=True,exist_ok=True)
            for folder in ['data','flyers']:
                shutil.copytree(public/folder,snapshot/folder,dirs_exist_ok=True)
            seal(snapshot)
    directory=offers.ROOT/'.cache/flyer-sync-report';directory.mkdir(parents=True,exist_ok=True)
    offers.write_catalog({'checked_at':offers.now(),'stores':report},directory/'report.json')
    append_env('GITHUB_OUTPUT','downloaded='+str(changed and not failed).lower())
    labels={'updated':'Nuova edizione acquisita e prodotti aggiornati','unchanged':'Edizione già acquisita; nessun riscaricamento','needs_review':'Nuova edizione non leggibile: revisione manuale necessaria; catalogo conservato','deferred':'Controllo rinviato dalla fonte; catalogo conservato','error':'Errore: nessun nuovo snapshot pubblicato'}
    append_env('GITHUB_STEP_SUMMARY','## Controllo volantini · ore 08:00 Europe/Rome\n'+'\n'.join(f"- **{r['store']}**: {labels[r['status']]}" for r in report)+'\n\nEstrazioni automatiche parziali: verificare i dati sulla pagina originale. GitHub può avviare la schedule con ritardo. Snapshot persistente in cache e artefatti, senza push su main.')
    if failed:raise SystemExit(1)


if __name__=='__main__':main()
