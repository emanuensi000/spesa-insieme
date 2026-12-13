"""Applica snapshot di cataloghi senza scrivere sui sorgenti del repository."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import offers

DATA={'data/offers.json','data/conad-offers.json','data/archived-offers.json','data/refresh-status.json'}


def seal(root):
    root=Path(root);files={}
    for path in root.rglob('*'):
        if not path.is_file():continue
        name=path.relative_to(root).as_posix()
        if name in DATA or re.fullmatch(r'flyers/[a-z0-9-]+/(?:page-\d{2}\.jpg|volantino\.pdf)',name):
            files[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    offers.write_catalog({'files':files},root/'snapshot.json')


def same_editions(old,new,public,files):
    old_flyers,new_flyers=old.get('flyers',[]),new.get('flyers',[])
    if len(old_flyers)!=len(new_flyers):
        return False
    for previous,current in zip(old_flyers,new_flyers):
        if previous.get('pages')!=current.get('pages'):
            return False
        previous_assets,current_assets=previous.get('local_pages',[]),current.get('local_pages',[])
        if len(previous_assets)!=len(current_assets):
            return False
        for before,after in zip(previous_assets,current_assets):
            path=public/before
            after_hash=files.get(after.removeprefix('./'))
            if not after_hash or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=after_hash:
                return False
    return True


def apply(snapshot,public):
    snapshot,public=Path(snapshot),Path(public)
    manifest=snapshot/'snapshot.json'
    if not manifest.exists():return
    files=json.loads(manifest.read_text(encoding='utf-8'))['files']
    for name,digest in files.items():
        if name not in DATA and not re.fullmatch(r'flyers/[a-z0-9-]+/(?:page-\d{2}\.jpg|volantino\.pdf)',name):
            raise ValueError('Percorso snapshot non consentito.')
        if hashlib.sha256((snapshot/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Checksum snapshot non valido.')
    prior_report=offers.read_catalog(public/'data/refresh-status.json')
    for name in DATA-{'data/archived-offers.json','data/refresh-status.json'}:
        if name not in files:continue
        new=offers.read_catalog(snapshot/name);old=offers.read_catalog(public/name)
        if name=='data/conad-offers.json' and new.get('geometry_version',0)<old.get('geometry_version',0):continue
        if old.get('completeness')=='reviewed' and same_editions(old,new,public,files):
            continue
        if old.get('discovered_at','')>new.get('discovered_at',''):continue
        for flyer in new.get('flyers',[]):
            for asset in [*flyer.get('local_pages',[]),*([flyer['local_pdf']] if flyer.get('local_pdf') else [])]:
                if asset.removeprefix('./') not in files:
                    raise ValueError('Snapshot privo di una risorsa del catalogo.')
        if any(p.get('photo_path') and p['photo_path'].removeprefix('./') not in files for p in new.get('offers',[])):
            raise ValueError('Snapshot privo di una foto prodotto.')
        shutil.copy2(snapshot/name,public/name)
    if 'data/refresh-status.json' in files:
        report=offers.read_catalog(snapshot/'data/refresh-status.json')
        if prior_report.get('checked_at','')>report.get('checked_at',''):
            report=prior_report
        today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
        for row in report.get('stores',[]):
            if row.get('store') not in {'ipertriscount','conad'}:continue
            name='data/conad-offers.json' if row['store']=='conad' else 'data/offers.json'
            path=public/name
            if not path.exists():continue
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if row.get('version')!=digest:
                # A reviewed/newer source catalog took precedence. Never publish a
                # successful request with a digest for bytes that were not installed.
                old=next((r for r in prior_report.get('stores',[]) if r.get('store')==row['store']),{})
                row.update(status='needs_review',reason='Snapshot non applicato: conservato il catalogo più recente o revisionato.',
                           version=digest,last_successful_check=old.get('last_successful_check'),last_content_update=old.get('last_content_update'),
                           added=None,modified=None,discarded=None)
            data=offers.read_catalog(path).get('offers',[])
            row.update(validated=len(data),visible=sum(p.get('valid_from','')<=today<=p.get('valid_until','') for p in data),
                       expired=sum(p.get('valid_until','')<today for p in data),future=sum(p.get('valid_from','')>today for p in data))
        if report.get('stores'):
            good=[r for r in report['stores'] if r.get('status') in {'updated','unchanged'}]
            report['status']='FAILED' if not good else 'PARTIAL_SUCCESS' if len(good)<len(report['stores']) else 'SUCCEEDED' if any(r['status']=='updated' for r in good) else 'NO_CHANGES'
        offers.write_catalog(report,public/'data/refresh-status.json')
    history='data/archived-offers.json'
    if history in files:
        old=offers.read_catalog(public/history);new=offers.read_catalog(snapshot/history)
        seen={json.dumps(p,sort_keys=True) for p in old.get('offers',[])}
        old.setdefault('offers',[]).extend(p for p in new.get('offers',[]) if json.dumps(p,sort_keys=True) not in seen)
        old['local_pages']=sorted(set(old.get('local_pages',[]))|set(new.get('local_pages',[])))
        offers.write_catalog(old,public/history)
    for name in files:
        if name.startswith('flyers/'):
            destination=public/name;destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(snapshot/name,destination)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('snapshot');parser.add_argument('public')
    args=parser.parse_args();apply(args.snapshot,args.public)
