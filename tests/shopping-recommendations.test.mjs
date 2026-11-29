import test from 'node:test';
import assert from 'node:assert/strict';
import {recurringOffers} from '../public/shopping-recommendations.js';

const today='2026-11-29';
const offer=(changes={})=>({id:'milk',name:'Latte parzialmente scremato',brand:'Granarolo',size:'1 l',price:1,valid_from:'2026-11-20',valid_until:'2026-11-30',store_group:'Ipertriscount',...changes});
const receipt=(id,date,items)=>({id,date,items:items.map(item=>typeof item==='string'?{name:item,checked:true}:item)});
const find=(receipts,offers=[offer()],options={})=>recurringOffers(receipts,offers,{today,...options});

test('ricorrenza su due scontrini: unità duplicate e prodotti non comprati non fanno frequenza',()=>{
 const one=receipt('one','2026-11-01',['Latte','Latte',{name:'Pane',checked:false}]);
 assert.equal(find([one]).length,0);
 const two=receipt('two','2026-11-15',['Latte']);
 assert.equal(find([one,two])[0].count,2);
 assert.equal(find([one,{...two,id:'one'}]).length,0);
 assert.equal(find([one,receipt('two','2026-11-15',[{name:'Latte',checked:true,deleted:true}])]).length,0);
});

test('consiglia solo offerte valide oggi e abitudini degli ultimi 180 giorni',()=>{
 const history=[receipt('a','2026-11-01',['Latte']),receipt('b','2026-11-15',['Latte'])];
 assert.equal(find(history,[offer({valid_until:'2026-11-28'}),offer({valid_from:'2026-11-30'})]).length,0);
 assert.equal(find([receipt('old','2026-01-01',['Latte']),history[0]]).length,0);
 assert.equal(find([receipt('future','2026-12-01',['Latte']),history[0]]).length,0);
});

test('normalizza accenti, confezioni e maiuscole ma conserva le varianti senza lattosio',()=>{
 const history=[receipt('a','2026-11-01',['CAFFÈ LAVAZZA 250 g']),receipt('b','2026-11-15',['Caffè Lavazza 500 g'])];
 assert.equal(find(history,[offer({name:'Caffe',brand:'Lavazza'})])[0].count,2);
 const lactose=[receipt('a','2026-11-01',['Latte senza lattosio']),receipt('b','2026-11-15',['Latte senza lattosio'])];
 assert.equal(find(lactose).length,0);
 assert.equal(find(lactose,[offer({name:'Latte senza lattosio'})]).length,1);
 assert.equal(find(history,[offer({name:'Caffe solubile',brand:'Altro'})]).length,0);
});

test('esclude ciò che è già in lista e deduplica le ripetizioni del volantino',()=>{
 const history=[receipt('a','2026-11-01',['Latte']),receipt('b','2026-11-15',['Latte'])];
 assert.equal(find(history,[offer(),offer({id:'cover-repeat'})]).length,1);
 assert.equal(find(history,[offer()],{items:[{name:'Granarolo Latte parzialmente scremato',quantity:'1 l',price:1}]}).length,0);
});

test('ordina per frequenza su spese distinte e limita il numero di consigli',()=>{
 const history=[receipt('a','2026-11-01',['Latte','Pane']),receipt('b','2026-11-15',['Latte','Pane']),receipt('c','2026-11-20',['Pane'])];
 const result=find(history,[offer(),offer({id:'bread',name:'Pane',brand:''})],{limit:1});
 assert.equal(result.length,1);assert.equal(result[0].offer.id,'bread');assert.equal(result[0].count,3);
});
