> Aggiornato dalla release 0.3.9: vedere [configurazione corrente, orari e limiti](AGGIORNAMENTO_VOLANTINI.md). Il seguito documenta la precedente configurazione quotidiana.

# Volantini e controllo quotidiano

La schedule è `0 8 * * *` con `timezone: Europe/Rome`: ogni giorno alle 08:00 italiane, anche con ora legale. GitHub può ritardare l'avvio. Il nome storico del workflow resta **Scarica volantini Casal Bertone**, ma vengono controllati entrambi i negozi.

## Sedi consentite

- Ipertriscount Casal Bertone, Via di Portonaccio 72, sede 17. La selezione viene confermata nell'elenco o nella pagina ufficiale della stessa sede.
- Spazio Conad, Via Alberto Pollio 50, Roma, `anacanId=010154`. Il link iniziale è `Spazio-Conad-Fascia3-Bis`. Il controllo legge l'elenco ufficiale della sede e sceglie il volantino nazionale corrente; quando scade passa all'edizione successiva, senza dipendere dal vecchio slug.

## Aggiornamento e persistenza

`scripts/sync_flyers.py` verifica separatamente i due negozi. Per Triscount confronta identificativo e URL delle immagini, che contengono il timestamp dell'edizione; per Conad confronta URL del PDF e ultima modifica. Le edizioni identiche non riscaricano le immagini o il PDF.

Le nuove edizioni vengono preparate in staging. Il lettore PDF locale estrae prezzi espliciti e descrizioni vicine; le pagine immagine usano Tesseract italiano/inglese. Nessuna chiave AI o servizio a pagamento è richiesto. Installazione: `python -m pip install -r scripts/requirements-flyers.txt`, più Tesseract con le lingue `ita` e `eng` per l'OCR.

Le offerte risultanti sono **automatiche e parziali**, non revisionate. Non è garantita la lettura di tutti i prodotti, dei limiti per carta fedeltà o di validità particolari. Nell'app queste condizioni sono evidenti e ogni voce rimanda alla pagina originale. Se prezzi, descrizioni o date della nuova edizione non sono leggibili, serve una revisione manuale: non si inventano dati. Nessuna estrazione futura di Triscount è certificata dal catalogo corrente, che rimane quello revisionato manualmente.

I cataloghi vengono conservati in uno snapshot in cache GitHub Actions e, quando cambiati, in un artefatto di 30 giorni. La build recupera l'ultima cache o l'artefatto esatto della schedule, verifica percorsi, checksum e associazioni delle aree touch e poi pubblica. Le correzioni manuali del repository prevalgono su letture automatiche delle stesse immagini. Le foto delle precedenti edizioni vengono conservate per liste e storico.

La cache può essere rimossa da GitHub: in quel caso il controllo riparte dai cataloghi inclusi nel repository e acquisisce nuovamente le edizioni successive. Il workflow ha `contents: read`; non modifica main né richiede un token con scrittura sui contenuti. Per fissare permanentemente un'edizione nei sorgenti si può importare lo snapshot revisionato e fare un normale commit.

## Fonte non disponibile

Una verifica umana esplicita o un rifiuto HTTP 403/406/429 rinvia il controllo di quella fonte, conservando il catalogo. Date o prodotti non leggibili producono lo stato **da revisionare**: l'altra sede può comunque essere aggiornata. I blocchi non vengono aggirati. Errori inattesi di parser, integrità o rete rimangono errori visibili: il riepilogo distingue aggiornato, invariato, rinviato, da revisionare ed errore.

## Verifiche

- `python -m unittest discover -s tests -p 'test_*.py'`: selezione esclusiva della sede, cambio edizione Conad, associazione prezzo/descrizione, esclusione di prezzi al kg e ambigui, snapshot, checksum e precedenza alla revisione manuale.
- `npm test`: suite applicativa, database, cache e sicurezza.
- `npm run test:e2e`: desktop e mobile; nuovo test `shopping-refresh.spec.mjs` per liste cliccabili, pulsanti indipendenti, selezione del negozio e aggiunta touch Conad.
- La pipeline verifica entrambi i cataloghi costruiti, non solo i sorgenti.
