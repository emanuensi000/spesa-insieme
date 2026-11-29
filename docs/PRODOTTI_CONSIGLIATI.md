# Prodotti consigliati

La sezione è sotto **Sfoglia il volantino**, nella scheda **Offerte**. Usa i prodotti effettivamente segnati come acquistati nelle spese concluse. Non conta le liste aperte, gli articoli non acquistati o il numero di confezioni comprate in un unico scontrino come acquisti ricorrenti.

Un consiglio richiede almeno due spese distinte negli ultimi 180 giorni. Vengono mostrate al massimo otto offerte, ordinate per frequenza e poi per acquisto più recente. I cataloghi dei due negozi vengono confrontati insieme: ogni riga indica il negozio. Sono escluse le offerte non valide oggi e i prodotti già presenti nella lista corrente, anche se inseriti a mano. Ogni tocco aggiunge un'unità alla lista; un consiglio aggiunto scompare dalla sezione.

L'abbinamento usa i nomi: normalizza maiuscole, accenti, unità e confezioni, ma richiede una corrispondenza elevata per descrizioni articolate e conserva qualifiche come senza lattosio, senza glutine e integrale. È una ricerca testuale delle abitudini, non una valutazione nutrizionale o una garanzia che due confezioni siano equivalenti. Non vengono inventati prezzi precedenti, percentuali di risparmio o necessità di acquisto.

## Storico condiviso

Con un gruppo aperto si usano esclusivamente gli scontrini delle liste ancora riferite dal gruppo autorizzato. Le liste private di un altro account e quelle di altri gruppi non entrano nei consigli, anche se restano nella memoria del browser. Lo storico remoto viene letto tramite `read_shared_list`, usando i permessi già esistenti; non sono richieste modifiche SQL.

Quando si apre Offerte, gli scontrini mancanti vengono recuperati con al massimo due richieste contemporanee. Gli scontrini chiusi già acquisiti restano disponibili offline. Il controllo degli altri riferimenti avviene al massimo ogni cinque minuti e anche quando cambiano le liste del gruppo. Se manca la rete o una lettura non riesce, si utilizza lo storico già disponibile e si segnala quando è parziale. Senza sufficienti spese concluse compare uno stato vuoto esplicativo.

Il calcolo avviene nel browser: non richiede chiavi AI, API a pagamento o servizi esterni di profilazione.

## Verifica

- `tests/shopping-recommendations.test.mjs`: frequenza su scontrini distinti, acquisti effettivi, finestra temporale, validità offerte, corrispondenza nomi/varianti, prodotti già in lista, deduplica, ordine e limite.
- `tests/app.test.mjs`: isolamento dello storico del gruppo e comportamento della lista esistente.
- `tests/browser/offers-recommendations.spec.mjs`: desktop/mobile, layout a righe, assenza di banner e checkbox, aggiunte ripetute, tastiera, consigli da storico, isolamento fra account e persistenza.
