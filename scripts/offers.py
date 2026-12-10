"""Scoperta del solo volantino autorizzato e importazione manuale CSV. Solo stdlib."""
import argparse
import csv
import hashlib
import json
import re
import time
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "public/data/offers.json"
GROUP = "Casal Bertone - Fonte Nuova - Guidonia"
TARGET_STORE = "Casal Bertone - Via di Portonaccio, 72"
TARGET_STORE_PATH = "/punti-vendita/17-casal-bertone-via-di-portonaccio-72"
SOURCE = "https://www.ipertriscount.it/volantini"
COLUMNS = ["flyer_url", "store_group", "page", "name", "brand", "size", "price", "unit_price", "category", "valid_from", "valid_until", "conditions"]


def now():
    return datetime.now(timezone.utc).isoformat()


def source_url(value):
    url = urlparse(value)
    if url.scheme != "https" or url.hostname not in {"ipertriscount.it", "www.ipertriscount.it"} or url.username or url.password or url.port not in (None, 443):
        raise ValueError("Il collegamento deve appartenere al sito HTTPS Ipertriscount.")
    return value


class Node:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []

    def text(self):
        return " ".join(" ".join(child.text() if isinstance(child, Node) else child for child in self.children).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class Tree(HTMLParser):
    VOID = {"img", "meta", "link", "br", "hr", "input", "source", "area", "base", "embed", "param", "wbr", "col", "track"}

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = self.current = Node()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)
        if tag not in self.VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)

    def handle_endtag(self, tag):
        cursor = self.current
        while cursor.parent:
            if cursor.tag == tag:
                self.current = cursor.parent
                break
            cursor = cursor.parent

    def handle_data(self, data):
        self.current.children.append(data)


class FlyerNotFound(ValueError):
    """Elenco ricevuto, ma nessuna card verificabile per la sede richiesta."""


def store_id(value, base=SOURCE):
    path = urlparse(urljoin(base, value)).path
    match = re.fullmatch(r'/punti-vendita/(?:item/)?(\d+)(?:-[^/]*)?/?', path)
    return match[1] if match else None


def target_label(node):
    if node.tag not in {'div', 'p', 'span'} or any(c.tag == 'a' for c in node.walk()):
        return False
    # Solo un nome completo nel campo sede della card, non parole nel testo globale.
    return ('text-evidence' in node.attrs.get('class','').split() or bool(re.search(r'[-–—]',node.text()))) and any(
        ' '.join(part.casefold().split()) == 'casal bertone'
        for part in re.split(r'\s*[-–—]\s*', node.text()))


def flyer_cards(html, base=SOURCE):
    """La sede ufficiale 17 identifica la card anche quando cambiano le altre città."""
    tree = Tree(html)
    links = {}
    anchors = [node for node in tree.root.walk() if node.tag == "a" and store_id(node.attrs.get('href', ''), base) == '17']
    if anchors:
        for node in anchors:
            source_url(urljoin(base, node.attrs["href"]))
    else:
        # Compatibilità con le vecchie pagine che riportavano soltanto il gruppo esatto.
        # Non usare la semplice presenza del nome di una città nel testo globale.
        anchors = [node for node in tree.root.walk() if target_label(node) or (node.tag in {'div', 'p', 'span'} and node.text() == GROUP)]
    for node in anchors:
        cursor = node
        while cursor.parent:
            candidates = {
                source_url(urljoin(base, child.attrs["href"]))
                for child in cursor.walk()
                if child.tag == "a" and re.search(r"/volantini/(?:item/)?\d+[-/]", child.attrs.get("href", ""))
            }
            if candidates:
                # Una card può avere più link allo stesso dettaglio, mai a sedi diverse.
                if len(candidates) != 1:
                    raise ValueError("Struttura delle sedi ambigua: importazione interrotta.")
                stores = {store_id(child.attrs.get('href', ''), base) for child in cursor.walk() if child.tag == 'a'} - {None}
                if stores and '17' not in stores:
                    # Etichetta e collegamenti discordanti: non scegliere una sede alternativa.
                    break
                labels = [child.text() for child in cursor.walk() if isinstance(child, Node) and
                          "text-evidence" in child.attrs.get("class", "").split()]
                label = labels[0] if len(labels) == 1 else (GROUP if not node.tag == "a" else TARGET_STORE)
                for candidate in candidates:
                    links[candidate] = label
                break
            cursor = cursor.parent
    if not links:
        raise FlyerNotFound("Nessun volantino verificato per Casal Bertone (sede 17). Nessun altro negozio verrà usato.")
    return links


def flyer_links(html, base=SOURCE):
    return sorted(flyer_cards(html, base))


def store_flyer_cards(html):
    """Promozioni della pagina ufficiale della sede, con indirizzo verificato."""
    base = 'https://www.ipertriscount.it' + TARGET_STORE_PATH
    tree = Tree(html)
    mains = [node for node in tree.root.walk() if node.tag == 'main']
    if not any(re.match(r'^Via\s+di\s+Portonaccio,?\s+72\b', node.text(), re.I)
               for main in mains for node in main.walk() if node.tag in {'div','p','span'}):
        raise FlyerNotFound('La pagina del negozio non conferma Via di Portonaccio 72.')
    result = {}
    for main in mains:
        for card in main.walk():
            if 'flyerlist-item' not in card.attrs.get('class','').split():
                continue
            candidates = set()
            for link in card.walk():
                if link.tag != 'a':
                    continue
                url = urljoin(base,link.attrs.get('href',''))
                parsed = urlparse(url);query = parse_qs(parsed.query)
                if query.get('view') == ['flyer'] and len(query.get('id',[])) == 1 and query['id'][0].isdigit():
                    source_url(url)
                    candidates.add('https://www.ipertriscount.it/punti-vendita?view=flyer&id='+query['id'][0])
                elif re.search(r'/volantini/(?:item/)?\d+[-/]',parsed.path):
                    candidates.add(source_url(url))
            if len(candidates) > 1:
                raise ValueError('La card delle promozioni del negozio contiene volantini discordanti.')
            labels = [node.text() for node in card.walk() if node.tag=='div' and 'text-small' in node.attrs.get('class','').split()]
            for url in candidates:
                result[url] = labels[0] if len(labels)==1 else TARGET_STORE
    if not result:
        raise FlyerNotFound('Nessuna promozione disponibile nella pagina verificata di Casal Bertone.')
    return result


def parse_flyer(html, url, *, group_confirmed=False):
    require_accessible_page(html)
    tree = Tree(html)
    if not group_confirmed and not any(node.text() == GROUP for node in tree.root.walk() if node.tag in {"div", "p", "span"}):
        raise ValueError("La pagina del volantino non conferma il gruppo richiesto.")
    match = re.search(r"/volantini/(?:item/)?(\d+)[-/]", url)
    query = parse_qs(urlparse(url).query)
    identifier = match[1] if match else (query.get('id',[''])[0] if query.get('view') == ['flyer'] else '')
    if not identifier.isdigit():
        raise ValueError("Identificativo del volantino non riconosciuto.")
    pages, pdf = {}, None
    for node in tree.root.walk():
        if node.tag == "img":
            image = urljoin(url, node.attrs.get("src", ""))
            pattern = rf"/contents/flyers/{identifier}/[^/]*page_(\d+)\.(?:jpg|png|webp)$"
            page = re.search(pattern, urlparse(image).path, re.I)
            if page:
                # Il parametro mcb cambia a ogni visita: non identifica una nuova edizione.
                pages[int(page[1])] = source_url(image.split("?", 1)[0])
        if node.tag == "a":
            link = urljoin(url, node.attrs.get("href", ""))
            if "pdf=1" in link or urlparse(link).path.lower().endswith(".pdf"):
                pdf = source_url(link)
    if not pages or sorted(pages) != list(range(1, max(pages) + 1)):
        raise ValueError("Le pagine del volantino mancano o non sono consecutive.")
    titles = [node.text() for node in tree.root.walk() if node.tag == "h1"]
    return {"id": identifier, "title": titles[-1] if titles else "Volantino", "store_group": GROUP, "url": url, "pdf_url": pdf, "pages": [pages[n] for n in sorted(pages)]}


def fetch_bytes(url, *, limit=5_000_000, accept="text/html"):
    request = Request(source_url(url), headers={"User-Agent": "OrganAIzer/0.3 (personal shopping list; daily flyer download)", "Accept": accept})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=35) as response:
                source_url(response.url)
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("Risorsa troppo grande: " + url)
                return data
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def fetch(url):
    return fetch_bytes(url).decode("utf-8")


class ProviderVerificationRequired(ValueError):
    """La fonte richiede una verifica umana; non tentare aggiramenti."""


def require_accessible_page(html):
    lower = html.casefold()
    if any(marker in lower for marker in ['cf-chl-', '<title>just a moment', '<title>one moment, please', '<title>access denied', 'verifica di essere umano']):
        raise ProviderVerificationRequired('Ipertriscount richiede una verifica del visitatore. Controllo rinviato; catalogo precedente conservato.')


def current_flyer_cards(diagnostics=None, attempts=3):
    """Riprova un elenco incompleto, senza aggirare blocchi o scegliere altre sedi."""
    records = []
    def record(html, error, source=SOURCE):
        tree = Tree(html)
        nodes = list(tree.root.walk())
        records.append({'attempt': len(records)+1, 'source': source, 'captured_at': now(),
                        'error': str(error), 'http_status': getattr(error, 'code', None),
                        'html_sha256': hashlib.sha256(html.encode()).hexdigest(),
                        'titles': [node.text()[:200] for node in nodes if node.tag in {'title','h1'}][:8],
                        'store_labels': [node.text()[:300] for node in nodes if 'text-evidence' in node.attrs.get('class','').split()][:40],
                        'store_paths': sorted({urlparse(urljoin(SOURCE,node.attrs.get('href',''))).path for node in nodes if node.tag=='a' and '/punti-vendita/' in node.attrs.get('href','')})[:100],
                        'flyer_paths': sorted({urlparse(urljoin(SOURCE,node.attrs.get('href',''))).path for node in nodes if node.tag=='a' and '/volantini/' in node.attrs.get('href','')})[:100]})
        if diagnostics:
            write_catalog({'attempts':records},Path(diagnostics)/'listing-diagnostics.json')
    for attempt in range(attempts):
        html = ''
        try:
            html = fetch(SOURCE)
            require_accessible_page(html)
            return flyer_cards(html)
        except FlyerNotFound as error:
            record(html,error)
            if attempt == attempts-1:
                break
            print(f'Elenco senza una card verificabile di Casal Bertone: nuovo tentativo {attempt+2}/{attempts}.')
            time.sleep(5*(attempt+1))
        except (ValueError,OSError) as error:
            record(html,error)
            raise
    # Non è una sede alternativa: è la pagina ufficiale dello stesso negozio.
    store_url = 'https://www.ipertriscount.it' + TARGET_STORE_PATH
    html = ''
    try:
        html = fetch(store_url)
        require_accessible_page(html)
        cards = store_flyer_cards(html)
        print('Elenco generale incompleto: volantini verificati nella pagina ufficiale di Casal Bertone.')
        return cards
    except (ValueError,OSError) as error:
        record(html,error,store_url)
        raise


def read_catalog(path=CATALOG):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schema_version": 1, "store_group": GROUP, "offers": [], "flyers": [], "completeness": "partial", "reviewed_pages": [], "imported_at": None}


def write_catalog(catalog, path=CATALOG):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def discover(args):
    cards = flyer_cards(Path(args.listing_html).read_text(encoding="utf-8")) if args.listing_html else current_flyer_cards(ROOT/'.cache/flyer-diagnostics')
    links = sorted(cards)
    if args.detail_html and len(links) != 1:
        raise ValueError("Il file dettaglio locale richiede esattamente un volantino.")
    # La nuova pagina dettaglio non ripete le sedi: la card esatta nell'elenco
    # ufficiale conferma il gruppo per questo URL, senza ripieghi su altre sedi.
    flyers = [parse_flyer(Path(args.detail_html).read_text(encoding="utf-8") if args.detail_html else fetch(url), url, group_confirmed=True) for url in links]
    for flyer in flyers:
        flyer["store_group"] = cards[flyer["url"]]
    catalog = read_catalog(args.output)
    source_fields = ["id", "store_group", "url", "pdf_url", "pages"]
    signature = lambda values: [{key: flyer.get(key) for key in source_fields} for flyer in values]
    if signature(catalog.get("flyers", [])) != signature(flyers):
        # Conserva gli import solo quando l'intera fonte, comprese le immagini, è invariata.
        catalog.update(offers=[], completeness="partial", reviewed_pages=[], imported_at=None, promotions=[], analysis=None)
    else:
        previous = {flyer["url"]: flyer for flyer in catalog.get("flyers", [])}
        for flyer in flyers:
            for key in ["local_pages", "local_pdf", "valid_from", "valid_until"]:
                if key in previous[flyer["url"]]:
                    flyer[key] = previous[flyer["url"]][key]
    catalog.update(schema_version=1, store_group=flyers[0]["store_group"] if len(flyers) == 1 else TARGET_STORE, target_store=TARGET_STORE, discovered_at=now(), flyers=flyers)
    write_catalog(catalog, args.output)
    print(f"Scoperti {len(flyers)} volantini, {sum(len(f['pages']) for f in flyers)} pagine. Sede: {TARGET_STORE}")


def parse_pages(value, total):
    if not value:
        return []
    numbers = set()
    for part in value.split(","):
        limits = part.strip().split("-")
        if len(limits) == 1:
            numbers.add(int(limits[0]))
        elif len(limits) == 2:
            start, end = map(int, limits)
            if end < start:
                raise ValueError("Intervallo di pagine non valido.")
            numbers.update(range(start, end + 1))
        else:
            raise ValueError("Intervallo di pagine non valido.")
    if not numbers.issubset(set(range(1, total + 1))):
        raise ValueError("Pagina revisionata fuori dal volantino.")
    return sorted(numbers)


def validate_row(row, flyer, line):
    if row["store_group"] != flyer.get("store_group", GROUP) or row["flyer_url"] != flyer["url"]:
        raise ValueError(f"Riga {line}: sede o volantino non corrispondenti.")
    page = int(row["page"])
    if not 1 <= page <= len(flyer["pages"]):
        raise ValueError(f"Riga {line}: pagina inesistente.")
    if not row["name"] or len(row["name"]) > 160 or not row["category"]:
        raise ValueError(f"Riga {line}: nome/reparto mancanti o troppo lunghi.")
    if any(len(value) > 500 for value in row.values()):
        raise ValueError(f"Riga {line}: campo troppo lungo.")
    discount = row.get("discount_percent", "")
    if discount and (not discount.isdigit() or not 1 <= int(discount) <= 100):
        raise ValueError(f"Riga {line}: sconto percentuale non valido.")
    try:
        price = Decimal(row["price"].replace(",", ".")) if row["price"] else None
    except InvalidOperation as error:
        raise ValueError(f"Riga {line}: prezzo non valido.") from error
    if price is None and not discount:
        raise ValueError(f"Riga {line}: indicare prezzo o sconto percentuale.")
    if price is not None and (not price.is_finite() or not Decimal("0") < price <= Decimal("10000") or price.as_tuple().exponent < -2):
        raise ValueError(f"Riga {line}: prezzo fuori intervallo o con più di due decimali.")
    start, end = date.fromisoformat(row["valid_from"]), date.fromisoformat(row["valid_until"])
    if start > end or (end - start).days > 366:
        raise ValueError(f"Riga {line}: intervallo di validità non coerente.")
    identity = "|".join(row[key] for key in ["flyer_url", "page", "name", "brand", "size", "valid_from", "valid_until", "conditions", "price"])
    return {"id": hashlib.sha256(identity.encode()).hexdigest()[:24], "source_url": flyer["pages"][page - 1], "flyer_url": flyer["url"], "store_group": flyer.get("store_group", GROUP), "page": page,
            **{key: row[key] for key in ["name", "brand", "size", "unit_price", "category", "valid_from", "valid_until", "conditions"]}, "price": float(price) if price is not None else None,
            "discount_percent": int(discount) if discount else None}


def import_csv(args):
    catalog = read_catalog(args.output)
    flyers = catalog.get("flyers", [])
    if len(flyers) != 1:
        raise ValueError("Importazione CSV: prima scopri un singolo volantino del gruppo richiesto.")
    flyer = flyers[0]
    offers, seen = [], set()
    with args.csv.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames not in [COLUMNS, COLUMNS + ["discount_percent"]]:
            raise ValueError("Intestazioni CSV non valide: usa data/offers.template.csv (separatore virgola).")
        for line, raw in enumerate(reader, 2):
            if None in raw or any(value is None for value in raw.values()):
                raise ValueError(f"Riga {line}: numero di colonne errato.")
            row = {key: value.strip() for key, value in raw.items()}
            offer = validate_row(row, flyer, line)
            if offer["id"] in seen:
                raise ValueError(f"Riga {line}: offerta duplicata.")
            seen.add(offer["id"])
            offers.append(offer)
    reviewed = parse_pages(args.reviewed_pages, len(flyer["pages"]))
    complete = reviewed == list(range(1, len(flyer["pages"]) + 1))
    if complete and not offers:
        raise ValueError("Un catalogo senza prodotti non può essere dichiarato completo.")
    catalog.update(offers=offers, reviewed_pages=reviewed, completeness="reviewed" if complete else "partial", imported_at=now())
    write_catalog(catalog, args.output)
    print(f"Importati {len(offers)} prodotti. Pagine dichiarate revisionate: {len(reviewed)}/{len(flyer['pages'])}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    discovery = sub.add_parser("discover")
    discovery.add_argument("--listing-html", help="HTML locale per verifica offline")
    discovery.add_argument("--detail-html", help="HTML dettaglio locale per verifica offline")
    discovery.add_argument("--output", type=Path, default=CATALOG)
    discovery.set_defaults(run=discover)
    downloader = sub.add_parser("download", help="Scarica pagine e PDF di Casal Bertone in un archivio separato dal catalogo pubblicato")
    downloader.add_argument("--output", type=Path, default=ROOT / ".cache/flyers-casal-bertone")
    def download(args):
        from flyer_download import download_flyers
        download_flyers(args.output)
    downloader.set_defaults(run=download)
    importer = sub.add_parser("import")
    importer.add_argument("csv", type=Path)
    importer.add_argument("--reviewed-pages", default="", help="Pagine trascritte e controllate, es. 1-20 oppure 1,2,5-8")
    importer.add_argument("--output", type=Path, default=CATALOG)
    importer.set_defaults(run=import_csv)
    args = parser.parse_args()
    try:
        args.run(args)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Operazione interrotta: {error}\nIl catalogo precedente non è stato sovrascritto.\n")


if __name__ == "__main__":
    main()
