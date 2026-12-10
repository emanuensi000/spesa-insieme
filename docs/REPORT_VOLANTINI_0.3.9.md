# Report release 0.3.9 — 10 dicembre 2026

## Esito complessivo

**NON soddisfatta la definizione completa di done live.** Implementati grouping e metadati persistenti, funzione di dispatch autenticata, workflow comune quattro volte al giorno, pubblicazione diagnostica, isolamento degli esiti e rivalidazione PWA. Restano bloccati acquisizione corrente delle due sedi, provisioning Supabase e prova end-to-end reale del pulsante. Nessuna offerta inventata o nuova importazione dichiarata riuscita.

## Repository e baseline

Codespace iniziale su `main` a `8f93a0c`, con modifiche locali preesistenti. Remoto ufficiale `https://github.com/emanuensi000/spesa-insieme`, branch predefinito effettivo `main`, Actions abilitate, branch non protetto alla lettura API. Prima dell’integrazione le modifiche locali sono state conservate in `stash@{0}` (`preserve preexisting flyer work before release integration`), senza cancellare lo stash. Fast-forward a `9baf5ce`, integrazione dei cambi pertinenti usando gli adapter remoti più recenti. Nessun reset, force push, modifica di segreti o lista utente. Nessun AGENTS.md trovato nel workspace/parent. Versione letta dal remoto 0.3.8, portata a 0.3.9 con lockfile e footer generato allineati.

Fonti verificate: [Ipertriscount sede 17](https://www.ipertriscount.it/punti-vendita/17-casal-bertone-via-di-portonaccio-72), [Spazio Conad 010154](https://www.conad.it/ricerca-negozi/spazio-conad-via-alberto-pollio-50-00159-roma--010154). L’indirizzo commerciale ufficiale Ipertriscount è via di Portonaccio 72, nel quartiere Casal Bertone. Non è stata selezionata una sede simile.

Prova schedulata storica osservata: [48415353632](https://github.com/emanuensi000/spesa-insieme/actions/runs/48415353632), 9 dicembre, evento `schedule`, verde Actions. La successiva [48415482850](https://github.com/emanuensi000/spesa-insieme/actions/runs/48415482850) non prova un nuovo import: il codice precedente saltava la build senza artefatto. I log mostrano anche assenza dello snapshot da mettere in cache. Il verde del controllo non garantiva nuovi prodotti nell’app.

| Sede | Snapshot iniziale | Offerte salvate | Valide 10/12 | Esito smoke live 16:19 UTC | Dopo |
|---|---|---:|---:|---|---|
| Ipertriscount 17 | 946, 24/11–01/12; import 29/11 | 578 | 0 | Verifica del visitatore richiesta | Snapshot conservato, 0 valide |
| Conad 010154 | PDF f5eec9e2b330c857, 20/11–29/11 | 348 | 0 | PDF corrente raggiungibile; associazioni foto/geometrie insufficienti | Snapshot conservato, 0 valide |

Evidenza non sensibile, hash/versioni e motivi: [baseline JSON](evidence/flyers-baseline-2026-12-10.json). I dati scaduti rimangono nello storico e nel filtro esplicito, non nella ricerca standard. Il numero di offerte conservate non è un numero di nuove offerte importate.

## Cause dimostrate e correzioni

- La copia del Codespace precedeva gli aggiornamenti Conad/OCR del remoto. Gli adapter esistenti sono stati integrati, non riscritti con fonti alternative non verificate.
- Il pulsante precedente era un link esterno a GitHub e le istruzioni chiedevano Run workflow. Sostituito da POST server-side, con token solo server, Auth e ruolo owner/admin.
- La bozza locale del servizio era pubblica e il cooldown dipendeva solo dalla lista dei run GitHub. Sostituiti con verifica sessione/ruolo e claim PostgreSQL durevole serializzato.
- Il vecchio service worker restituiva il JSON dalla cache anche quando il client richiedeva rivalidazione. I JSON pubblici ora usano rete e fallback offline; risposte autenticate escluse.
- Un errore inatteso per una sede impediva la pubblicazione dell’altra. Ora il risultato è per sede, con snapshot indipendente e manifest distribuito anche per FAILED/NO_CHANGES.
- Cataloghi del repository scaduti; l’estrazione automatica esisteva già sul remoto ma non superava gli attuali vincoli di pubblicazione. Aggiunto controllo prudenziale di copertura/calo/prezzi/date. Non si può dichiarare risolta l’acquisizione corrente: il sito Ipertriscount impone verifica e Conad richiede ancora revisione geometrica.
- Le righe lista non conservavano la sede/offerta esplicita e il merge non distingueva i negozi. Aggiunti campi snapshot via migrazione 003 e grouping derivato nella stessa lista, con modifica sede e invalidazione della promozione precedente.

## Matrice requisiti

PASS indica implementazione e prova locale ove specificato; BLOCKED indica dipendenza reale non risolta; FAIL indica requisito ancora incompleto, non un test nascosto.

| ID | Stato | Prova / limite |
|---|---|---|
| FLY-001–004 | PASS | Percorso sopra, log storici e baseline versionata; smoke reale senza scritture utente |
| FLY-005 | PASS | Config sole due sedi `public/data/stores.json`; adapter indipendenti |
| FLY-006 | FAIL | Discovery locale verificata; Conad seleziona ancora una sola edizione, non tutte le concomitanti |
| FLY-007 | BLOCKED | PDF/OCR locale esistente; nuova edizione Conad non supera le geometrie; Iper fonte bloccata |
| FLY-008 | FAIL | Timeout, retry limitati, magic/checksum e pagine presenti; ETag/Last-Modified condizionali non completati |
| FLY-009 | PASS parziale | Giorni Rome e rollover anno testati; fonti attuali non pubblicate |
| FLY-010–012 | FAIL | Evidenza testo/prezzo e revisione hash automatiche; gate preserva snapshot. Estrazione completa, schema ricco e quarantena riga per riga non completati |
| CAT-001–003 | PASS | Pipeline unica, snapshot checksum → artifact esatto → Pages; risultati independent/NO_CHANGES provati con fixture |
| CAT-004–006 | PASS locale | Scadenze runtime, snapshot liste, UTC/Rome, revalidation foreground e JSON network-first; installazione PWA reale non collaudata |
| CAT-007 | BLOCKED live | Ricerca e filtro sedi implementati; zero offerte correntemente valide ottenute dalle fonti |
| JOB-001–002 | PASS configurazione | Quattro schedule Europe/Rome, workflow_dispatch, lock senza cancel, timeout, minimi permessi; nuova schedule futura non ancora osservata |
| JOB-003–007 | PASS locale / BLOCKED runtime | Endpoint fisso, auth/ruoli, claim/cooldown durevoli, UUID e riconciliazione; funzione/segreto da provisionare |
| JOB-008–011 | PASS locale | Stato osservato, manifest e hash cataloghi, esiti italiani, freshness; la prova reale app→Edge→Actions→Pages resta bloccata |
| LIST-001–004 | PASS locale | Tre gruppi stessa lista, identità sede/offerta, migrazione additiva, selezione/cambio sede, prezzo invalidato |
| LIST-005 | PASS locale / BLOCKED remoto | Coda idempotente e token lista mantenuti; migrazione non applicata su Supabase remoto |
| LIST-006–007 | PASS locale | Conteggi unità e stime parziali, controlli E2E desktop/mobile e viewport 360, screenshot senza overflow |

## Matrice QA

| Test | Stato | Evidenza / limite |
|---|---|---|
| T01 | BLOCKED | Smoke reale: richiesta verifica visitatore Ipertriscount; nessun bypass |
| T02 | BLOCKED | Pagina locale e PDF Conad disponibili; nuova geometria non pubblicabile. Fixture sede sbagliata esclusa |
| T03 | PASS parziale | Suite download/parser/PDF e geometrie; PDF raster live corrente non importato, viewer JS non usato dalle fonti selezionate |
| T04 | PASS locale | Revisioni, checksum, import ripetuto e precedenza revisione manuale nei test Python |
| T05 | PASS locale | Giorni inclusivi, fine anno e validità date; scadenza anche senza nuovo refresh |
| T06 | PASS locale | `test_refresh_pipeline.py`: un errore conserva snapshot dell’altra sede, FAILED e NO_CHANGES con conteggi reali |
| T07 | PASS locale | Gate copertura <60%, perdita >60%, prezzi/date anomali; fallimento non sovrascrive i cataloghi |
| T08 | PASS parziale | Schedule storica osservata; configurazione quattro finestre nuova, futura esecuzione non certificata |
| T09 | PASS mock / BLOCKED live | Browser: una POST, nessuna navigazione, manifest e hash; Edge test UUID esatto, risposta 204, timeout ambiguo. Nessuna prova reale del pulsante finché manca provisioning |
| T10 | PASS parziale | Auth/ruoli/origine, segreto non restituito, doppio claim, offline, timeout, rifiuti API implementati; rifiuti GitHub 401/403/404/422/429, 204 e risposta con run ID verificati con fixture individuali |
| T11 | PASS locale / BLOCKED live | Cataloghi network-first, foreground, hash pubblicazione e versioni; nessun nuovo prodotto reale importato |
| T12 | PASS | Browser: 2 Iper + 2 Conad + 1 libero → tre gruppi, stesso nome distinto |
| T13 | PASS | Quantità/check/rimozione e chiusure nella regressione; nuova sede, prezzo invalidato e reload nei test nuovi |
| T14 | PASS locale / BLOCKED remoto | Migrazione 003 ripetuta su PGlite; token errato e accesso registro negati, test gruppi esistenti; due account remoti non utilizzati |
| T15 | PASS locale | Nuovi casi desktop/mobile, screenshot per tre esiti e grouping; 360 px nel caso mobile; prima regressione 77/80, due assert intestazioni corretti, un crash Chromium; ricontrollo 66/66 e regressione completa successiva 80/80 |
| T16 | PASS locale | 174 JavaScript finali (173 nella prima CI), 59 Python locali (57 nella prima CI), build; nessun lint/typecheck configurato nel progetto. CI e deploy Pages riusciti, run 48594828928 |
| T17 | PASS deploy / BLOCKED app completa | Pages verificato con hash/versioni. Dispatch tentato una volta e negato 403; Edge e migrazione assenti (404). Nessuna modifica di produzione Supabase o liste utente |

I test mock non attestano un import live. La migrazione 003 è stata eseguita solo sul PostgreSQL locale dei test; nessuna modifica al database remoto. Nessun nuovo PDF/immagine della fonte committato. Gli screenshot di QA usano prodotti sintetici e restano in `test-results/` ignorato da Git; la CI conserva quelli di errore.

## Operazioni esterne residue

Applicare migrazione 003 dopo 002 e distribuire la funzione con `FLYER_GITHUB_TOKEN` persistente. Istruzioni complete in [AGGIORNAMENTO_VOLANTINI.md](AGGIORNAMENTO_VOLANTINI.md). Il token GitHub della sessione non è un segreto runtime persistente; la lettura dei segreti Actions è stata negata (403), non sono stati estratti valori. Non è disponibile accesso amministrativo Supabase. Verifica read-only remota: GET `/functions/v1/refresh-flyers` → HTTP 404; POST read-only `/rest/v1/rpc/shopping_offer_schema_version` → HTTP 404. Entrambi assenti al controllo del 10 dicembre. È stata cercata una fonte alternativa: la pagina pubblica DoveConviene corrisponde all’indirizzo ma non fornisce un’edizione corrente verificabile; Cedigros espone un PDF della stessa insegna senza un collegamento verificato alla sede specifica, quindi non è stato importato. Anche gli URL ufficiali senza www richiedono verifica nel runner. Per sbloccare le fonti serve una sorgente ufficiale accessibile per Ipertriscount oppure la revisione consentita della nuova edizione; per Conad occorre completare associazioni foto/geometrie senza ridurre il controllo esistente.

Il deploy frontend è autorizzato esplicitamente dall’utente. Il processo di release segue `main` → workflow Pages, senza bypass di branch protection. Esiti commit/run e verifica pubblicazione vanno aggiunti nel verbale di deploy.


## Verbale di deploy osservato

- Commit funzionale **`a3476870c7692b9c3a68cb95b77f614974431dd5`** su `main`, push riuscito senza force. Nessuna PR: pubblicazione diretta esplicitamente autorizzata dall’utente, branch non protetto.
- [Run Pages **48594828928**](https://github.com/emanuensi000/spesa-insieme/actions/runs/48594828928): source/build/deploy **SUCCEEDED**, pubblicazione completata il 10 dicembre alle **16:39:17 UTC**. Prima CI: **173 JavaScript, 57 Python, 80 E2E**; altri due test Python di download/Retry-After aggiunti e superati successivamente (59 locali).
- [App pubblicata](https://emanuensi000.github.io/spesa-insieme/): controllo HTTPS read-only **16:39:38 UTC**, footer `v0.3.9`, assenza del vecchio redirect al workflow; SHA-256 dei cataloghi serviti uguali alle versioni del manifest. 578 offerte Ipertriscount e 348 Conad conservate, **0 attive per ciascuna sede**. [Evidenza JSON](evidence/deployment-0.3.9.json).
- Tentato **un solo dispatch live** di `flyers.yml` su `main` con UUID univoco. GitHub ha risposto **403 Resource not accessible by integration**. Nessun run di acquisizione avviato da questa sessione, nessun `run_id` da dichiarare per quel tentativo. La credenziale consente push e lettura run ma non Actions: write. Non sono state cercate scorciatoie per aggirare il rifiuto.
- Il workflow è stato integrato nel branch predefinito e la schedule è configurata. Una futura run schedulata della nuova configurazione non è stata osservata durante questa consegna.
- La nuova Edge Function e la migrazione 003 **non sono distribuite su Supabase**. Per l’operatività dall’app serve il provisioning iniziale documentato; nessun token persistente è stato generato o salvato da questa sessione.
- Il verbale e i test aggiuntivi sono consegnati con un successivo commit; il relativo push ripercorre lo stesso deploy Pages. Non cambia la versione applicativa né i cataloghi.

Revisione finale: l’aggiunta di offerte future viene rifiutata fino alla data iniziale, anche nel viewer o con filtro esplicito; test del gestore reale aggiunto. Nessuna modifica alle offerte già salvate.
