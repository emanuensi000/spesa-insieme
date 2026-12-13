## 0.3.11 — 11 dicembre 2026

- Ripristino del pulsante di aggiornamento manuale senza redirect.
- Cataloghi indipendenti, aggiornamento in foreground, verifica di pubblicazione e snapshot più robusti.
- Fallback testuale Conad senza foto non verificata; PDF da revisionare sfogliabile.
- Test e limiti nel report REPORT_TEST.md. Configurazione Supabase da verificare prima del rilascio.

## 0.3.10 ? 11 dicembre 2026

- Importazione di pi? edizioni ufficiali per Ipertriscount Casal Bertone e Spazio Conad Via Alberto Pollio, con selettore del volantino.
- Lettura delle date per pagina e riquadro, dei prezzi Conad impaginati in blocchi separati e dei prezzi in rosso nei volantini raster Ipertriscount.
- Le edizioni che non superano i controlli restano consultabili da Conad con un avviso; le loro righe dubbie non entrano nella ricerca prodotti.
- Verifiche e stato di attivazione nella [documentazione volantini](docs/AGGIORNAMENTO_VOLANTINI.md).

## Nota storica: precedente aggiornamento manuale volantini

- Aggiunto «Aggiorna volantini» nel modulo Spesa e nelle offerte: apre il workflow GitHub da avviare con «Run workflow» sul branch main, con un account autorizzato.
- Invariato il controllo automatico quotidiano delle 08:00 (Europe/Rome).

# OrganAIzer — cronologia delle versioni

## 0.3.9 — 10 dicembre 2026

- Lista unica in sezioni per sede, selezione manuale, cambio negozio con invalidazione del vecchio prezzo e snapshot persistiti tramite migrazione additiva 003.
- Pulsante Aggiorna volantini senza redirect GitHub: funzione server autenticata per owner/admin, registro durevole, cooldown, correlazione UUID, polling ed esiti verificati sui cataloghi pubblicati. Richiede provisioning Supabase separato.
- Controlli quattro volte al giorno, risultato per sede indipendente, manifest pubblico con hash/versioni, errori e freschezza. Network-first dei JSON pubblici con fallback offline.
- Gate prudenziale su copertura, prezzi/date e perdita di prodotti; conservazione dello snapshot precedente in caso di errore.
- Limiti live espliciti: fonte Ipertriscount bloccata dalla verifica del visitatore; nuova edizione Conad non pubblicata per geometrie non verificate. Nessuna nuova offerta reale dichiarata importata.
- Dettagli e stato QA: docs/REPORT_VOLANTINI_0.3.9.md.


## 0.3.8 — 29 novembre 2026

- Conad: le 348 offerte hanno foto dedicate del prodotto, senza il testo PDF dei prezzi. Le pagine originali restano inalterate. Le foto conservano le proporzioni nelle offerte, nei consigli, nella lista e nelle nuove chiusure.
- Zone touch distinte su confezione e prezzo, con ordine coerente per le vaschette sovrapposte. Le aree vengono abilitate dopo il caricamento dell'immagine.
- Corretti 122 riquadri compositi o associazioni della specifica edizione tramite mappe verificate visivamente e vincolate al checksum del PDF. Rettificati nomi e prezzi finali dove l'estrazione precedente aveva letto un prezzo barrato o il testo dell'offerta vicina.
- La schedule non pubblica più nuove edizioni Conad con foto mancanti o aree limitate ai prezzi. Le mappe della vecchia edizione non si applicano a un PDF differente; gli snapshot precedenti non possono ripristinare il vecchio formato geometrico.
- Conservati metadati e importi delle voci storiche; i relativi alias possono usare le foto corrette senza riscrivere gli scontrini.

## 0.3.7 — 29 novembre 2026

- Rimossi banner introduttivo delle offerte e relativa copia; la scheda si chiama Offerte.
- Offerte in righe compatte come i prodotti della lista: foto, nome, dettagli e prezzo, senza checkbox. Ogni tocco o attivazione da tastiera aggiunge un'unità; la quantità presente resta visibile.
- Prodotti consigliati sotto Sfoglia il volantino: acquisti ricorrenti su almeno due spese concluse negli ultimi 180 giorni, abbinati alle offerte attive oggi nei due negozi. Esclusi prodotti non acquistati, scaduti/futuri e già presenti nella lista. Stesse righe cliccabili per aggiungerli.
- Consigli calcolati nel browser sui dati del gruppo corrente o sullo storico locale. I riferimenti delle liste condivise autorizzano il recupero degli scontrini tramite le RPC esistenti; nessuna nuova migrazione Supabase. Abbinamento testuale prudente, senza inferire preferenze sanitarie o profili esterni.

## 0.3.6 — 29 novembre 2026

- Spazio Conad di Via Alberto Pollio 50 (010154): PDF ufficiale, 40 pagine e 348 prodotti estratti dal testo. Selezione del negozio nelle offerte; aggiunta touch e foto mantenute passando da un negozio all'altro.
- Modulo Spesa semplificato: senza sottotitolo e filtri, riquadri delle liste cliccabili, senza cerchio e pulsante Apri lista. Le azioni Modifica, Elimina e Condividi conservano i rispettivi permessi.
- Nella singola lista: gruppo e rinomina nascosti; Nuova lista diventa l'ultima scheda dello slider, con sfumatura distinta e navigazione da tastiera.
- Controllo quotidiano alle 08:00 Europe/Rome (ora legale inclusa). Identificazione delle nuove edizioni delle due sedi, estrazione locale senza API a pagamento, cache persistente e pubblicazione tramite artefatti con checksum, senza push automatici su main.
- Le letture automatiche sono parziali e dichiarate come tali. Se non vengono riconosciuti prodotti o date, oppure la fonte richiede una verifica umana, il catalogo pubblicato non viene sostituito con dati privi di associazioni touch. Il catalogo Triscount revisionato resta prioritario se le immagini sono le stesse.

## 0.3.5 — 29 novembre 2026

- Catalogo Gran Risparmio del 24 novembre–1 dicembre: 578 offerte trascritte e aree touch su tutte le 20 pagine; 19 voci Black Friday del 27–29 novembre e una voce valida solo il 1° dicembre.
- Prezzi finali stampati, formati multipli e condizioni conservati. Le 577 offerte Al costo e le relative foto passano nello storico; quelle già presenti nelle liste non vengono modificate.
- Le nuove build non possono più pubblicare un volantino privo di catalogo interattivo revisionato. Le aree vengono conservate anche quando il PDF cambia hash ma le immagini dell'edizione restano uguali.
- Test del catalogo corrente, prova browser di tutte le pagine con aggiunta/rimozione immediata e controllo della build realmente destinata al deploy. Le prove storiche dell'edizione Al costo usano una fixture esplicita, senza sostituire i controlli sul catalogo attivo.

## 0.3.4 — 20 novembre 2026

- Header condiviso tra Home, moduli, Profilo, Impostazioni e Spesa: stessi ingombri, allineamenti, spaziatura, tipografia e controlli.
- Nuovo marchio OrganAIzer con monogramma e spunta; lo stesso SVG è usato nel logo e nella favicon.
- Icone PWA 192/512, variante maskable e icona Apple 180 generate dallo stesso SVG, incluse nella versione della build e nella cache offline.
- Freccia Indietro nella stessa posizione a sinistra del logo; spazio riservato anche nella Home per evitare spostamenti del marchio.

## 0.3.3 — 20 novembre 2026

- Rimosse le azioni Indietro sotto il logo nella Spesa e nei moduli.
- Nuovo chevron senza asta a sinistra del logo, con area di tocco da 44 px e nome accessibile. Nei moduli, Profilo e Impostazioni riporta alla Home.

## 0.3.2 — 20 novembre 2026

- Liste della spesa: menu a tendina sostituito da pulsanti a pillola scorrevoli orizzontalmente, con lista attiva evidenziata, frecce da tastiera e selezione persistente.
- Ripristino backup: anteprima dei gruppi attuali e in arrivo, conteggi e conferma esplicita; annullamento senza sostituire dati, protezione dai cambi sessione e rollback su errore mantenuti.
- Preferenze: nuovo comando per tornare ai valori predefiniti.
- Corretto il salvataggio del gruppo attivo alla prima apertura locale e reso visibile l'avviso dei prodotti senza prezzo nella stima.
- Rafforzati i controlli comuni per titoli, date reali di calendario, quote e rimborsi.
- 102 ulteriori requisiti originari accettati con prove, più FUN-401 aggiunto su richiesta. La maggioranza era già implementata: il verbale distingue le nuove modifiche dal collaudo dell'esistente.
- 150 casi JavaScript totali, di cui 85 casi dedicati ai requisiti e 54 esecuzioni browser desktop/mobile. Nessun nuovo servizio esterno o migrazione del database.

## 0.3.1 — 20 novembre 2026

- Collegamento «Vai al contenuto principale» su entrambe le pagine e regioni principali nominate.
- Titolo specifico per la Spesa, intestazione principale e nomi accessibili per tutti i dialoghi.
- Focus visibile condiviso, margine di scorrimento per la barra fissa e controlli touch secondari da almeno 44 px.
- Preferenza di movimento ridotto applicata anche alle animazioni CSS e agli pseudo-elementi.
- Suite Playwright portabile: 12 esecuzioni desktop/mobile, con controlli prima del deploy e tracce/screenshot conservati in caso di errore.
- Accettazione di 12 requisiti documentata in `docs/ACCETTAZIONE_0.3.1.md`; copertura parziale degli altri flussi esplicitata.

## 0.3.0 — 16 novembre 2026

- Ripristino di backup JSON **solo per la modalità locale**, con controllo di formato, dimensioni, gruppi, identificativi, elementi e limiti; conferma obbligatoria prima di sostituire i dati.
- Esportazione locale ora identificata da formato, versione dello schema e data di esportazione; continua a includere la vista dello storico delle spese, ma **il ripristino NON reimporta lo storico degli scontrini**.
- Service worker: cache limitata alle risorse statiche allowlist; URL di invito, parametri OAuth, navigazioni personalizzate e risposte dinamiche non vengono salvati nella cache. Navigazione offline sulla shell locale.
- Test automatici per backup, rifiuto dati malevoli e normalizzazione dei dati locali.
- Aggiornamento versionamento coerente con la build e istruzioni di pubblicazione e limiti operativi.
- Integrazione revisionata: controlli di versione, proprietà pericolose, date e quote nei backup; ripristino interrotto in caso di cambio account; cache statica coerente per build, esclusione di risposte autenticate, private, no-store e redirect.
- Conservate integralmente sincronizzazione silenziosa a 30 secondi, più liste per gruppo e recupero delle code offline della 0.2.2.

## 0.2.2 — base ricevuta

- Gestione gruppi, accesso, attività, turni, appuntamenti, pagamenti condivisi, modulo Spesa, riepiloghi, offline e sincronizzazione Supabase predisposte.
- Il funzionamento remoto dipende dalle migrazioni e dai provider Supabase attivati; vedere README e documenti di attivazione.

### Ricerca volantini dalle liste della spesa

- Nuovo comando «Cerca nuovi volantini» accanto ad «Apri spesa e volantino» e nella schermata offerte.
- Ricerca e download delle edizioni ufficiali di Spazio Conad via Pollio 50 e Ipertriscount Casal Bertone, con scelta del negozio e dell'edizione, navigazione per pagine e aggiunta manuale dei prodotti dalle nuove pagine.
- Corretto il riconoscimento del raggruppamento nella nuova pagina Ipertriscount. Le nuove edizioni conservano le offerte precedenti nello storico senza riutilizzarne prezzi o zone cliccabili.
- L'avvio dall'app richiede la funzione Supabase `refresh-flyers` e un segreto GitHub server. Istruzioni in `docs/AGGIORNAMENTO_VOLANTINI.md`; il deploy Pages non attiva la funzione.
