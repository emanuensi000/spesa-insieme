"""Controllo indipendente delle due sedi, snapshot persistente senza push automatici."""
import hashlib
import json
import re
from catalog_quality import validate_candidate
from store_config import STORES
import os
import shutil
from datetime import date,datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

import offers
import conad_flyers
from automatic_products import extract_pdf,page_blocks,printed_periods,ReviewRequired,EXTRACTION_VERSION,PERIOD,DAY
from flyer_download import download_flyers
from publish_flyer import install_flyer
from scheduled_flyers import append_env
from verify_interactive_catalog import verify,write_verified
from apply_catalog_updates import apply,seal
from ipertriscount_ocr import apply_reviewed_periods


def validity(text, year=None):
    today=datetime.now(ZoneInfo('Europe/Rome')).date() if year is None else date(year, 7, 1)
    normalized = " ".join(text.casefold().split())
    if re.search(DAY, PERIOD.sub("", normalized)):
        raise ReviewRequired("Date della nuova edizione ambigue.")
    periods=printed_periods(normalized,today)
    if year is None and not re.search(r"\b20\d{2}\b",text):
        raise ReviewRequired("Anno della nuova edizione mancante.")
    if not periods:
        raise ReviewRequired('Date della nuova edizione non riconosciute.')
    return tuple(value.isoformat() for value in min(periods, key=lambda pair: abs((pair[0]-today).days)))


def page_hashes(flyer):
    return [item['sha256'] for item in flyer.get('files',[]) if item['path'].startswith('page-')]


def same_images(current, candidate, public):
    if current['id'] != candidate['id'] or current['pages'] != candidate['pages']:
        return False
    known = page_hashes(current) or [hashlib.sha256((public/asset).read_bytes()).hexdigest() for asset in current['local_pages']]
    return known == page_hashes(candidate)


def sync_ipertriscount(public):
    import fitz
    public=Path(public);path=public/'data/offers.json'
    previous=offers.read_catalog(path)
    current,products,promotions=[],[],[]
    problems=[]
    today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    with TemporaryDirectory() as temp:
        archive=Path(temp)/'archive'
        manifest=download_flyers(archive)
        for candidate in manifest['flyers']:
            prior=next((f for f in previous.get('flyers',[]) if same_images(f,candidate,public)),None)
            if prior and (previous.get('completeness')=='reviewed' or prior.get('extraction_version')==EXTRACTION_VERSION):
                current.append(prior)
                products.extend(p for p in previous.get('offers',[]) if p.get('flyer_url')==prior['url'] and (not prior.get('local_pages') or p.get('local_page') in prior['local_pages']))
                promotions.extend(p for p in previous.get('promotions',[]) if p.get('flyer_url',previous['flyers'][0]['url'])==prior['url'])
                continue
            try:
                flyer=install_flyer(archive,public,candidate)
                from flyer_pdf import image_pdf
                # Extract coordinates from the same images that users tap in the app.
                image_document=bytes(image_pdf([public/p for p in flyer['local_pages']]))
                with fitz.open(stream=image_document,filetype='pdf') as document:
                    try:
                        flyer['valid_from'],flyer['valid_until']=validity(candidate['store_group'])
                    except ReviewRequired:
                        cover=' '.join(b[4] for b in page_blocks(document[0],ocr=True))
                        flyer['valid_from'],flyer['valid_until']=validity(cover)
                    flyer['store_group']=offers.TARGET_STORE
                    flyer['store_id']='ipertriscount-17'
                    flyer['extraction_version']=EXTRACTION_VERSION
                    if flyer['valid_until'] < today:
                        continue
                    extracted=extract_pdf(document,flyer,ocr=True)
                apply_reviewed_periods(flyer,extracted)
                flyer['quality']=validate_candidate(extracted,flyer)
                current.append(flyer)
                products.extend(extracted)
            except (ValueError,OSError) as error:
                problems.append(str(error))
        if problems:
            print('::warning::Ipertriscount: '+'; '.join(problems))
        conad_flyers.keep_active_editions(previous,current,products,today)
        if not current:
            raise ReviewRequired('; '.join(problems) or 'Nessuna edizione corrente acquisita.')
        if current==previous.get('flyers'):
            if problems:
                raise ReviewRequired('; '.join(problems))
            return False
        catalog={**previous,'flyers':current,'offers':products,'promotions':promotions,'discovered_at':manifest['downloaded_at'],
                 'completeness':'automatic','reviewed_pages':[]}
        write_verified(catalog,path)
        conad_flyers.archive_previous(previous,public)
    return True


def main():
    snapshot=offers.ROOT/'.cache/flyer-sync-output';report=[];failed=False
    with TemporaryDirectory() as temp:
        public=Path(temp)/'public';public.mkdir()
        for folder in ['data','flyers']:
            shutil.copytree(offers.ROOT/'public'/folder,public/folder)
        apply(snapshot,public)
        before={key:offers.read_catalog(public/'data'/name) for key,name in [('ipertriscount','offers.json'),('conad','conad-offers.json')]}
        prior_path=public/'data/refresh-status.json'
        prior=json.loads(prior_path.read_text()) if prior_path.exists() else {}
        prior_stores={r['store']:r for r in prior.get('stores',[])}
        for key,sync in [('ipertriscount',sync_ipertriscount),('conad',conad_flyers.sync)]:
            try:
                store_id='conad-010154' if key=='conad' else 'ipertriscount-17'
                if not STORES[store_id]['enabled']:
                    report.append({'store':key,'status':'disabled'})
                    continue
                changed=sync(public)
                if changed=='needs_review':
                    report.append({'store':key,'status':'needs_review','reason':'Nuovo PDF ufficiale scaricato e sfogliabile; estrazione prodotti insufficiente. Nessun prezzo inventato.'})
                else:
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
        for path in ['data/offers.json','data/conad-offers.json']:
            verify(public/path)
        snapshot.mkdir(parents=True,exist_ok=True)
        for folder in ['data','flyers']:
            shutil.copytree(public/folder,snapshot/folder,dirs_exist_ok=True)
        seal(snapshot)
    directory=offers.ROOT/'.cache/flyer-sync-report';directory.mkdir(parents=True,exist_ok=True)
    successful=[r for r in report if r['status'] in {'updated','unchanged'}]
    status=('PARTIAL_SUCCESS' if len(successful)==1 else 'FAILED' if not successful else 'SUCCEEDED' if changed else 'NO_CHANGES')
    result={'checked_at':offers.now(),'request_id':os.environ.get('REFRESH_REQUEST_ID',''), 'run_id':os.environ.get('GITHUB_RUN_ID'), 'status':status,'stores':report}
    for row in report:
        name='conad-offers.json' if row['store']=='conad' else 'offers.json'
        data=offers.read_catalog(snapshot/'data'/name)
        today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
        prior_store=prior_stores.get(row['store'],{})
        row['last_attempt']=result['checked_at']
        row['last_successful_check']=result['checked_at'] if row['status'] in {'updated','unchanged'} else prior_store.get('last_successful_check')
        row['last_content_update']=result['checked_at'] if row['status']=='updated' else prior_store.get('last_content_update')
        old={p['id']:p for p in before[row['store']].get('offers',[])}
        new={p['id']:p for p in data.get('offers',[])}
        row.update(added=len(new.keys()-old.keys()),modified=sum(old[k]!=new[k] for k in old.keys()&new.keys()),expired=sum(p['valid_until']<today for p in new.values()),future=sum(p['valid_from']>today for p in new.values()),discarded=None)
        row.update(version=hashlib.sha256((snapshot/'data'/name).read_bytes()).hexdigest(),validated=len(data.get('offers',[])),visible=sum(p['valid_from']<=today<=p['valid_until'] for p in data.get('offers',[])))
    offers.write_catalog(result,directory/'report.json')
    offers.write_catalog(result,snapshot/'data/refresh-status.json')
    seal(snapshot)
    append_env('GITHUB_OUTPUT','downloaded=true')
    labels={'updated':'Nuova edizione acquisita e prodotti aggiornati','unchanged':'Edizione già acquisita; nessun riscaricamento','needs_review':'Nuova edizione non leggibile: revisione manuale necessaria; catalogo conservato','deferred':'Controllo rinviato dalla fonte; catalogo conservato','disabled':'Sede disabilitata in configurazione','error':'Errore: ultimo snapshot valido conservato'}
    append_env('GITHUB_STEP_SUMMARY','## Controllo volantini · 00:17, 06:17, 12:17, 18:17 Europe/Rome\n'+'\n'.join(f"- **{r['store']}**: {labels[r['status']]}" for r in report)+'\n\nEstrazioni automatiche parziali: verificare i dati sulla pagina originale. GitHub può avviare la schedule con ritardo. Snapshot persistente in cache e artefatti, senza push su main.')
    print(json.dumps(result,ensure_ascii=False))
    # Workflow success means a diagnostic snapshot is ready; result.status is the import outcome.


if __name__=='__main__':main()
