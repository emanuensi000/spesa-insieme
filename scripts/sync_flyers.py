"""Controllo indipendente delle due sedi, snapshot persistente senza push automatici."""
import os
import hashlib
import json
import re
import shutil
from datetime import date,datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

from catalog_quality import validate_candidate
from store_config import STORES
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
    found=re.findall(r'\b(\d{1,2})\s+('+'|'.join(months)+r')(?:\s+(20\d{2}))?\b',text.casefold())
    found=list(dict.fromkeys(found))
    if len(found)!=2 or (year is None and not any(y for _,_,y in found)):
        raise ReviewRequired('Date o anno della nuova edizione mancanti o ambigui.')
    (d1,m1,y1),(d2,m2,y2)=found
    n1,n2=months.index(m1)+1,months.index(m2)+1
    start_year=int(y1) if y1 else int(y2)-(n1>n2) if y2 else year
    end_year=int(y2) if y2 else start_year+(n2<n1)
    start,end=date(start_year,n1,int(d1)),date(end_year,n2,int(d2))
    if not 0<=(end-start).days<=62:
        raise ReviewRequired('Intervallo della nuova edizione non plausibile.')
    return start.isoformat(),end.isoformat()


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
        quality=validate_candidate(products,flyer,previous.get('offers',[]))
        catalog.update(quality=quality,offers=products,completeness='automatic',reviewed_pages=[])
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
