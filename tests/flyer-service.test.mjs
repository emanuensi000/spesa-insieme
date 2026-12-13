import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {stripTypeScriptTypes} from 'node:module';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
const source=stripTypeScriptTypes(await readFile(new URL('../supabase/functions/refresh-flyers/index.ts',import.meta.url),'utf8'));
const id='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa',origin='https://emanuensi000.github.io';
async function server({role='admin',reused=false,runs=[],failDispatch=false,dispatchStatus=204,dispatchResult=null,savedStatus=null}={}){
 let handler;const calls=[];
 const claim={id,requested_at:new Date().toISOString(),reused};
 vm.runInNewContext(source,{Deno:{env:{get:n=>({FLYER_GITHUB_TOKEN:'server-only-secret',SUPABASE_URL:'https://test.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'private-key'}[n])},serve:v=>handler=v},URL,Date,Set,Response,AbortSignal,crypto:webcrypto,
 fetch:async(url,options)=>{calls.push({url,options});
 if(url.endsWith('/auth/v1/user'))return Response.json({id:'user'});
 if(url.endsWith('/organizer_groups'))return Response.json([{role}]);
 if(url.endsWith('/flyer_refresh_claim'))return Response.json(claim);
 if(url.endsWith('/flyer_refresh_state'))return Response.json({...claim,...(savedStatus?{status:savedStatus,run_id:123}:{})});
 if(url.endsWith('/dispatches'))return dispatchResult?Response.json(dispatchResult):new Response(null,{status:failDispatch?503:dispatchStatus});
 return Response.json({workflow_runs:runs});}});
 return {calls,request:(method='POST',auth=true,requestOrigin=origin)=>handler(new Request('https://test.supabase.co/functions/v1/refresh-flyers?id='+id,{method,headers:{Origin:requestOrigin,...(auth?{Authorization:'Bearer user-jwt'}:{})}}))};
}
test('una POST autenticata crea un solo dispatch fisso senza esporre segreti',async()=>{
 const app=await server(),response=await app.request(),body=await response.json();
 assert.equal(response.status,202);assert.equal(body.id,id);
 const dispatch=app.calls.filter(c=>c.url.endsWith('/dispatches'));assert.equal(dispatch.length,1);
 assert.deepEqual(JSON.parse(dispatch[0].options.body),{ref:'main',inputs:{request_id:id}});
 assert.equal(JSON.stringify(body).includes('secret'),false);
});
test('registro durevole riutilizza la richiesta e non esegue un secondo dispatch',async()=>{
 const app=await server({reused:true});assert.equal((await (await app.request()).json()).reused,true);
 assert.equal(app.calls.some(c=>c.url.endsWith('/dispatches')),false);
});
test('origini, autenticazione e ruolo amministratore sono obbligatori',async()=>{
 let app=await server();assert.equal((await app.request('POST',true,'https://evil.test')).status,403);assert.equal(app.calls.length,0);
 assert.equal((await app.request('POST',false)).status,401);assert.equal(app.calls.length,0);
 app=await server({role:'member'});assert.equal((await app.request()).status,403);
 assert.equal(app.calls.some(c=>c.url.includes('github.com')),false);
});
test('dispatch ambiguo rimane UNKNOWN; non invia automaticamente un duplicato',async()=>{
 const app=await server({failDispatch:true});assert.equal((await (await app.request()).json()).status,'UNKNOWN');
 assert.equal(app.calls.filter(c=>c.url.endsWith('/dispatches')).length,1);
});
test('correlazione esatta: ignora il run più recente di un’altra richiesta',async()=>{
 const app=await server({runs:[{display_title:'Aggiorna volantini altro',conclusion:'success'}, {id:123,display_title:'Aggiorna volantini '+id,created_at:new Date().toISOString(),status:'completed',conclusion:'failure'}]});
 const body=await (await app.request('GET')).json();assert.equal(body.status,'FAILED');assert.equal(body.run_id,123);
});

test('risposte GitHub 401/403/404/422/429: errore pratico e stato FAILED persistito',async()=>{
 for(const code of [401,403,404,422,429]){
  const app=await server({dispatchStatus:code}),response=await app.request(),body=await response.json();
  assert.equal(response.status,code===429?429:503);assert.ok(body.error);assert.equal(JSON.stringify(body).includes('secret'),false);
  const update=app.calls.filter(c=>c.url.endsWith('/flyer_refresh_state')).at(-1);
  assert.equal(JSON.parse(update.options.body).p_status,'FAILED');
 }
});
test('un dispatch che restituisce run ID lo conserva per la riconciliazione',async()=>{
 const app=await server({dispatchResult:{workflow_run_id:456}});await app.request();
 const update=app.calls.find(c=>c.url.endsWith('/flyer_refresh_state'));
 assert.equal(JSON.parse(update.options.body).p_run,456);
});

test('un esito terminale già verificato non torna in coda se un altro run pubblica',async()=>{
 const app=await server({savedStatus:'SUCCEEDED'});
 const body=await (await app.request('GET')).json();assert.equal(body.status,'SUCCEEDED');
 assert.equal(app.calls.some(c=>c.url.includes('api.github.com')),false);
});
