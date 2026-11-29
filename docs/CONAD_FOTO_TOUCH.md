# Foto e touch Conad

Il difetto precedente nasceva dall'uso del rettangolo di descrizione/prezzo sia come ritaglio fotografico sia come zona touch. Ora i dati hanno tre geometrie distinte:

- `photo_region`: l'oggetto nella pagina originale.
- `price_region`: il prezzo stampato.
- `touch_regions`: le zone cliccabili; comprendono foto e prezzo, senza riempire automaticamente tutto lo spazio fra i due.

`photo_path` rimanda a una foto dedicata sotto `flyers/conad-photo-.../page-01.jpg`. È ricavata da una copia del PDF nella quale viene rimosso il solo livello di testo: le immagini dei prodotti sono conservate, i prezzi tipografici non diventano parte della foto. Il PDF e le quaranta pagine del volantino pubblicato rimangono gli originali con tutti i prezzi. La convenzione dei percorsi rimane compatibile con le foto ammesse dalle RPC esistenti, senza modifiche SQL.

La ricostruzione considera le immagini frammentate del PDF e i pannelli delle offerte. I casi compositi dell'edizione con SHA-256 indicato in `data/conad-geometry-f5eec9e2b330c857.json` hanno 122 correzioni visive esplicite. Non vengono trasferite a PDF con checksum diverso. Le vaschette di frutti di bosco rispettano l'ordine visibile di sovrapposizione; un punto coperto dal prodotto davanti appartiene al prodotto davanti.

I metadati di geometria hanno versione 2. Una nuova edizione senza foto o aree complete viene segnalata come da revisionare, lasciando il catalogo precedente. La build verifica le geometrie, l'esistenza delle foto e la copertura di entrambi i bersagli. La cache dello schedule non può sovrascrivere il catalogo con una versione geometrica precedente.

Gli alias delle voci già inserite mantengono nomi, importi e validità originali; cambiano soltanto i riferimenti alla foto quando è disponibile la correzione. Le nuove offerte mostrano i dati rettificati sul PDF, compresi i prezzi finali delle pagine Black.

## Prove

- `tests/test_conad_geometry.py`: checksum dell'edizione, punti sulle confezioni indipendenti dall'estrattore, raggruppamento dei frammenti, tutte le risorse fotografiche e test sintetico che verifica la rimozione del testo prezzo senza alterare il PDF originale.
- `tests/browser/conad-touch-geometry.spec.mjs`: tocchi reali sulle confezioni di caffè, pasta e latte e sui rispettivi prezzi; verifica della foto in lista. Controlla più punti di ogni foto e il prezzo di tutte le 348 offerte sulle 40 pagine, su desktop e mobile.
- Restano le suite JavaScript, Python e browser delle altre funzionalità.
