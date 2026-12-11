"""Estrazione locale prudente: prezzi e descrizioni dal PDF, OCR per pagine immagine.

I risultati restano dichiarati automatici/parziali, mai revisionati manualmente.
"""
from datetime import date, timedelta
import hashlib
import re
import unicodedata

PRICE = re.compile(r'(?<!\d)(\d{1,4})[,.](\d{2})(?!\d)')
EXTRACTION_VERSION = 3
NOISE = re.compile(r'pezzi disponibili|solo titolari|consumo familiare|max \d|prezzi incredibili|sottocosto|offerte valide|fino al|scade il|solo il|www\.|pagina|dal .* al ', re.I)


MONTHS = 'gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split()
MONTH = '(' + '|'.join(MONTHS) + ')'
DAY = r'(\d{1,2})\s+' + MONTH + r'(?:\s+(20\d{2}))?\b'
PERIOD = re.compile(r'\bdal\s+(\d{1,2})(?:\s+' + MONTH + r'(?:\s+(20\d{2}))?)?\s+(?:al\s+|all[\'’]\s*)' + DAY, re.I)
UNTIL = re.compile(r'\b(fino\s+al|fino\s+all[\'’]|scade\s+il|solo\s+il)\s*' + DAY, re.I)


def printed_periods(text, reference, default_start=None):
    text = ' '.join(unicodedata.normalize('NFKC',text).casefold().split()).replace('off erta','offerta')
    periods = []
    for match in PERIOD.finditer(text):
        d1, m1, y1, d2, m2, y2 = match.groups()
        for year in ([int(y2)] if y2 else range(reference.year - 1, reference.year + 2)):
            try:
                end = date(year, MONTHS.index(m2) + 1, int(d2))
                month = MONTHS.index(m1 or m2) + 1
                start = date(int(y1) if y1 else year - (month > end.month), month, int(d1))
            except ValueError:
                continue
            if 0 <= (end-start).days <= 62:
                periods.append((start, end))
    if default_start and not periods:
        for match in UNTIL.finditer(text):
            label, day, month, year = match.groups()
            for candidate in ([int(year)] if year else range(reference.year - 1, reference.year + 2)):
                try:
                    end = date(candidate, MONTHS.index(month) + 1, int(day))
                except ValueError:
                    continue
                periods.append((end if label == 'solo il' else default_start, end))
    return periods


NON_PRICE_PERIOD = re.compile(r'prenot|ordinare|buon[oi]|bollin|assicuraz|regolamento|polizza')
PAGE_PERIOD = re.compile(r'\boffert[ae]\s+valid[ae]\b|\bcatalogo\s+valido\b')


def offer_periods(blocks, width, height, flyer, products, panels=()):
    from conad_geometry import area, contains
    start, end = (date.fromisoformat(flyer[key]) for key in ('valid_from', 'valid_until'))
    dates, headers = [], set()
    for x0,y0,x1,y1,text,*_ in blocks:
        text=' '.join(unicodedata.normalize('NFKC',text).casefold().split()).replace('off erta','offerta')
        if NON_PRICE_PERIOD.search(text):
            continue
        matches = {pair for pair in printed_periods(text, start, start) if start - timedelta(days=14) <= pair[0] <= pair[1] <= end + timedelta(days=30)}
        if len(matches) != 1:
            continue
        period = matches.pop()
        panel = min((p for p in panels if contains(p,(x0+x1)/2,(y0+y1)/2)),key=area,default=None)
        if panel:
            dates.append(((x0/width,y0/height,x1/width,y1/height), period, panel))
        elif (x1-x0)/width >= .36 and (y1/height <= .19 or (y0/height >= .85 and PAGE_PERIOD.search(text))):
            headers.add(period)
        else:
            dates.append(((x0/width,y0/height,x1/width,y1/height), period, None))
    inherited = next(iter(headers)) if len(headers) == 1 else (start,end)
    for product in products:
        x,y,w,h = product['region']
        nearby = []
        for (a,b,c,d), period, panel in dates:
            if panel:
                px,py,pw,ph=product.get('price_region',product['region'])
                if contains(panel,(px+pw/2)*width,(py+ph/2)*height):
                    nearby.append((0,period))
                continue
            dx,dy = max(x-c,a-x-w,0), max(y-d,b-y-h,0)
            if dx <= .018 and dy <= .027 and abs((a+c-x*2-w)/2) <= max(.075,w/2):
                nearby.append((dx+dy,period))
        nearby.sort()
        distinct = {period for distance,period in nearby if distance-nearby[0][0] <= .01}
        period = distinct.pop() if len(distinct) == 1 else inherited
        product['valid_from'], product['valid_until'] = (value.isoformat() for value in period)


def join_conad_prices(blocks, panels):
    """Conad prints the euro and cent digits in separate PDF text blocks."""
    from conad_geometry import area, contains
    result=list(blocks)
    consumed=set()
    for index,(x0,y0,x1,y1,text,*_) in enumerate(blocks):
        whole=re.search(r'\n\s*(\d{1,3}),\s*$',text)
        if not whole or len(text[:whole.start()].strip())<8:
            continue
        panel=min((r for r in panels if contains(r,(x0+x1)/2,(y0+y1)/2)),key=area,default=None)
        if not panel:
            continue
        matches=[]
        for other,(a,b,c,d,price,*_) in enumerate(blocks):
            cents=re.match(r'^\s*€[ \t]*\r?\n\s*(\d{2})(?=\s|$)',price)
            if other not in consumed and cents and x0-2<=a<=x1+8 and abs(y1-d)<=7 and contains(panel,(a+c)/2,(b+d)/2):
                matches.append((other,a,b,c,d,cents[1]))
        if len(matches)==1:
            other,a,b,c,d,cents=matches[0]
            consumed.add(other)
            result[index]=(x0,y0,x1,min(y1,b),text[:whole.start()])
            result[other]=(a,b,c,d,'€ '+whole[1]+','+cents)
    return result


class ReviewRequired(ValueError):
    """L'edizione esiste, ma i dati non sono abbastanza leggibili per pubblicarla."""


def extract_blocks(blocks, width, height, flyer, number, panels=(), *, reviewed=False):
    """Associa un prezzo esplicito a un unico blocco descrittivo vicino."""
    prices, descriptions = [], []
    for x0,y0,x1,y1,text,*_ in blocks:
        text = ' '.join(text.split())
        amounts = PRICE.findall(text)
        # Escludi prezzi al kg/l e blocchi con prezzi multipli: ambigui.
        if '€' in text and not re.search(r'€\s*/', text) and len(set(amounts)) == 1:
            value = float('.'.join(amounts[0]))
            if 0 < value <= 10000:
                prices.append((x0,y0,x1,y1,text,value))
        elif len(text) >= 8 and re.search(r'[A-Za-zÀ-ÿ]{3}',text) and not NOISE.search(text) and '€' not in text and not re.search(r'\d+[,.]\d{2}',text):
            descriptions.append((x0,y0,x1,y1,text))
    result, used = [], set()
    from conad_geometry import area, contains
    for price in prices:
        px,py=(price[0]+price[2])/2,(price[1]+price[3])/2
        panel=min((p for p in panels if contains(p,px,py)),key=area,default=None)
        choices=[]
        for index,b in enumerate(descriptions):
            cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
            if not reviewed and re.fullmatch(r'(?:sconto\s+\d+\s*%|a partire da|vari tipi.*)',b[4],re.I):
                continue
            if panel and not contains(panel,cx,cy):
                continue
            dx,dy=abs(cx-px)/width,abs(cy-py)/height
            if index not in used and dx < .19 and dy < .12:
                choices.append((dx+dy*1.6,index,b))
        if not choices:
            continue
        _,index,description=min(choices)
        used.add(index)
        name=description[4].strip()[:160]
        if len(name)<8:
            continue
        # Area limitata ai dati realmente estratti; niente celle inventate sull'immagine.
        x0=max(0,min(price[0],description[0])-width*.012)
        y0=max(0,min(price[1],description[1])-height*.012)
        x1=min(width,max(price[2],description[2])+width*.012)
        y1=min(height,max(price[3],description[3])+height*.012)
        identity=f"{flyer['url']}|{number}|{index}|{name}"
        if reviewed:
            identity+=f"|{price[5]}"
        result.append({'id':hashlib.sha256(identity.encode()).hexdigest()[:24],
            'store_id':flyer.get('store_id','ipertriscount-17'),'flyer_id':flyer.get('id'),'evidence':{'description':description[4],'price':price[4]},'confidence':None,
            'name':name,'brand':'','size':'','category':'Dal volantino','price':price[5],
            'unit_price':'','conditions':'Lettura automatica parziale: verifica prezzo, date, carta fedeltà e condizioni sulla pagina originale.',
            'valid_from':flyer['valid_from'],'valid_until':flyer['valid_until'],
            'page':number,'flyer_url':flyer['url'],'store_group':flyer['store_group'],
            'source_url':flyer['pages'][number-1],'local_page':flyer['local_pages'][number-1],
            'region':[round(x0/width,6),round(y0/height,6),round((x1-x0)/width,6),round((y1-y0)/height,6)],
            'text_region':[x0/width,y0/height,(x1-x0)/width,(y1-y0)/height],
            'price_region':[price[0]/width,price[1]/height,(price[2]-price[0])/width,(price[3]-price[1])/height],
            'description_region':[description[0]/width,description[1]/height,(description[2]-description[0])/width,(description[3]-description[1])/height],
            'extraction':'automatic'})
    return result


def page_blocks(page, *, ocr=False):
    text=page.get_text('blocks')
    if ocr and not any('€' in b[4] for b in text):
        tp=page.get_textpage_ocr(language='ita+eng',dpi=180,full=True)
        text=page.get_text('blocks',textpage=tp)
    return text


def extract_pdf(document, flyer, *, ocr=False):
    from conad_geometry import reviewed_path
    reviewed=reviewed_path(flyer).is_file()
    result=[]
    for index,page in enumerate(document):
        raster=not page.get_text('text').strip()
        blocks=page_blocks(page,ocr=ocr and raster)
        panels=[]
        if flyer.get('store_id')=='conad-010154' and not raster:
            from conad_geometry import product_panels
            panels=product_panels(page)
        # Preserve stable IDs for reviewed descriptions by applying extra layout rules to new PDFs.
        price_blocks=join_conad_prices(blocks,panels) if panels and not reviewed else blocks
        products=extract_blocks(price_blocks,page.rect.width,page.rect.height,flyer,index+1,() if reviewed else panels,reviewed=reviewed)
        if raster and ocr and flyer.get('store_id')=='ipertriscount-17':
            from ipertriscount_ocr import extract_raster
            for offer in extract_raster(page,flyer,index+1):
                x,y,w,h=offer['price_region']
                if any(abs(x-p['price_region'][0])<.025 and abs(y-p['price_region'][1])<.025 for p in products):
                    continue
                offer['id']=hashlib.sha256(f"{offer['id']}|{x:.4f}|{y:.4f}".encode()).hexdigest()[:24]
                products.append(offer)
        if flyer.get('store_id')=='conad-010154':
            if raster:
                for product in products:
                    product['geometry_status']='ocr_text'
            else:
                from conad_geometry import map_page,refine_prices
                refine_prices(page,products)
                map_page(page,products,panels)
        offer_periods(blocks,page.rect.width,page.rect.height,flyer,products,panels)
        result.extend(products)
    if flyer.get('store_id')=='conad-010154':
        from conad_geometry import apply_reviewed
        apply_reviewed(flyer,result)
    return result
