import test from 'node:test';
import assert from 'node:assert/strict';
import {storeSections,groupItems,projectItems,offerStore,activeOffers,romeDate} from '../public/core.js';
test('stessa lista, cinque righe e tre sezioni; nessun merge fra negozi',()=>{
 const items=[...Array.from({length:2},(_,i)=>({id:'i'+i,name:'Latte',store_id:'ipertriscount-17'})),...Array.from({length:2},(_,i)=>({id:'c'+i,name:'Latte',store_id:'conad-010154'})),{id:'m',name:'Latte'}];
 assert.deepEqual(storeSections(items).map(s=>s.items.length),[2,2,1]);assert.equal(groupItems(items).length,3);
 assert.equal(offerStore({store_group:'Spazio Conad · Pollio'}),'conad-010154');
});
test('cambio negozio invalida prezzo e offerta, preserva checkbox e snapshot originale',()=>{
 const base=[{id:'x',name:'Pane',price:1,offer_id:'o',store_id:'ipertriscount-17',checked:true,created_at:'2026'}];
 const [item]=projectItems(base,[{kind:'store',item_id:'x',data:{store_id:'conad-010154'}}]);
 assert.equal(item.price,null);assert.equal(item.offer_id,null);assert.equal(item.checked,true);assert.equal(base[0].price,1);
});
test('scadenza inclusiva, anno e passaggio ora legale',()=>{
 const offer={valid_from:'2026-12-31',valid_until:'2027-01-01'};
 assert.equal(romeDate(new Date('2026-03-29T22:30:00Z')),'2026-03-30');
 assert.equal(romeDate(new Date('2026-10-25T22:30:00Z')),'2026-10-25');
 assert.equal(activeOffers([offer],'2027-01-01').length,1);assert.equal(activeOffers([offer],'2027-01-02').length,0);
});
