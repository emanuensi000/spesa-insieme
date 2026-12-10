import {PGlite} from '@electric-sql/pglite';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import assert from 'node:assert/strict';
test('migrazione 003 ripetibile: snapshot, idempotenza, isolamento e registro con accesso ristretto',async()=>{
 const db=new PGlite();
 try{
 await db.exec('create role anon;create role authenticated;create role service_role;');
 for(const name of ['schema.sql','migrations/002_shopping_history.sql','migrations/003_flyer_refresh.sql','migrations/003_flyer_refresh.sql'])await db.exec(await readFile(new URL('../supabase/'+name,import.meta.url),'utf8'));
 const call=async(name,args)=>(await db.query(`select public.${name}(${args.map((_,i)=>'$'+(i+1)).join(',')}) as r`,args)).rows[0].r;
 const list='11111111-1111-4111-8111-111111111111',item='22222222-2222-4222-8222-222222222222',key='a'.repeat(64);
 await db.exec('set role anon');await call('create_shared_list',[list,key,'Test']);
 const op={op_id:crypto.randomUUID(),item_id:item,kind:'add',data:{name:'Pane',price:1,store_id:'conad-010154',offer_id:'offerta',valid_until:'2026-12-31',conditions:'Carta'}};
 let snapshot=await call('apply_list_operation',[list,key,op]);assert.equal(snapshot.items[0].store_id,'conad-010154');
 snapshot=await call('apply_list_operation',[list,key,op]);assert.equal(snapshot.items.length,1);
 await assert.rejects(()=>call('apply_list_operation',[list,'b'.repeat(64),op]),/Access denied/);
 await assert.rejects(()=>call('flyer_refresh_claim',[list]),/permission denied/);
 snapshot=await call('apply_list_operation',[list,key,{op_id:crypto.randomUUID(),item_id:item,kind:'store',data:{store_id:'ipertriscount-17'}}]);
 assert.equal(snapshot.items[0].price,null);assert.equal(snapshot.items[0].offer_id,null);
 await db.exec('reset role;set role service_role');
 const first=await call('flyer_refresh_claim',[list]),second=await call('flyer_refresh_claim',[item]);assert.equal(first.id,second.id);assert.equal(second.reused,true);
 }finally{await db.close();}
});
