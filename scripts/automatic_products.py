"""Estrazione locale prudente: prezzi e descrizioni dal PDF, OCR per pagine immagine.

I risultati restano dichiarati automatici/parziali, mai revisionati manualmente.
"""
import hashlib
import re

PRICE = re.compile(r'(?<!\d)(\d{1,4})[,.](\d{2})(?!\d)')
NOISE = re.compile(r'pezzi disponibili|solo titolari|consumo familiare|max \d|prezzi incredibili|sottocosto|offerte valide|www\.|pagina|dal .* al ', re.I)


class ReviewRequired(ValueError):
    """L'edizione esiste, ma i dati non sono abbastanza leggibili per pubblicarla."""


def extract_blocks(blocks, width, height, flyer, number):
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
    for price in prices:
        px,py=(price[0]+price[2])/2,(price[1]+price[3])/2
        choices=[]
        for index,b in enumerate(descriptions):
            cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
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
            'revision':hashlib.sha256((name+'|'+price[4]+'|'+description[4]).encode()).hexdigest(),'extraction':'automatic'})
    return result


def page_blocks(page, *, ocr=False):
    text=page.get_text('blocks')
    if ocr and not any('€' in b[4] for b in text):
        tp=page.get_textpage_ocr(language='ita+eng',dpi=180,full=True)
        text=page.get_text('blocks',textpage=tp)
    return text


def extract_pdf(document, flyer, *, ocr=False):
    result=[]
    for index,page in enumerate(document):
        products=extract_blocks(page_blocks(page,ocr=ocr),page.rect.width,page.rect.height,flyer,index+1)
        if flyer.get('store_id')=='conad-010154':
            from conad_geometry import map_page,refine_prices
            refine_prices(page,products)
            map_page(page,products)
        result.extend(products)
    if flyer.get('store_id')=='conad-010154':
        from conad_geometry import apply_reviewed
        apply_reviewed(flyer,result)
    return result
