# Report QA — OrganAIzer 0.3.11

Data: 11 dicembre 2026. Input: `spesa-insieme-main.zip`, versione 0.3.10, commento archivio 26cb99b7a6ac957186ff0e14661fdd0a142ea9e3. Lo ZIP non contiene `.git`: non è possibile attribuire le regressioni ai singoli commit o ripristinare direttamente versioni storiche. Analisi statica e prove sulla copia isolata.

## Risultati realmente eseguiti

| Verifica | Esito | Evidenza |
|---|---|---|
| Suite Python originale | PASS | 63/63 |
| Suite Python finale | PASS | 66/66, inclusi 3 nuovi test |
| Suite Node finale | PARZIALE | 177 pass, 4 file suite non avviabili per dipendenza PGlite assente (181 voci TAP) |
| Build di produzione | PASS locale | Node 22.16.0, Sharp 0.34.1 disponibile localmente; il lockfile resta quello originale salvo versione app |
| Verifica catalogo Ipertriscount | PASS strutturale | 578 offerte, 20 pagine; non prova validità attuale |
| Verifica catalogo Conad | PASS strutturale | 348 offerte, 40 pagine; non prova validità attuale |
| Verifica sintassi workflow YAML | PASS | Entrambi leggibili; non equivale a esecuzione GitHub Actions |
| Playwright desktop/mobile | BLOCCATO | Chromium locale ha restituito ERR_BLOCKED_BY_ADMINISTRATOR sulla navigazione 127.0.0.1; suite JS Playwright non installabile |
| Download effettivo dai due siti | NON VERIFICATO | Ambiente senza accesso di rete utile; nessun nuovo catalogo inventato |
| Supabase / GitHub Pages live | NON VERIFICATO | Nessun collegamento o credenziale amministrativa usata; nessun deploy eseguito |

`npm ci` non ha potuto risolvere registry.npmjs.org (EAI_AGAIN). La build e il test branding sono stati eseguiti utilizzando la versione di Sharp già presente nell'ambiente. I quattro file bloccati sono `tests/database.test.mjs`, `tests/flyer-migration.test.mjs`, `tests/group-shopping.test.mjs`, `tests/shopping-database.test.mjs`. Sono rimasti inclusi, non sono stati disabilitati. La suite Playwright è rimasta obbligatoria nel workflow. Non si può dichiarare una non regressione completa in produzione.

## Regressioni coperte dai test eseguibili

- Liste locali: quantità, aggiunte/rimozioni, spunte, salvataggio, ripristino in caso di memoria piena, più liste, chiusura e storico, mantenimento foto storiche, raggruppamento per negozio e cambio sede.
- Offerte: validità per giorno e Roma, dati futuri, distinzione delle edizioni, prezzo e pagina, selezione touch tramite handler simulati (non browser reale).
- Refresh: un solo POST anche concorrente, risposta senza redirect, ruoli e permessi mockati, errori di dispatch, hash coerenti, rifiuto hash errato, ricaricamento catalogo, terminalità conservata, rifiuto di verifica su cache offline.
- Pipeline: scoperta delle due sole sedi, validazione immagini/PDF, date, snapshot, conservazione in caso di fonte guasta, successo parziale, report coerente, fallback testuale Conad senza foto falsa; PDF Conad sfogliabile con revisione esplicita e zero prodotti inventati.
- Altre funzionalità: test JS originali su autenticazione simulata, backup, attività, ricorrenze, raccomandazioni e requisiti; test branding/build. Test DB e browser live esclusi dai PASS.

## Dati effettivi dell'archivio ricevuto

`public/data/refresh-status.json` registra `FAILED` il 10 dicembre 2026; Ipertriscount `deferred` (verifica del visitatore), Conad `needs_review` (associazione immagini). Il 100% delle 926 offerte del checkout è scaduto al 11 dicembre: ultima data Ipertriscount 1 dicembre, Conad 3 dicembre. Gli hash originali del report corrispondono ai file ricevuti. Il precedente documento `docs/REPORT_VOLANTINI_0.3.10.md` dichiara un'esecuzione live riuscita l'11 dicembre, ma i relativi nuovi cataloghi non sono nello ZIP e non sono stati verificati direttamente in questa sessione. Lo stato attuale di GitHub Pages non è stato accertato.

## Verifiche necessarie sul prossimo deploy

1. `npm ci`, suite Node completa inclusi i quattro file DB, suite Python e Playwright desktop/mobile: tutti verdi prima di considerare pronta la release.
2. Verificare che Pages recuperi l'ultimo artefatto e che la PWA mostri versione 0.3.11. Se l'artefatto non esiste più, il repository contiene soltanto i volantini storici.
3. Controllare che la migrazione 003 e l'Edge Function aggiornata siano effettivamente distribuite; test con account owner/admin. Per account membro e locale verificare messaggi di errore, non un redirect.
4. Click Aggiorna volantini: correlare UUID al run effettivo, verificare conclusione e Pages, verificare JSON e hash, controllare le offerte valide oggi e il PDF ufficiale di entrambe le sedi. Nessun esito di successo se fonte ancora bloccata.
5. Aggiungere un prodotto per sede e uno manuale, spuntare, cambiare quantità e riaprire su due dispositivi; controllare persistenza remota, prezzi e storico. Conservare le liste di produzione, usare una lista di prova.

## Decisioni e limiti

Mantenuta architettura GitHub Pages + Supabase, frequenza di quattro controlli al giorno, fonti ufficiali e gate di qualità. Le offerte testuali Conad non hanno foto artificiale; si preferisce lasciare un prodotto dubbio escluso. Non aggirata la verifica del visitatore Ipertriscount. Nessuna garanzia che la fonte reale risponda al prossimo run. La versione è candidata al rilascio, non certificazione di esito end-to-end.
