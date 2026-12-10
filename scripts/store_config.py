"""Physical stores enabled for this release. Historical stores are not acquisition sources."""
import json
from pathlib import Path
STORES={s['store_id']:s for s in json.loads((Path(__file__).resolve().parents[1]/'public/data/stores.json').read_text())['stores']}
if set(STORES)!={'ipertriscount-17','conad-010154'}:
    raise ValueError('This release permits only the two verified physical stores.')
