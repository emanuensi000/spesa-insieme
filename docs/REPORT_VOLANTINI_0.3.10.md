# Verifica della release 0.3.10

Ripresa dal commit de0ed65 della 0.3.9 presente su main dopo il crash del Codespace. Le modifiche locali preesistenti sono state conservate e la release è stata integrata in una copia isolata. La [matrice 0.3.9](REPORT_VOLANTINI_0.3.9.md) documenta la baseline e i controlli già eseguiti su liste, RPC, ruoli e cache.

## Prima e dopo

- La 0.3.9 serviva 578 offerte Ipertriscount e 348 Conad, tutte scadute l’11 dicembre. Il manifesto pubblico più recente alla ripresa era del 10 dicembre.
- In locale, la fonte ufficiale Ipertriscount ha restituito Sottocosto in festa!, 2–11 dicembre, con 170 offerte su 24 pagine. Il riquadro Tre Marie a pagina 4 conserva il periodo 6–8 dicembre, verificato sul checksum della pagina.
- La prova Conad ha validato 406 offerte su cinque edizioni e 116 pagine. Buone Feste, dal 10 al 27 dicembre, ha fornito 341 offerte. Due edizioni tematiche sono sfogliabili, con offerte escluse dall’indice a causa della copertura insufficiente.
- Il [primo dispatch reale](https://github.com/emanuensi000/spesa-insieme/actions/runs/48778162161) è stato accettato, ma il recupero degli artefatti chiamava un metodo Octokit inesistente. La correzione è nel commit 725ec16.

## Verifiche

| Requisiti o test | Stato | Evidenza |
|---|---|---|
| FLY-001–007, T01–03 | PASS locale | Discovery delle sole sedi 17 e 010154, PDF nativi e raster, immagini, scelta di più edizioni. |
| FLY-008 | PASS parziale | Retry e integrità controllati. Richieste condizionali ETag/Last-Modified da completare. |
| FLY-009–012, T04–07 | PASS parziale | Date per riquadro, prezzo e pagina verificati a campione, scadenze inclusive, precedenza revisione e filtro per copertura. OCR e metadati commerciali restano parziali. |
| CAT-001–007, T11 | PASS locale | Snapshot versionato, conservazione per sede, ricerca per validità e selezione delle edizioni; verifica online nel verbale sotto. |
| JOB-001–002, T08 | PASS configurazione | Quattro finestre Europe/Rome e un workflow condiviso. |
| JOB-003–011, T09–10 | BLOCKED per il pulsante live | La prova GitHub via API è separata dall’Edge Function. Verifica di produzione: endpoint Supabase e RPC schema 003 entrambi HTTP 404. |
| LIST-001–007, T12–15 | PASS locale | Raggruppamento e snapshot provenienti dalla 0.3.9, isolamento delle pagine per edizione, regressione browser; sincronizzazione remota dei nuovi campi in attesa di migrazione 003. |
| T16 | PASS | 63 test Python locali, test JavaScript e CI del [deploy 0.3.10](https://github.com/emanuensi000/spesa-insieme/actions/runs/48778429635). |

Per attivare il pulsante da un account amministratore servono migrazione 003, distribuzione di refresh-flyers e configurazione del segreto FLYER_GITHUB_TOKEN. [Istruzioni](AGGIORNAMENTO_VOLANTINI.md#attivazione-una-tantum).

## Verbale live

- PWA 0.3.10 verificata su [GitHub Pages](https://emanuensi000.github.io/spesa-insieme/). [Deploy applicativo](https://github.com/emanuensi000/spesa-insieme/actions/runs/48778429635).
- [Import reale 48778433395](https://github.com/emanuensi000/spesa-insieme/actions/runs/48778433395), richiesta 8fca5540-6116-41a3-9021-0f071bca9f38. Entrambe le sedi aggiornate alle 13:07:32 Europe/Rome dell’11 dicembre. [Pubblicazione cataloghi 48779452033](https://github.com/emanuensi000/spesa-insieme/actions/runs/48779452033) riuscita.
- [Manifesto online](https://emanuensi000.github.io/spesa-insieme/data/refresh-status.json) SUCCEEDED e correlato al run. Hash SHA-256 dei JSON effettivamente serviti verificati contro il manifesto.
- Ipertriscount: **175 offerte importate, 173 attive**. Le due Tre Marie da 9,99 € sono correttamente scadute l’8 dicembre. SHA-256 bb880c6d9fdd88bc1ef97f2ea3d6dcae6a799ff3bc19f84ea972131f5f6aa56f.
- Conad: **406 offerte attive**. Edizione principale Buone Feste dal 10 al 27 dicembre. SHA-256 6ec20e0380c5d04322398895f343bf3c446fbf318cebaa92603ac11ed6e6164d.
- T17 PASS per acquisizione, build e deploy reali; BLOCKED per il click autenticato dall’app e la prova a due account. La prova puntuale è stata inviata tramite API GitHub, con la credenziale amministrativa della sessione usata soltanto per la prova. Nessuna modifica alle liste utente.
