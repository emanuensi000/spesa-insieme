# Deploy 0.3.11 — repository esistente spesa-insieme

Questa è una release dei sorgenti, non un deploy già effettuato.

1. Conserva una copia del repository e verifica `git status`. Estrai lo ZIP nella radice di `spesa-insieme` sovrascrivendo i file corrispondenti. Non rimuovere `.git`, `.env`, `config.local.json` o dati privati. Non caricare `node_modules` o `dist`.
2. Controlla `git diff --stat` e `git diff`. Preferibile un branch di fix prima di main:

```bash
git switch -c fix/organaizer-0.3.11
npm ci
npm test
python -m pip install -r scripts/requirements-flyers.txt
python -m unittest discover -s tests -p 'test_*.py'
npx playwright install chromium
npm run test:e2e
npm run build
git add -A
git commit -m "Fix OrganAIzer 0.3.11: refresh e regressioni volantini"
git push -u origin fix/organaizer-0.3.11
```

3. Quando le prove complete sono verdi, integra il branch in `main` tramite pull request; Pages si attiva dal push su main. Non è stato toccato il deploy esistente. Se si preferisce lavorare direttamente su main, conservare prima una copia e verificare i diff.
4. Per il pulsante manuale e le liste condivise occorre la configurazione Supabase esistente. Verifica che le migrazioni 001 e 002 siano già presenti. Esegui/applica nuovamente la **003 aggiornata** (`supabase/migrations/003_flyer_refresh.sql`) su un ambiente di test, quindi sul progetto effettivo. Non rieseguire lo schema base, non svuotare tabelle. La 003 contiene anche la finestra anti-duplicato aggiornata. Esegui prima backup e test DB.
5. Distribuisci la funzione aggiornata con CLI Supabase autenticata:

```bash
supabase functions deploy refresh-flyers --project-ref ydmwbftnaksqiwbljtlg --no-verify-jwt
```

Verifica prima che il riferimento progetto sia quello effettivamente usato. Il flag è coerente con `supabase/config.toml`: la funzione valida il JWT tramite Supabase Auth e verifica il ruolo owner/admin. Il segreto `FLYER_GITHUB_TOKEN` deve essere configurato **solo lato server** e limitato al repository con permessi Actions read/write e Metadata read. Non inserire token nel frontend. Se già configurato, verifica solo che sia ancora valido. Se manca, vedi `docs/AGGIORNAMENTO_VOLANTINI.md`.

6. Verifica in Actions il deploy Pages; apri Offerte, premi Aggiorna volantini da owner/admin e osserva lo stato. Attendi il run padre e Pages, quindi controlla che i prodotti siano effettivamente validi oggi. Controlla anche il job automatico successivo. Lo ZIP non contiene volantini nuovi: la pubblicazione recupera gli artefatti ancora disponibili su GitHub e le esecuzioni successive provano le fonti ufficiali. Se Ipertriscount richiede verifica del visitatore, il run riporterà il blocco e non inventerà prodotti.

Rollback: revert del commit o della PR applicativa e nuovo deploy Pages. Non eliminare dati Supabase e non annullare migrazioni additive alla cieca. Per problemi relativi all'Edge Function puoi ripristinare la sua precedente versione separatamente. Leggi REPORT_TEST.md per i blocchi di verifica.
