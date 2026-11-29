import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {activeOffers} from '../public/core.js';
const catalog=JSON.parse(await readFile(new URL('../public/data/offers.json',import.meta.url),'utf8'));
const flyer=catalog.flyers[0];

test('Gran Risparmio corrente ha 578 offerte mappate sulle venti pagine ufficiali',async()=>{
 assert.equal(catalog.completeness,'reviewed');assert.equal(catalog.offers.length,578);
 assert.equal(flyer.url,'https://www.ipertriscount.it/volantini/946-gran-risparmio');
 assert.equal(catalog.store_group,'Casal Bertone - Fonte Nuova - Guidonia - Viterbo');
 assert.deepEqual(catalog.reviewed_pages,Array.from({length:20},(_,i)=>i+1));
 const counts=[12,31,42,42,42,27,30,6,28,8,11,25,25,40,39,40,40,37,38,15];
 for(let page=1;page<=20;page++)assert.equal(catalog.offers.filter(o=>o.page===page).length,counts[page-1]);
 const regions=JSON.parse(await readFile(new URL('../data/flyer-regions-946-20261121.json',import.meta.url),'utf8'));
 assert.equal(new Set(catalog.offers.map(o=>o.id)).size,578);
 for(const offer of catalog.offers){
  assert.deepEqual(offer.region,regions[offer.id]);
  const [x,y,w,h]=offer.region;assert.ok(x>=0&&y>=0&&w>0&&h>0&&x+w<=1.000001&&y+h<=1.000001);
  assert.equal(offer.local_page,flyer.local_pages[offer.page-1]);assert.equal(offer.source_url,flyer.pages[offer.page-1]);
  assert.match(offer.source_url,/\/946\/20261121091818-page_\d\d.jpg$/);
  assert.equal(offer.flyer_url,flyer.url);assert.ok(offer.price>0);
 }
 assert.equal(catalog.offers.find(o=>o.brand==='Divella').price,.45);
 assert.equal(catalog.offers.find(o=>o.name==='Arista intera di suino').price,3.99);
});

test('Black Friday e patate del solo primo dicembre hanno intervalli indipendenti',()=>{
 assert.equal(catalog.offers.filter(o=>o.valid_from==='2026-11-27').length,19);
 assert.equal(catalog.offers.filter(o=>o.valid_from==='2026-12-01').length,1);
 for(const [date,count] of [['2026-11-23',0],['2026-11-24',558],['2026-11-27',577],['2026-11-29',577],['2026-11-30',558],['2026-12-01',559],['2026-12-02',0]])assert.equal(activeOffers(catalog.offers,date).length,count,date);
});

test('immagini e PDF dell’edizione interattiva hanno i checksum dell’archivio verificato',async()=>{
 assert.equal(flyer.files.length,21);
 for(const file of flyer.files){
  const bytes=await readFile(new URL('../public/flyers/'+flyer.archive_folder+'/'+file.path,import.meta.url));
  assert.equal(bytes.length,file.size);assert.equal(createHash('sha256').update(bytes).digest('hex'),file.sha256);
 }
});

test('l’edizione precedente resta nello storico fotografico con prezzi e aree originali',async()=>{
 const archive=JSON.parse(await readFile(new URL('../public/data/archived-offers.json',import.meta.url),'utf8'));
 const previous=archive.offers.filter(o=>o.valid_until==='2026-11-23');assert.equal(previous.length,577);
 assert.equal(previous.find(o=>o.brand==='La Molisana').price,.75);
 assert.ok(previous.every(o=>o.local_page.includes('20001-20261112')&&o.region.length===4));
 assert.ok(catalog.offers.every(o=>!previous.some(old=>old.id===o.id)));
});
