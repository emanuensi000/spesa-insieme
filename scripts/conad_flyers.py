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
from automatic_products import extract_pdf,ReviewRequired,EXTRACTION_VERSION
from conad_geometry import VERSION as GEOMETRY_VERSION
from verify_interactive_catalog import write_verified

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


def store_flyers(html, today=None, *, all_editions=False):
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
            if flyer.get('flyerFormat')!='pdf' or not flyer.get('pdfUrl') and all_editions:
                continue
            start,end=date_at(flyer['validFrom']),date_at(flyer['validTo'])
            if end < today:
                continue
            candidates.append({**flyer,'valid_from':start,'valid_until':end,'url':url})
    if not candidates:
        raise offers.FlyerNotFound('Nessun volantino corrente o in arrivo per Conad 010154.')
    # Prima quello corrente; in caso di sovrapposizione conserva quello richiesto.
    candidates.sort(key=lambda f:(f['valid_from']>today,f.get('promotions')!='promozioni-nazionali',f.get('slug')!=REQUESTED,-int(f['valid_from'].replace('-',''))))
    if not all_editions:
        return candidates[0]
    seen=set()
    editions=[]
    for flyer in candidates:
        if flyer['pdfUrl'] not in seen:
            seen.add(flyer['pdfUrl'])
            editions.append(flyer)
    return editions


def source_revision(data):
    return hashlib.sha256((data['pdfUrl']+str(data.get('lastModified'))).encode()).hexdigest()


def sync(public, *, html=None, pdf=None, today=None):
    public=Path(public);path=public/'data/conad-offers.json'
    entries=store_flyers(html if html is not None else get(STORE_URL).decode('utf-8'),today,all_editions=True)
    previous=offers.read_catalog(path)
    old=previous.get('flyers',[])
    current,products,problems=[],[],[]
    verified_editions=0
    for entry in entries:
        revision=source_revision(entry)
        prior=next((flyer for flyer in old if flyer.get('source_revision',previous.get('source_revision') if len(old)==1 else None)==revision
                    and flyer['valid_from']==entry['valid_from'] and flyer['valid_until']==entry['valid_until']),None)
        if prior and previous.get('geometry_version')==GEOMETRY_VERSION and prior.get('extraction_version')==EXTRACTION_VERSION and prior.get('products_status')!='needs_review':
            current.append(prior)
            products.extend(p for p in previous.get('offers',[]) if p.get('flyer_url')==prior['url'] and (not prior.get('local_pages') or p.get('local_page') in prior['local_pages']))
            verified_editions+=1
            continue
        try:
            stored_pdf=prior and prior.get('local_pdf','')
            reusable=public/stored_pdf if stored_pdf and re.fullmatch(r'\./flyers/[a-z0-9-]+/volantino\.pdf',stored_pdf) else None
            binary=pdf if pdf is not None else reusable.read_bytes() if reusable and reusable.exists() else get(entry['pdfUrl'],'application/pdf')
            flyer,extracted=extract_edition(public,entry,binary,revision)
        except (ValueError,OSError) as error:
            problems.append(str(error))
            continue
        current.append(flyer)
        products.extend(extracted)
        if flyer.get('products_status')=='needs_review':
            problems.append(flyer.get('review_reason','Edizione da revisionare.'))
        elif extracted:
            verified_editions+=1
    if problems:
        print('::warning::Conad: '+'; '.join(problems))
    today=today or datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    keep_active_editions(previous,current,products,today)
    # A verified official PDF can remain browsable even if extraction failed.
    # Never report it as a product refresh; previous offers remain in the archive.
    if not current or (problems and current==old) or (not products and not all(f.get('products_status')=='needs_review' for f in current)):
        raise ReviewRequired('; '.join(problems) or 'Nessuna edizione Conad acquisita.')
    if current==old:
        return False
    catalog={'schema_version':1,'target_store':STORE,'store_group':STORE,'geometry_version':GEOMETRY_VERSION,
             'discovered_at':offers.now(),'flyers':current,'offers':products,'completeness':'automatic','reviewed_pages':[],'promotions':[]}
    write_verified(catalog,path)
    archive_previous(previous,public,products)
    return 'needs_review' if not verified_editions else True


def text_or_photo_products(products):
    """Keep independently extracted price+description even if a photo cannot be mapped.

    Text-only offers use the same explicit confirmation flow as raster OCR.
    No guessed photo or photo crop may be published for such offers.
    """
    import math
    def valid(region):
        return (isinstance(region,(list,tuple)) and len(region)==4 and
                all(isinstance(v,(int,float)) and math.isfinite(v) for v in region) and
                region[0]>=0 and region[1]>=0 and region[2]>0 and region[3]>0 and
                region[0]+region[2]<=1.000001 and region[1]+region[3]<=1.000001)
    selected=[]
    for product in products:
        photo,price=product.get('photo_region'),product.get('price_region')
        if valid(photo) and valid(price) and photo!=price and len(product.get('touch_regions',[]))>=2 and all(valid(z) for z in product['touch_regions']):
            selected.append(product)
        elif valid(product.get('description_region')) and valid(price):
            text=dict(product,geometry_status='ocr_text')
            for field in ('photo_path','photo_region','touch_regions'):
                text.pop(field,None)
            selected.append(text)
    return selected


def extract_edition(public,data,binary,revision):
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
            'source_revision':revision,'extraction_version':EXTRACTION_VERSION,
            'valid_from':data['valid_from'],'valid_until':data['valid_until'],'pages':pages,
            'local_pages':[f'{prefix}/page-{n:02d}.jpg' for n in range(1,len(document)+1)],'local_pdf':prefix+'/volantino.pdf'}
        products=text_or_photo_products(extract_pdf(document,flyer,ocr=True))
        try:
            flyer['quality']=validate_candidate(products,flyer)
        except ReviewRequired as error:
            flyer['products_status']='needs_review'
            flyer['review_reason']=str(error)
            products=[]
        from conad_geometry import write_product_photos
        write_product_photos(document,[p for p in products if p.get('photo_region')],public,pdf_sha256)
        with TemporaryDirectory() as temp:
            staging=Path(temp)/folder;staging.mkdir()
            (staging/'volantino.pdf').write_bytes(binary)
            for index,page in enumerate(document):
                page.get_pixmap(matrix=fitz.Matrix(1200/page.rect.width,1200/page.rect.width),alpha=False).save(staging/f'page-{index+1:02d}.jpg',jpg_quality=85)
            destination=public/'flyers'/folder
            shutil.copytree(staging,destination,dirs_exist_ok=True)
    print(f'Conad 010154: {len(products)} prodotti letti automaticamente, {len(pages)} pagine.')
    return flyer,products


def keep_active_editions(previous, flyers, products, today):
    represented = {flyer['url'] for flyer in flyers}
    for flyer in previous.get('flyers',[]):
        if flyer['url'] in represented:
            continue
        pages = set(flyer.get('local_pages',[]))
        previous_products = [item for item in previous.get('offers',[]) if item.get('local_page') in pages]
        if previous_products and any(item['valid_until'] >= today for item in previous_products):
            flyers.append(flyer)
            products.extend(previous_products)


def archive_previous(previous,public,geometry=None):
    path=Path(public)/'data/archived-offers.json'
    history=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'offers':[],'local_pages':[]}
    signature=lambda p:json.dumps(p,sort_keys=True)
    seen={signature(p) for p in history['offers']}
    history['offers'].extend(p for p in previous.get('offers',[]) if signature(p) not in seen)
    corrected={(p['id'],p.get('local_page')):p for p in geometry or []}
    for product in history['offers']:
        new=corrected.get((product.get('id'),product.get('local_page')))
        if new and new.get('photo_path'):
            for key in ['photo_path','photo_region']:product[key]=new[key]
    if geometry:
        def identity(p):return tuple(json.dumps(p.get(k),sort_keys=True) for k in ['id','name','brand','size','price','valid_from','valid_until','conditions','local_page'])
        live={identity(p) for p in geometry};unique=set();kept=[]
        for product in history['offers']:
            new=corrected.get(product.get('id'))
            if new:
                key=identity(product)
                if key in live or key in unique:continue
                unique.add(key)
            kept.append(product)
        history['offers']=kept
    history['local_pages']=sorted(set(history['local_pages'])|{p['local_page'] for p in previous.get('offers',[]) if p.get('local_page')}|{p['photo_path'] for p in history['offers'] if p.get('photo_path')})
    offers.write_catalog(history,path)


if __name__=='__main__':
    sync(offers.ROOT/'public')
