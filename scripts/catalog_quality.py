"""Conservative candidate gate. Failure leaves the previous physical-store snapshot intact."""
from datetime import date
from automatic_products import ReviewRequired


def validate_candidate(products, flyer, previous=()):
    if not products:
        raise ReviewRequired('Nessuna offerta: non è una prova di catalogo realmente vuoto.')
    pages=len(flyer['pages'])
    covered={p['page'] for p in products}
    # Covers may be editorial, but a majority of unparsed pages cannot establish a full import.
    if len(covered)/pages < .6:
        raise ReviewRequired(f'Copertura insufficiente: {len(covered)}/{pages} pagine con offerte (minimo 60%).')
    if previous and len(products)<len(previous)*.4:
        raise ReviewRequired('Calo superiore al 60% rispetto allo snapshot precedente: revisione necessaria.')
    seen=set()
    for p in products:
        try:
            start,end=date.fromisoformat(p['valid_from']),date.fromisoformat(p['valid_until'])
            valid=(p.get('name') and p.get('id') not in seen and 0<p['price']<=10000 and start<=end and (end-start).days<=62 and 1<=p['page']<=pages)
        except (ValueError,TypeError,KeyError):
            valid=False
        if not valid:
            raise ReviewRequired('Offerta priva di campi essenziali, prezzo/date anomali o identità duplicata.')
        seen.add(p['id'])
    return {'pages':pages,'covered_pages':sorted(covered),'missing_pages':sorted(set(range(1,pages+1))-covered),'accepted':len(products)}
