// GitHub token never leaves this authenticated server function.
const repository = 'emanuensi000/spesa-insieme';
const workflow = 'flyers.yml';
const allowedOrigins = new Set((Deno.env.get('FLYER_ALLOWED_ORIGINS') || 'https://emanuensi000.github.io').split(',').map(s => s.trim()));
Deno.serve(async request => {
 const origin=request.headers.get('origin')||'';
 const headers={'Content-Type':'application/json','Cache-Control':'no-store','Vary':'Origin',
 ...(allowedOrigins.has(origin)?{'Access-Control-Allow-Origin':origin}:{}),
 'Access-Control-Allow-Methods':'GET, POST, OPTIONS','Access-Control-Allow-Headers':'apikey, authorization, content-type'};
 const reply=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers});
 if(!allowedOrigins.has(origin))return reply({error:'Origine non autorizzata.'},403);
 if(request.method==='OPTIONS')return new Response(null,{status:204,headers});
 if(!['GET','POST'].includes(request.method))return reply({error:'Metodo non consentito.'},405);
 const base=Deno.env.get('SUPABASE_URL'),service=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
 const token=Deno.env.get('FLYER_GITHUB_TOKEN');
 if(!base||!service||!token)return reply({error:'Aggiornamento non configurato sul server.'},503);
 const authorization=request.headers.get('authorization');
 if(!authorization?.startsWith('Bearer '))return reply({error:'Accedi con un account amministratore del gruppo.'},401);
 async function sb(path:string,body?:unknown,admin=false){
  const response=await fetch(base+path,{method:body?'POST':'GET',headers:{apikey:service,Authorization:admin?'Bearer '+service:authorization!,'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw Error('SUPABASE_'+response.status);
  return response.json();
 }
 async function github(path:string,body?:unknown){
  const response=await fetch(`https://api.github.com/repos/${repository}/${path}`,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+token,Accept:'application/vnd.github+json','Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28'},...(body?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(20000)});
  if(!response.ok){const error:any=Error('GITHUB_'+response.status);error.status=response.status;throw error;}
  return response.status===204?null:response.json();
 }
 try {
  let user,groups;
  try{user=await sb('/auth/v1/user');groups=await sb('/rest/v1/rpc/organizer_groups',{});}catch{return reply({error:'Sessione scaduta. Accedi nuovamente.'},401);}
  if(!Array.isArray(groups)||!groups.some((g:any)=>['owner','admin'].includes(g.role)))return reply({error:'Solo proprietari e amministratori dei gruppi possono aggiornare i volantini.'},403);
  const state=(id:string,status?:string,run?:number)=>sb('/rest/v1/rpc/flyer_refresh_state',{p_id:id,p_status:status||null,p_run:run||null},true);
  if(request.method==='POST'){
   const claim=await sb('/rest/v1/rpc/flyer_refresh_claim',{p_user:user.id,p_cooldown:Math.max(60,Math.min(3600,Number(Deno.env.get('FLYER_COOLDOWN_SECONDS'))||600))},true);
   if(!claim.reused){
    try{const dispatch=await github(`actions/workflows/${workflow}/dispatches`,{ref:'main',inputs:{request_id:claim.id}});if(dispatch?.workflow_run_id||dispatch?.id)await state(claim.id,'QUEUED',dispatch.workflow_run_id||dispatch.id);}
    catch(error:any){
     if([401,403,404,422,429].includes(error.status)){
      await state(claim.id,'FAILED');
      const messages:any={401:'Credenziale GitHub scaduta: contatta un amministratore.',403:'Permessi GitHub insufficienti o limite API raggiunto.',404:'Repository o workflow non accessibile al servizio.',422:'Workflow o branch non compatibile con la richiesta.',429:'Limite GitHub raggiunto. Attendi prima di riprovare.'};
      return reply({error:messages[error.status]},error.status===429?429:503);
     }
     await state(claim.id,'UNKNOWN');return reply({id:claim.id,requested_at:claim.requested_at,status:'UNKNOWN'},202);
    }
   }
   return reply({id:claim.id,requested_at:claim.requested_at,reused:claim.reused},202);
  }
  const id=new URL(request.url).searchParams.get('id');
  if(!id||! /^[a-f0-9-]{36}$/.test(id))return reply({error:'Richiesta non valida.'},400);
  const saved=await state(id);if(!saved)return reply({error:'Richiesta non trovata.'},404);
  if(['SUCCEEDED','NO_CHANGES','PARTIAL_SUCCESS','FAILED','CANCELLED','TIMED_OUT'].includes(saved.status))return reply({status:saved.status,run_id:saved.run_id});
  const runs=(await github(`actions/workflows/${workflow}/runs?branch=main&event=workflow_dispatch&per_page=100`)).workflow_runs;
  const run=runs.find((r:any)=>r.display_title===`Aggiorna volantini ${id}`&&Date.parse(r.created_at)>=Date.parse(saved.requested_at)-5000);
  let status='QUEUED';
  if(!run)status=Date.now()-Date.parse(saved.requested_at)>5*60000?'UNKNOWN':'REQUESTED';
  else if(run.status!=='completed')status=run.status==='queued'?'QUEUED':'RUNNING';
  else status=run.conclusion==='success'?'PUBLISHING':run.conclusion==='cancelled'?'CANCELLED':run.conclusion==='timed_out'?'TIMED_OUT':'FAILED';
  if(status==='PUBLISHING'){
   const publications=(await github('actions/workflows/pages.yml/runs?event=workflow_run&branch=main&per_page=100')).workflow_runs;
   const publication=publications.find((r:any)=>r.display_title===`Pubblica volantini ${run.id}` && r.head_sha===run.head_sha);
   if(publication?.status==='completed' && publication.conclusion!=='success')status='FAILED';
   if(publication?.conclusion==='success'){
    const publicBase='https://emanuensi000.github.io/spesa-insieme/';
    const response=await fetch(publicBase+'data/refresh-status.json',{cache:'no-store',signal:AbortSignal.timeout(15000)});
    if(response.ok){
     const manifest=await response.json();
     if(manifest.request_id===id && ['SUCCEEDED','NO_CHANGES','PARTIAL_SUCCESS','FAILED'].includes(manifest.status)){
      let verified=Array.isArray(manifest.stores)&&manifest.stores.length===2&&new Set(manifest.stores.map((row:any)=>row.store)).size===2;
      for(const row of manifest.stores||[]){
       if(!['conad','ipertriscount'].includes(row.store)){verified=false;break;}
       const catalog=await fetch(publicBase+'data/'+(row.store==='conad'?'conad-offers':'offers')+'.json',{cache:'no-store',signal:AbortSignal.timeout(15000)});
       const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await catalog.arrayBuffer())),b=>b.toString(16).padStart(2,'0')).join('');
       if(!catalog.ok||digest!==row.version)verified=false;
      }
      if(verified)status=manifest.status;
     }
    }
   }
  }
  await state(id,status,run?.id);
  return reply({status,run_id:run?.id});
 }catch{return reply({error:'Servizio non disponibile: verifica configurazione server e riprova più tardi.'},502);}
});
