"""Solo i volantini ufficiali della sede Conad 010154, Via Alberto Pollio 50."""
import hashlib
import json
import re
import shutil
import time
from urllib.error import HTTPError, URLError
from email.utils import parsedate_to_datetime
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse, parse_qs
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from catalog_quality import validate_candidate
from store_config import STORES
import offers
from automatic_products import extract_pdf,ReviewRequired
from conad_geometry import VERSION as GEOMETRY_VERSION

STORE='Spazio Conad · Via Alberto Pollio 50, Roma'
STORE_URL=STORES['conad-010154']['landing_url']
REQUESTED='Spazio-Conad-Fascia3-Bis'


def get(url, accept='text/html', limit=50_000_000):
    parsed=urlparse(url)
    if parsed.scheme!='https' or parsed.hostname!='www.conad.it' or parsed.username or parsed.password:
        raise ValueError('Fonte Conad non consentita.')
    request=Request(url,headers={'Accept':accept,'User-Agent':'OrganAIzer/0.3 (+https://github.com/emanuensi000/spesa-insieme)'})
    for attempt in range(3):
        delay=2**attempt
        try:
            with urlopen(request,timeout=35) as response:
                final=urlparse(response.url)
                if final.hostname!='www.conad.it' or final.scheme!='https':
                    raise ValueError('Reindirizzamento Conad fuori dominio HTTPS.')
                content_type=response.headers.get('Content-Type','').split(';')[0].lower()
                if accept=='application/pdf' and content_type not in {'application/pdf','application/octet-stream'}:
                    raise ValueError('Content-Type Conad inatteso: non è un PDF.')
                data=response.read(limit+1)
                expected=response.headers.get('Content-Length')
                if len(data)>limit or (expected and int(expected)!=len(data)):
                    raise ValueError('Risorsa Conad troppo grande o incompleta.')
                return data
        except HTTPError as error:
            if error.code not in {429,500,502,503,504} or attempt==2:raise
            retry=error.headers.get('Retry-After') if error.headers else None
            if retry:
                try:delay=max(delay,int(retry))
                except ValueError:delay=max(delay,(parsedate_to_datetime(retry)-datetime.now(ZoneInfo('UTC'))).total_seconds())
                if delay>60:raise
        except (URLError,TimeoutError,ConnectionError):
            if attempt==2:raise
        time.sleep(delay)
    raise ValueError('Download Conad non completato.')


def date_at(value):
    return datetime.fromtimestamp(value/1000,ZoneInfo('Europe/Rome')).date().isoformat()


def store_flyers(html, today=None):
    offers.require_accessible_page(html)
    today=today or datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    tree=offers.Tree(html);candidates=[]
    for node in tree.root.walk():
        if 'data-flyers' not in node.attrs:
            continue
        for flyer in json.loads(node.attrs['data-flyers']):
            url=flyer.get('link',{}).get('href','');parsed=urlparse(url)
            if parsed.hostname!='www.conad.it' or parsed.scheme!='https' or parse_qs(parsed.query).get('anacanId')!=['010154']:
                continue
            if flyer.get('promotions')!='promozioni-nazionali' or flyer.get('flyerFormat')!='pdf':
                continue
            start,end=date_at(flyer['validFrom']),date_at(flyer['validTo'])
            if end < today:
                continue
            candidates.append({**flyer,'valid_from':start,'valid_until':end,'url':url})
    if not candidates:
        raise offers.FlyerNotFound('Nessun volantino nazionale corrente o in arrivo per Conad 010154.')
    # Prima quello corrente; in caso di sovrapposizione conserva quello richiesto.
    candidates.sort(key=lambda f:(f['valid_from']>today,f['slug']!=REQUESTED,f['valid_from']))
    return candidates[0]


def sync(public, *, html=None, pdf=None, today=None):
    public=Path(public);path=public/'data/conad-offers.json'
    data=store_flyers(html if html is not None else get(STORE_URL).decode('utf-8'),today)
    previous=offers.read_catalog(path)
    revision=hashlib.sha256((data['pdfUrl']+str(data.get('lastModified'))).encode()).hexdigest()
    same_edition=previous.get('source_revision')==revision
    if same_edition and previous.get('geometry_version')==GEOMETRY_VERSION:
        print('Conad 010154: edizione già acquisita; nessun PDF riscaricato.')
        return False
    stored_pdf=previous.get('flyers',[{}])[0].get('local_pdf','')
    reusable=public/stored_pdf if re.fullmatch(r'\./flyers/[a-z0-9-]+/volantino\.pdf',stored_pdf) else None
    binary=pdf if pdf is not None else reusable.read_bytes() if same_edition and reusable and reusable.exists() else get(data['pdfUrl'],'application/pdf')
    if not binary.startswith(b'%PDF-'):
        offers.require_accessible_page(binary.decode('utf-8',errors='replace'))
        raise ValueError('Conad non ha restituito un PDF valido.')
    import fitz
    pdf_sha256=hashlib.sha256(binary).hexdigest();digest=pdf_sha256[:16]
    folder='conad-010154-'+digest
    with fitz.open(stream=binary,filetype='pdf') as document:
        if not 1<=len(document)<=99:
            raise ValueError('Numero di pagine Conad non previsto.')
        prefix='./flyers/'+folder
        pages=[f"{data['url']}#pagina-{n}" for n in range(1,len(document)+1)]
        flyer={'id':folder,'title':data['title'],'url':data['url'],'store_group':STORE,'store_id':'conad-010154','pdf_sha256':pdf_sha256,
            'valid_from':data['valid_from'],'valid_until':data['valid_until'],'pages':pages,
            'local_pages':[f'{prefix}/page-{n:02d}.jpg' for n in range(1,len(document)+1)],'local_pdf':prefix+'/volantino.pdf'}
        products=extract_pdf(document,flyer)
        quality=validate_candidate(products,flyer,previous.get('offers',[]))
        if not products:
            raise ReviewRequired('Nessun prodotto Conad riconosciuto: catalogo precedente conservato.')
        if any(not p.get('photo_region') or not p.get('touch_regions') for p in products):
            raise ReviewRequired('Immagini Conad non tutte associate ai prodotti: nuova edizione da revisionare, senza ritagli dei soli prezzi.')
        from conad_geometry import write_product_photos
        write_product_photos(document,products,public,pdf_sha256)
        with TemporaryDirectory() as temp:
            staging=Path(temp)/folder;staging.mkdir()
            (staging/'volantino.pdf').write_bytes(binary)
            for index,page in enumerate(document):
                page.get_pixmap(matrix=fitz.Matrix(1200/page.rect.width,1200/page.rect.width),alpha=False).save(staging/f'page-{index+1:02d}.jpg',jpg_quality=85)
            destination=public/'flyers'/folder
            shutil.copytree(staging,destination,dirs_exist_ok=True)
        catalog={'schema_version':1,'target_store':STORE,'store_group':STORE,'source_revision':revision,'geometry_version':GEOMETRY_VERSION,'discovered_at':offers.now(),
            'quality':quality,'flyers':[flyer],'offers':products,'completeness':'automatic','reviewed_pages':[], 'promotions':[]}
        archive_previous(previous,public,products if same_edition else None)
        offers.write_catalog(catalog,path)
    print(f'Conad 010154: {len(products)} prodotti letti automaticamente, {len(pages)} pagine.')
    return True


def archive_previous(previous,public,geometry=None):
    path=Path(public)/'data/archived-offers.json'
    history=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'offers':[],'local_pages':[]}
    signature=lambda p:json.dumps(p,sort_keys=True)
    seen={signature(p) for p in history['offers']}
    history['offers'].extend(p for p in previous.get('offers',[]) if signature(p) not in seen)
    corrected={p['id']:p for p in geometry or []}
    for product in history['offers']:
        new=corrected.get(product.get('id'))
        if new and product.get('local_page')==new.get('local_page'):
            for key in ['photo_path','photo_region']:product[key]=new[key]
    if geometry:
        def identity(p):return tuple(json.dumps(p.get(k),sort_keys=True) for k in ['id','name','brand','size','price','valid_from','valid_until','conditions','local_page'])
        live={identity(p) for p in geometry};unique=set();kept=[]
        for product in history['offers']:
            new=corrected.get(product.get('id'))
            if new and product.get('local_page')==new.get('local_page'):
                key=identity(product)
                if key in live or key in unique:continue
                unique.add(key)
            kept.append(product)
        history['offers']=kept
    history['local_pages']=sorted(set(history['local_pages'])|{p['local_page'] for p in previous.get('offers',[]) if p.get('local_page')}|{p['photo_path'] for p in history['offers'] if p.get('photo_path')})
    offers.write_catalog(history,path)


if __name__=='__main__':
    sync(offers.ROOT/'public')
