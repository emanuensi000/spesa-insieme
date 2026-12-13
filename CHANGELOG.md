# OrganAIzer 0.3.11 — 11 dicembre 2026

Release correttiva rispetto allo ZIP 0.3.10 (commit indicato dall'archivio: 26cb99b7a6ac957186ff0e14661fdd0a142ea9e3). Nessuna migrazione di hosting, nessuna cancellazione delle liste e nessuna nuova fonte commerciale.

## Correzioni

- Ripristinato il pulsante Aggiorna volantini nel pannello Offerte. Usa la Edge Function autenticata, non apre GitHub; mantiene richiesta in corso e verifica la pubblicazione tramite hash dei due cataloghi. Gestione delle richieste terminali già verificate e timeout esteso a 90 minuti.
- Caricamento indipendente dei due supermercati, conservazione del catalogo precedentemente caricato in caso di errore, rivalidazione periodica ogni cinque minuti mentre l'app è visibile, aggiornamento al ritorno in foreground e dopo il refresh manuale; preservazione dei filtri e della pagina aperta quando possibile.
- Migliorata la selezione delle edizioni; avvisi distinti per edizioni scadute e future; ripristinata la disponibilità del collegamento ufficiale della sede anche senza volantino locale.
- Conad: un'offerta con testo e prezzo estratti e regioni valide non è scartata soltanto per una foto non associabile. Non viene mostrato un ritaglio di prezzo come foto. Le offerte automatiche richiedono conferma nel visualizzatore; le aree foto riconosciute sono nuovamente selezionabili. Il gate di qualità delle offerte resta attivo. Un PDF ufficiale con estrazione insufficiente può essere sfogliato come edizione da revisionare, senza inventare prodotti o dichiarare successo dell'importazione.
- Snapshot: controllo dell'artefatto più recente anche con cache presente; checksum del manifesto riconciliati con i file effettivamente applicati, esito prudente se prevale un catalogo revisionato o più recente. Nessun fallback offline per la verifica di pubblicazione.
- Raggruppamento per supermercato già esistente preservato, inclusi quantità, spunte, prezzi annotati, storico e voci senza supermercato. Corrette le checkbox che potevano restare selezionate dopo un'aggiunta non riuscita.
- Test aggiuntivi su refresh client/server, indipendenza dei cataloghi, cache, geometrie e snapshot. Adeguato il test browser che in precedenza pretendeva l'assenza del pulsante di aggiornamento.

## Stato

Build locale riuscita. Non sono stati acquisiti nuovi volantini reali in questo ambiente; i cataloghi nel repository sono quelli dell'input. Le prove con Supabase reale, GitHub Actions reale, browser end-to-end e download live rimangono da eseguire. Consultare REPORT_TEST.md e DEPLOY.md.
