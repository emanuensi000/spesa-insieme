import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFile} from 'node:fs/promises';
import {webcrypto,createHash} from 'node:crypto';
const source=(await readFile(new URL('../public/flyer-refresh.js',import.meta.url),'utf8')).replace(/^import .*;\r?\n/gm,'').replace(/^export /gm,'');
const id='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa';
const bodies={offers:'{"offers":[1]}','conad-offers':'{"offers":[2]}'};
const hash=body=>createHash('sha256').update(body).digest('hex');
const manifest={request_id:id,status:'SUCCEEDED',stores:[{store:'ipertriscount',status:'updated',version:hash(bodies.offers)},{store:'conad',status:'updated',version:hash(bodies['conad-offers'])}]};
function fixture({configured=true,online=true,report=manifest,token='jwt',postError=null}={}){
 const calls=[],storage=new Map();let refreshed=0;
 const button={isConnected:true},status={};
 const c=vm.createContext({config:configured?{supabaseUrl:'https://test.supabase.co',supabasePublishableKey:'public'}:{},auth:{token:async()=>token},navigator:{onLine:online},crypto:webcrypto,Date,AbortSignal,setTimeout:fn=>fn(),localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},fetch:async(url,options)=>{
 calls.push({url,options});
 if(url.includes('/functions/v1/')){
  if(options.method==='POST')return postError?Response.json({error:postError},{status:403}):Response.json({id,requested_at:new Date().toISOString()},{status:202});
  return Response.json({status:'SUCCEEDED'});
 }
 if(url.endsWith('refresh-status.json'))return Response.json(report);
 return new Response(bodies[url.includes('conad-offers')?'conad-offers':'offers']);
 }});
 vm.runInContext(source,c);c.button=button;c.status=status;c.refresh=()=>refreshed++;vm.runInContext('bindFlyerRefresh(button,status,refresh)',c);
 return {calls,storage,button,status,refreshed:()=>refreshed,run:()=>vm.runInContext('refreshFlyers()',c)};
}
test('click manuale: un solo POST anche con richieste concorrenti, hash reali e catalogo ricaricato',async()=>{
 const a=fixture();await Promise.all([a.run(),a.run()]);
 assert.equal(a.calls.filter(c=>c.options.method==='POST').length,1);
 assert.equal(a.calls.filter(c=>c.url.includes('/data/')).length,3);
 assert.ok(a.calls.filter(c=>c.url.includes('/data/')).every(c=>c.options.cache==='no-store'));
 assert.match(a.status.textContent,/Aggiornamento completato/);assert.equal(a.refreshed(),1);assert.equal(a.storage.size,0);assert.equal(a.button.disabled,false);
});
test('manifest con hash errato: non dichiara successo né ripete il dispatch',async()=>{
 const bad=structuredClone(manifest);bad.stores[0].version='bad';const a=fixture({report:bad});await a.run();
 assert.doesNotMatch(a.status.textContent,/Aggiornamento completato/);assert.equal(a.refreshed(),0);assert.equal(a.calls.filter(c=>c.options.method==='POST').length,1);assert.equal(a.storage.size,1);
});
test('offline, servizio assente e ruolo negato: messaggio utile, nessun redirect',async()=>{
 for(const [opts,expected] of [[{online:false},/connessione/],[{configured:false},/non è configurato/],[{token:null},/Accedi/],[{postError:'Solo amministratori'},/Solo amministratori/]]){
  const a=fixture(opts);await a.run();assert.match(a.status.textContent,expected);assert.equal(a.button.disabled,false);assert.equal(a.refreshed(),0);
 }
});
