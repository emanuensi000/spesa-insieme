"""Read prominent prices separately from the dense raster flyer artwork."""
import re
import subprocess
from collections import defaultdict
import json
from pathlib import Path

from automatic_products import NOISE, extract_blocks


def apply_reviewed_periods(flyer, products):
    source=Path(__file__).resolve().parents[1]/'data/ipertriscount-reviewed-periods.json'
    verified=json.loads(source.read_text(encoding='utf-8'))
    hashes={file['path']:file['sha256'] for file in flyer.get('files',[])}
    for product in products:
        page_hash=hashes.get(f"page-{product['page']:02d}.jpg")
        for period in verified.get(page_hash,[]):
            left,top,right,bottom=period['price_bounds']
            x,y,w,h=product['price_region']
            if left <= x+w/2 <= right and top <= y+h/2 <= bottom:
                product.update(valid_from=period['valid_from'],valid_until=period['valid_until'])


def words(image, *options):
    try:
        result = subprocess.run(
            ['tesseract', 'stdin', 'stdout', '--psm', '11', *options, 'tsv'],
            input=image, capture_output=True, check=True, timeout=40,
        )
    except subprocess.SubprocessError as error:
        raise ValueError('Tesseract non ha terminato la lettura del volantino Ipertriscount.') from error
    for line in result.stdout.decode('utf-8').splitlines()[1:]:
        fields = line.split('\t', 11)
        if len(fields) == 12 and fields[0] == '5' and fields[11].strip():
            x,y,w,h = map(int, fields[6:10])
            yield (x,y,x+w,y+h,fields[11].strip(),float(fields[10]),tuple(fields[2:5]))


def descriptions(tokens, width, height):
    lines=defaultdict(list)
    for x0,y0,x1,y1,text,confidence,line in tokens:
        if confidence >= 62 and .005*height <= y1-y0 <= .025*height and re.search(r'[A-Za-z]{2}',text):
            lines[line].append((x0,y0,x1,y1,text))
    lines=[(min(t[0] for t in items),min(t[1] for t in items),max(t[2] for t in items),
            max(t[3] for t in items),' '.join(t[4] for t in sorted(items))) for items in lines.values()]
    groups=[]
    for line in sorted(lines,key=lambda item:item[1]):
        if NOISE.search(line[4]) or line[2]-line[0] > width*.25:
            continue
        previous=next((group for group in reversed(groups) if abs(group[0][0]-line[0])<width*.012
                       and -height*.003 <= line[1]-group[-1][3] <= height*.008),None)
        if previous is None:
            groups.append([line])
        else:
            previous.append(line)
    return [(min(t[0] for t in group),group[0][1],max(t[2] for t in group),group[-1][3],
             ' '.join(t[4] for t in group)) for group in groups if len(group)>=2]


def prices(tokens, width, height):
    for x0,y0,x1,y1,text,confidence,_ in tokens:
        h,w=y1-y0,x1-x0
        if not (.024*height <= h <= .075*height and .7*h <= w <= 2.5*h and y0 >= height*.055):
            continue
        if confidence>=80 and re.fullmatch(r'\d{1,3}[,.]\d{2}',text):
            yield x0,y0,x1,y1,'€ '+text
        elif confidence>=91 and re.fullmatch(r'\d{3}',text):
            # The illustrated price has one large euro digit and two cent digits.
            yield x0,y0,x1,y1,'€ '+text[0]+','+text[1:]


def extract_raster(page, flyer, number):
    import fitz
    scale=min(3,1500/page.rect.width)
    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
    samples=pix.samples
    red=bytes(0 if r>115 and r>1.55*g and r>1.4*b else 255
              for r,g,b in zip(samples[::3],samples[1::3],samples[2::3]))
    mask=f'P5\n{pix.width} {pix.height}\n255\n'.encode()+red
    found=list(prices(words(mask,'-l','eng','-c','tessedit_char_whitelist=0123456789,.'),pix.width,pix.height))
    if not found:
        return []
    labels=descriptions(words(pix.tobytes('png'),'-l','ita+eng'),pix.width,pix.height)
    products=[]
    for price in found:
        a,b,c,d,_=price
        nearby=[]
        for label in labels:
            x,y,right,bottom,_=label
            dx,dy=max(a-right,x-c,0)/pix.width,max(b-bottom,y-d,0)/pix.height
            if x <= a+pix.width*.04 and right >= a-pix.width*.12 and y <= b+pix.height*.016 and dx <= .08 and dy <= .023:
                penalty=.035 if right < a-int(pix.width*.08) else 0
                nearby.append((dx+dy*1.6+penalty,label))
        nearby.sort()
        if nearby and (len(nearby)==1 or nearby[1][0]-nearby[0][0]>.006):
            products.extend(extract_blocks([price,nearby[0][1]],pix.width,pix.height,flyer,number))
    return products
