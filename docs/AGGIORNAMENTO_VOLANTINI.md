> Aggiornamento 0.3.11: pulsante ripristinato in Offerte; controllo artefatti anche con cache presente; fallback testuale Conad; edizione senza prodotti verificati segnalata come da revisionare. Vedere `REPORT_TEST.md` e `DEPLOY.md` nella radice.

# Volantini, cataloghi e lista unica — 0.3.9

## Architettura e fonti

PWA JavaScript senza framework su GitHub Pages; liste JSONB in Supabase con RPC tokenizzate, Auth e ruoli dei gruppi OrganAIzer. Nessun nuovo database o servizio a pagamento. Configurazione delle sole fonti attive: [`public/data/stores.json`](../public/data/stores.json).

- **Ipertriscount Casal Bertone**, via di Portonaccio 72, Roma, sede ufficiale **17**: [pagina negozio](https://www.ipertriscount.it/punti-vendita/17-casal-bertone-via-di-portonaccio-72). “Via di Casal Bertone” nel brief non è l’indirizzo pubblicato dal negozio. Discovery dalla card verificata nell’elenco e dalla pagina sede; nessun fallback su altre sedi. Un volantino comune ad altre sedi viene usato esclusivamente dopo aver confermato Casal Bertone.
- **Spazio Conad**, via Alberto Pollio 50, Roma, identificativo **010154**: [pagina negozio](https://www.conad.it/ricerca-negozi/spazio-conad-via-alberto-pollio-50-00159-roma--010154). PDF dal collegamento presente nell’elenco della sede con `anacanId=010154`. Non viene usato un catalogo nazionale trovato fuori dalla pagina locale.

Flusso: discovery ufficiale → download controllato → PDF/testo/OCR italiano locale → associazione prezzo/descrizione → gate qualità e geometrie touch → staging indipendente per sede → snapshot con checksum → artefatto GitHub → workflow Pages → build verificata → cataloghi JSON serviti dalla PWA. La ricerca usa solo offerte valide oggi per impostazione iniziale; futuri e scaduti richiedono un filtro esplicito. La scadenza dipende dal giorno Europe/Rome anche senza nuova importazione. I prodotti già in lista mantengono prezzo e scadenza annotati.

`scripts/sync_flyers.py` è l’unica pipeline per schedule e dispatch. Le due sedi sono isolate: un errore non annulla il risultato verificato dell’altra. `SUCCEEDED`, `NO_CHANGES`, `PARTIAL_SUCCESS`, `FAILED` sono esiti dell’import nel manifest, distinti dal verde Actions: il job è verde quando ha prodotto lo snapshot diagnostico distribuibile, anche se le fonti hanno fallito. Non equivale a nuove offerte. Il manifest pubblico `data/refresh-status.json` contiene versione SHA-256 per sede, timestamp UTC, esiti, conteggi e motivo del fallimento; nessun dato lista/utente.

Snapshot in cache Actions, con ripristino dall’ultimo artefatto disponibile se la cache manca; artefatti 30 giorni. Pages scarica l’artefatto dell’esatto run padre tramite `workflow_run`: non dipende da un push generato con `GITHUB_TOKEN`. Il deploy statico conserva l’ultimo sito; cache/artefatti non sono un backup permanente. Se entrambi vengono rimossi si riparte dai cataloghi nel repository. Fissare nei sorgenti gli snapshot revisionati quando si desidera una conservazione permanente. Una nuova correzione manuale prevale sugli snapshot automatici delle stesse immagini.

## Controlli automatici

Schedule: **00:17, 06:17, 12:17, 18:17 Europe/Rome**, configurabile in `.github/workflows/flyers.yml`. GitHub può ritardare o saltare l’avvio; non è una garanzia al minuto. Concorrenza serializzata, senza cancellazione del run in corso. Il manifest espone la freschezza; l’app avvisa dopo 12 ore senza controlli. La sostituzione di un run pending da parte di GitHub viene rilevata come CANCELLED.

Il controllo valuta copertura delle pagine, validit?, associazione del prezzo e geometria di ogni edizione. Il confronto numerico con il vecchio catalogo revisionato non ? usato come soglia per accettare un diverso volantino. Le edizioni Conad con copertura insufficiente restano consultabili con un avviso quando almeno un catalogo di prodotti della sede supera i controlli. I riquadri ambigui restano fuori dalla ricerca. L?estrazione ? parziale e il volantino ufficiale resta il riferimento.

La release 0.3.10 recupera il lavoro locale su edizioni concomitanti e scadenze di pagina o di riquadro. I prezzi del PDF Conad sono associati anche quando euro e centesimi sono separati nel layout. Per le immagini Ipertriscount si usa inoltre una lettura mirata dei prezzi in rosso. Le correzioni verificate manualmente su Ipertriscount si applicano solo al checksum della pagina verificata. Quando la fonte richiede una verifica del visitatore, l?importazione viene rinviata. Le richieste condizionali ETag/Last-Modified restano da completare.

## Attivazione una tantum

Richiede amministrazione Supabase, non disponibile in questa sessione. GitHub Pages non applica SQL e non pubblica Edge Functions.

1. Su un database che ha già schema base e migrazione `002_shopping_history.sql`, provare e applicare **`supabase/migrations/003_flyer_refresh.sql`**. È additiva e ripetibile: conserva liste, token, tombstone e protezioni di chiusura. Non rieseguire lo schema base. Il registro privato serializza claim e cooldown via advisory lock PostgreSQL; accesso RPC solo `service_role`, nessun accesso browser. Retention richieste 30 giorni.
2. Provisionare un token persistente GitHub App oppure fine-grained PAT limitato a `emanuensi000/spesa-insieme`, **Actions: read/write**, Metadata: read. Impostarlo come segreto Edge **`FLYER_GITHUB_TOKEN`**. Non usare il token temporaneo del Codespace o del runner.
3. Segreti opzionali: `FLYER_ALLOWED_ORIGINS` (default `https://emanuensi000.github.io`), `FLYER_COOLDOWN_SECONDS` (default 600, limiti 60–3600). `SUPABASE_URL` e `SUPABASE_SERVICE_ROLE_KEY` sono variabili server fornite da Supabase. Non copiarle nel frontend o nelle variabili pubbliche Actions.
4. Pubblicare con CLI amministrativa autenticata: `supabase functions deploy refresh-flyers --project-ref ydmwbftnaksqiwbljtlg --no-verify-jwt`. Il gateway non verifica il formato JWT, ma **la funzione valida ogni sessione con `/auth/v1/user` e verifica tramite RPC il ruolo owner/admin** prima di usare GitHub. Origine consentita non è autenticazione. Nessun bypass locale.
5. Pubblicare il frontend/workflow su `main` secondo il processo Pages esistente. Provare il pulsante da un account owner/admin. Utenti locali e membri senza ruolo ricevono un errore esplicito, non un redirect GitHub.

Il click fa una POST autenticata alla funzione, claim durevole, dispatch server-side del solo workflow `flyers.yml` sul solo `main`, UUID in `run-name` e manifest. GET riconcilia la richiesta esatta, mai l’ultimo run. Timeout ambiguo conserva UNKNOWN prima di qualsiasi nuovo invio. La funzione distingue rifiuti 401/403/404/422/429, limita il cooldown e non accetta owner/repo/ref dal browser. Il browser riprende la richiesta dopo reload e verifica hash dei due cataloghi pubblicati prima di mostrare l’esito. Polling ogni 15 secondi, limite 90 minuti; non si interrompe il job cambiando pagina. Un dispatch accettato non è una prova di pubblicazione.

## Liste e compatibilità

`store_id` e `offer_id` nullable, validità e condizioni sono snapshot di ogni unità; il prezzo resta quello già supportato dalla lista. La vista raggruppa prima per negozio, poi con le regole quantità esistenti. Le voci storiche senza relazione certa restano “Senza supermercato”. Il gruppo del negozio storico non attiva alcuna nuova fonte. Aggiunta manuale con scelta facoltativa; cambio negozio cancella prezzo, offerta e nota promozionale precedenti. Nessuna fusione fra sedi diverse. Contatori unità da acquistare/totali e subtotali stimati con unità senza prezzo escluse.

Senza migrazione 003 le modifiche con supermercato non sono confermate dal client come sincronizzate: restano in coda con errore esplicito. Applicare la migrazione prima dell’uso condiviso della nuova funzione. Le operazioni restano idempotenti e autorizzate con il token della stessa lista. I vecchi client continuano a usare add/check/delete.

## Cache, diagnosi e rollback

I JSON pubblici del catalogo sono network-first con fallback offline; shell e risorse statiche restano nella cache della build. Le risposte autenticate e Supabase non sono memorizzate dal service worker. Nessun query-string casuale di cache busting. Al ritorno in foreground il catalogo viene rivalidato; il refresh ricontrolla i dati serviti senza reinstallazione/logout.

- “Accedi…”: servono sessione valida e ruolo owner/admin; non fornire il token GitHub all’utente.
- Servizio non configurato / 404: pubblicare Edge Function e configurare segreto runtime.
- RPC mancante / supermercato non sincronizzato: applicare 003 dopo 002.
- UNKNOWN: invio incerto o run non ancora osservato; la richiesta viene riconciliata senza dispatch immediati ripetuti.
- PUBLISHING prolungato: consultare manifest e run Pages correlato; non dichiarare successo finché hash/versioni non coincidono.
- Verifica del visitatore / nuova edizione da revisionare: catalogo precedente conservato; nessun aggiramento e nessuna offerta inventata.

Rollback applicativo: revert del commit release e nuovo deploy Pages. Non eliminare tabelle/colonne o ripristinare liste dai cataloghi. La migrazione è compatibile con i vecchi client; per disattivare il trigger revocare il segreto Edge senza cancellare il registro. Report e prove in [REPORT_VOLANTINI_0.3.9.md](REPORT_VOLANTINI_0.3.9.md).
