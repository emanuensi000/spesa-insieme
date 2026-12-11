"""Geometria del prodotto separata da testo/prezzo nel PDF ufficiale Conad."""
VERSION=2


def refine_prices(page,products):
    import re
    spans=[];seen=set()
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines',[]):
            for span in line['spans']:
                text=span['text'].strip();rect=tuple(span['bbox']);key=(text,rect)
                if span['size']>=12 and re.fullmatch(r'\d+(?:[,.]\d{2})?',text) and key not in seen:
                    spans.append((text,rect));seen.add(key)
    w,h=page.rect.width,page.rect.height
    for product in products:
        original=absolute(product['price_region'],w,h);whole,cents=f"{product['price']:.2f}".split('.')
        candidates=[]
        for text,a in spans:
            if area(intersection(original,a))<.8*area(a):continue
            if text.replace(',','.')==f"{product['price']:.2f}":candidates.append((0,a))
            if text!=whole:continue
            for decimal,b in spans:
                if decimal!=cents or b[0]<a[2]-2 or b[0]-a[2]>w*.06:continue
                if abs((a[1]+a[3]-b[1]-b[3])/2)>.6*max(a[3]-a[1],b[3]-b[1]):continue
                if area(intersection(original,b))<.8*area(b):continue
                candidates.append((b[0]-a[2],union(a,b)))
        if candidates:
            _,r=min(candidates,key=lambda v:v[0]);product['price_region']=normalized((r[0]-2,r[1],r[2]+2,r[3]),w,h)


def area(r):return max(0,r[2]-r[0])*max(0,r[3]-r[1])
def intersection(a,b):return (max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3]))
def union(a,b):return (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))
def contains(r,x,y):return r[0]<=x<=r[2] and r[1]<=y<=r[3]
def absolute(r,w,h):return (r[0]*w,r[1]*h,(r[0]+r[2])*w,(r[1]+r[3])*h)
def normalized(r,w,h):
    r=intersection(r,(0,0,w,h))
    return [r[0]/w,r[1]/h,(r[2]-r[0])/w,(r[3]-r[1])/h]


def clusters(rectangles,gap=1.2):
    parent=list(range(len(rectangles)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,a in enumerate(rectangles):
        for j,b in enumerate(rectangles[:i]):
            x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]))
            overlap=x*y>.12*min(area(a),area(b))
            vertical=min(abs(a[2]-b[0]),abs(b[2]-a[0]))<=gap and y>.5*min(a[3]-a[1],b[3]-b[1])
            horizontal=min(abs(a[3]-b[1]),abs(b[3]-a[1]))<=gap and x>.5*min(a[2]-a[0],b[2]-b[0])
            if overlap or vertical or horizontal:parent[root(i)]=root(j)
    groups={}
    for i,r in enumerate(rectangles):
        k=root(i);groups[k]=union(groups[k],r) if k in groups else r
    return list(groups.values())


def without_text(rect,texts):
    """Taglia il margine testuale, senza usare il prezzo come foto di ripiego."""
    for text in texts:
        overlap=intersection(rect,text)
        if area(overlap)<=0:continue
        pieces=[(rect[0],rect[1],rect[2],overlap[1]),(rect[0],overlap[3],rect[2],rect[3]),
                (rect[0],rect[1],overlap[0],rect[3]),(overlap[2],rect[1],rect[2],rect[3])]
        rect=max(pieces,key=area)
    return rect


def product_panels(page):
    w,h=page.rect.width,page.rect.height;bounds=(0,0,w,h)
    panels=[]
    for drawing in page.get_drawings():
        fill=drawing.get('fill');rect=intersection(tuple(drawing['rect']),bounds)
        if fill and min(fill)>.95 and .015*w*h<area(rect)<.65*w*h and rect[2]-rect[0]>75 and rect[3]-rect[1]>65:
            panels.append(rect)
    return panels


def map_page(page,products,panels=None):
    if not products:return
    w,h=page.rect.width,page.rect.height;bounds=(0,0,w,h)
    if panels is None:panels=product_panels(page)
    images=[]
    for image in page.get_image_info():
        rect=intersection(tuple(image['bbox']),bounds)
        if 2<rect[2]-rect[0] and 1<rect[3]-rect[1] and 20<area(rect)<.35*w*h and rect[1]<h*.94:
            images.append(rect)
    global_groups=clusters(images)
    taken=set()
    # Prima assegna i prodotti che hanno un riquadro inequivocabile.
    assignments=[]
    for product in products:
        price=absolute(product['price_region'],w,h);cx,cy=(price[0]+price[2])/2,(price[1]+price[3])/2
        own=sorted((r for r in panels if contains(r,cx,cy)),key=area)
        panel=own[0] if own else None
        if panel and sum(contains(panel,*(lambda r:((r[0]+r[2])/2,(r[1]+r[3])/2))(absolute(p['price_region'],w,h))) for p in products)>1:
            panel=None
        assignments.append((product,price,panel))
    for product,price,panel in sorted(assignments,key=lambda v:v[2] is None):
        text=absolute(product['text_region'],w,h)
        if panel:
            pieces=[intersection(r,panel) for r in images if area(intersection(r,panel))>.7*area(r) and area(r)<.85*area(panel)]
            candidates=clusters(pieces)
        else:candidates=global_groups
        scored=[]
        for candidate in candidates:
            identity=tuple(round(v,1) for v in candidate)
            if not panel and identity in taken:continue
            photo=without_text(candidate,[price,absolute(product['description_region'],w,h)])
            if area(photo)<.0015*w*h or min(photo[2]-photo[0],photo[3]-photo[1])<20:continue
            dx=max(text[0]-photo[2],photo[0]-text[2],0)/w
            dy=max(text[1]-photo[3],photo[1]-text[3],0)/h
            if not panel and (dx>.34 or dy>.28):continue
            score=area(photo)/(w*h)/(1+30*(dx+dy))
            scored.append((score,photo,identity))
        if not scored:
            product['geometry_status']='needs_review'
            continue
        _,photo,identity=max(scored,key=lambda value:value[0]);taken.add(identity)
        product['photo_region']=normalized(photo,w,h)
        touch=[photo,price]
        product['touch_regions']=[normalized(r,w,h) for r in touch]
        product['region']=normalized(union(photo,text),w,h)
        product['geometry_status']='pdf_images_and_panel' if panel else 'pdf_images_and_text'


def reviewed_path(flyer):
    from pathlib import Path
    digest=flyer.get('pdf_sha256','')
    return Path(__file__).resolve().parents[1]/'data'/f'conad-geometry-{digest[:16]}.json'


def apply_reviewed(flyer,products):
    import json
    digest=flyer.get('pdf_sha256','')
    path=reviewed_path(flyer)
    if not path.exists():return
    data=json.loads(path.read_text(encoding='utf-8'))
    if data['pdf_sha256']!=digest:raise ValueError('Le mappe Conad non corrispondono al PDF.')
    for product in products:
        override=data['reviewed_overrides'].get(product['id'])
        if not override:continue
        if override['page']!=product['page']:raise ValueError('Pagina Conad della mappa non corrispondente.')
        product.update(override)
        photo,price=product['photo_region'],product['price_region']
        product['touch_regions']=[photo,price]
        bounds=union(absolute(photo,1,1),absolute(price,1,1))
        product['region']=normalized(bounds,1,1)
        product['geometry_status']='visually_verified_pdf'


def write_product_photos(document,products,public,pdf_sha256):
    """Ritagli da una copia senza testo PDF; gli originali restano intatti."""
    import fitz
    from pathlib import Path
    with fitz.open(stream=document.tobytes(),filetype='pdf') as clean:
        for index,page in enumerate(clean):
            selected=[p for p in products if p['page']==index+1]
            if not selected:continue
            page.add_redact_annot(page.rect,fill=False)
            page.apply_redactions(images=0,graphics=0,text=0)
            for product in selected:
                rect=fitz.Rect(absolute(product['photo_region'],page.rect.width,page.rect.height))
                prefix=f"./flyers/conad-photo-{pdf_sha256[:16]}-{product['id']}"
                path=Path(public)/prefix/'page-01.jpg';path.parent.mkdir(parents=True,exist_ok=True)
                page.get_pixmap(matrix=fitz.Matrix(500/max(rect.width,rect.height),500/max(rect.width,rect.height)),clip=rect,alpha=False).save(path,jpg_quality=90)
                product['photo_path']=prefix+'/page-01.jpg'
