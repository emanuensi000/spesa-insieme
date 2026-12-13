import {auth} from './auth.js';
import config from './config.js';

const storageKey = 'organaizer:flyer-refresh';
const listeners = new Set();
const maxWait=90*60000;
const terminal=new Set(['SUCCEEDED','NO_CHANGES','PARTIAL_SUCCESS','FAILED','CANCELLED','TIMED_OUT']);
let running = false, current = {busy: false, message: ''};
function emit(busy, message, catalog = null) {
  current = {busy, message, catalog};
  for (const listener of listeners) { if (listener.element.isConnected) listener(current); else listeners.delete(listener); }
}
function readPending() { try { const p=JSON.parse(localStorage.getItem(storageKey)||'null');return p?.id&&Number.isFinite(Date.parse(p.requested_at))?p:null; } catch { return null; } }
function clearPending(){try{localStorage.removeItem(storageKey);}catch{}}
function savePending(p){try{localStorage.setItem(storageKey,JSON.stringify(p));}catch{}}
async function api(method, id) {
  if (!config.supabaseUrl) throw Error('Il servizio di aggiornamento volantini non è configurato.');
  const token=await auth.token();
  if(!token)throw Error('Accedi con un account amministratore per aggiornare i volantini.');
  const endpoint=`${config.supabaseUrl.replace(/\/$/, '')}/functions/v1/refresh-flyers`;
  const unavailable='Il servizio di aggiornamento volantini deve essere attivato su Supabase.';
  let response;
  try {
    response=await fetch(endpoint+(id?'?id='+encodeURIComponent(id):''),{
      method,headers:{apikey:config.supabasePublishableKey,Authorization:'Bearer '+token},
      cache:'no-store',signal:AbortSignal.timeout(30000),
    });
  } catch {
    // An absent function fails the browser's authenticated CORS preflight.
    if(navigator.onLine===false)throw Error('Serve una connessione per cercare nuovi volantini.');
    const probe=await fetch(endpoint,{cache:'no-store',signal:AbortSignal.timeout(5000)}).catch(()=>null);
    if(probe?.status===404)throw Error(unavailable);
    throw Error('Il servizio di aggiornamento non risponde. Riprova tra poco.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Error(data.error || (response.status === 404 ? unavailable : 'Aggiornamento non disponibile. Riprova più tardi.'));
  return data;
}
async function follow(pending) {
  let errors = 0;
  while (Date.now() - Date.parse(pending.requested_at) < maxWait) {
    try {
      const response = await fetch('./data/refresh-status.json', {cache: 'no-store', signal: AbortSignal.timeout(20000)});
      const catalog = response.ok ? await response.json() : {};
      if (catalog.request_id === pending.id && terminal.has(catalog.status) && Array.isArray(catalog.stores) && catalog.stores.length===2 && new Set(catalog.stores.map(s=>s.store)).size===2 && catalog.stores.every(s=>['conad','ipertriscount'].includes(s.store))) {
        for (const row of catalog.stores) {
          const path=row.store==='conad'?'conad-offers':'offers';
          const live=await fetch(`./data/${path}.json`,{cache:'no-store',signal:AbortSignal.timeout(20000)});
          if(!live.ok)throw Error('Pubblicazione catalogo non verificata.');
          const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await live.arrayBuffer())),b=>b.toString(16).padStart(2,'0')).join('');
          if(digest!==row.version)throw Error('Pubblicazione catalogo non ancora coerente.');
        }
        // Published matching manifest + bytes are the evidence, even if the status API is temporarily down.
        await api('GET', pending.id).catch(()=>null);
        clearPending();
        const labels={SUCCEEDED:'Aggiornamento completato',NO_CHANGES:'Controllo completato: nessuna modifica',PARTIAL_SUCCESS:'Aggiornamento parziale',FAILED:'Aggiornamento non riuscito'};
        const states={updated:'aggiornato',unchanged:'nessuna modifica',deferred:'verifica rinviata dalla fonte',needs_review:'nuova edizione da revisionare',error:'errore',disabled:'disabilitato'};
        emit(false, `${labels[catalog.status]||catalog.status}: ${catalog.stores.map(s => (s.store==='conad'?'Spazio Conad':'Ipertriscount') + ' · ' + (states[s.status]||s.status)).join('; ')}`, catalog);
        return;
      }
      const status = await api('GET', pending.id);
      if (['FAILED','CANCELLED','TIMED_OUT'].includes(status.status)) { clearPending(); emit(false, status.error || 'Aggiornamento non riuscito. I dati precedenti sono conservati.'); return; }
      if(terminal.has(status.status)){
        clearPending();emit(false,'Il controllo è terminato, ma il manifesto corrispondente non è più disponibile. Catalogo ricaricato, esito di questa richiesta non verificabile.',{});return;
      }
      errors = 0;
      emit(true, status.status === 'REQUESTED' ? 'Richiesta inviata.' : status.status === 'QUEUED' ? 'In coda.' : status.status === 'UNKNOWN' ? 'Richiesta incerta o in ritardo: verifica in corso, senza invii duplicati.' : status.status === 'PUBLISHING' ? 'Controllo completato. Pubblicazione del risultato…' : 'Aggiornamento in corso: Spazio Conad via Pollio e Ipertriscount Casal Bertone…');
    } catch {
      errors++;
      emit(true, navigator.onLine === false ? 'Aggiornamento avviato. In attesa della connessione…' : 'Aggiornamento avviato. Attendo una risposta dal servizio…');
      if (errors >= 5) { emit(false, 'La verifica è interrotta. Premi di nuovo per riprendere: il lavoro sul server può continuare.'); return; }
    }
    await new Promise(resolve => setTimeout(resolve, Math.min(60000,15000 * 2 ** errors)));
  }
  clearPending();
  emit(false, 'La verifica ha superato 90 minuti. Controlla lo stato prima di un nuovo invio.');
}
export async function refreshFlyers() {
  if (running) return;
  if (navigator.onLine === false) { emit(false, 'Serve una connessione per cercare nuovi volantini.'); return; }
  running = true; emit(true, 'Avvio ricerca dei nuovi volantini…');
  try {
    let pending = readPending();
    if (!pending || Date.now() - Date.parse(pending.requested_at) >= maxWait) {
      pending = await api('POST');
      if(!pending?.id||!Number.isFinite(Date.parse(pending.requested_at)))throw Error('Risposta del servizio incompleta.');
      savePending(pending);
    }
    await follow(pending);
  } catch (error) { emit(false, error.message); }
  finally { running = false; }
}
export function bindFlyerRefresh(button, status, onCatalog) {
  const update = value => {
    button.disabled = value.busy; button.textContent = value.busy ? 'Aggiornamento in corso…' : 'Aggiorna volantini';
    status.textContent = value.message;
    if (value.catalog) onCatalog?.(value.catalog);
  };
  update.element = button;
  listeners.add(update); update(current);
  button.onclick = () => void refreshFlyers();
  if (readPending()) void refreshFlyers();
}
