import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
import {mapTriscount} from '../public/triscount-map.js';
import * as core from '../public/core.js';
import * as shoppingHistory from '../public/shopping-history.js';
import * as recommendations from '../public/shopping-recommendations.js';

// Exercise real event handlers and offline persistence with a minimal DOM adapter.
class Element {
  constructor(tag='div') { this.tagName=tag; this.children=[]; this.style={}; this.dataset={}; this.value=''; this.open=false; this.listeners={}; this.classList={toggle(){}}; }
  get options() { return this.children; }
  insertBefore(child,target) { this.children.splice(this.children.indexOf(target),0,child); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children=children; }
  setAttribute(name,value) { this[name]=value; }
  addEventListener(type,listener) { (this.listeners[type] ??= []).push(listener); }
  dispatch(type,event) { for(const listener of this.listeners[type] ?? []) listener(event); }
  showModal() { this.open=true; }
  close() { this.open=false; }
  focus() {}
  cloneNode() { return Object.assign(new Element(this.tagName),{value:this.value,textContent:this.textContent}); }
}
async function startApp({legacy=false, both=false, full=false}={}) {
  const html=await readFile(new URL('../public/shopping.html',import.meta.url),'utf8');
  const nodes=new Map([...html.matchAll(/id="([^"]+)"/g)].map(m=>[`#${m[1]}`,new Element()]));
  nodes.get('#offer-validity').value='all';
  const id='12345678-1234-1234-1234-123456789012',token='a'.repeat(64);
  const stored={active:{id,token},lists:{[id]:{name:'Test',base:[],pending:[],created:true,loaded:true,localOnly:true,token}}};
  // Fixture stabile: le prove di interazione non dipendono dall'edizione pubblicata oggi.
  const catalog=JSON.parse(await readFile(new URL('./fixtures/catalog-20001.json',import.meta.url),'utf8'));
  const photoArchive=JSON.parse(await readFile(new URL('../public/data/archived-offers.json',import.meta.url),'utf8'));
  stored.lists[id].pending=[{op_id:'23456789-1234-1234-1234-123456789012',kind:'add',item_id:'34567890-1234-1234-1234-123456789012',data:{name:'Latte',quantity:'1'}}].filter(()=>legacy || both);
  const original=JSON.stringify(stored);
  const memory=new Map([[legacy ? 'spesa-insieme:v1' : 'organaizer:v1',original]]);
  if(both) memory.set('spesa-insieme:v1',JSON.stringify({...stored,active:null,lists:{}}));
  let failStorage=full;
  const context=vm.createContext({bindFlyerRefresh(){},Option:class extends Element {constructor(text,value){super('option');this.textContent=text;this.value=value;}},...core,mapTriscount,...shoppingHistory,...recommendations,config:{},crypto:webcrypto,URLSearchParams,Intl,AbortSignal,
    document:{querySelector:selector=>nodes.get(selector),querySelectorAll:()=>[],createElement:tag=>new Element(tag),createTextNode:text=>({textContent:text}),addEventListener(){}},
    navigator:{onLine:false},location:{hash:'',protocol:'http:',hostname:'test'},window:{addEventListener(){},visualViewport:{scale:1,addEventListener(){}}},
    localStorage:{getItem:key=>memory.get(key) ?? null,setItem:(key,value)=>{if(failStorage) throw Error('Full');memory.set(key,value);}},
    fetch:async path=>({ok:true,json:async()=>path.includes('archived-offers')?photoArchive:catalog}),setInterval(){},setTimeout(){},clearTimeout(){},confirm:()=>true
  });
  const source=(await readFile(new URL('../public/app.js',import.meta.url),'utf8')).replace(/^import .*;\r?\n/gm,'');
  vm.runInContext(source,context);
  await new Promise(resolve=>setImmediate(resolve));
  return {context,nodes,run:script=>vm.runInContext(script,context),memory,original,snapshot:()=>JSON.parse(memory.get('organaizer:v1')).lists[id],fail:()=>{failStorage=true;}};
}

test('tap sul volantino, quantità, acquisto, rimozione e riaggiunta mantengono prezzi e stato',async()=>{
  const app=await startApp(), {nodes,run}=app;
  nodes.get('#open-flyer').onclick();
  assert.ok(nodes.get('#page-dialog').open);
  assert.equal(nodes.get('#page-hotspots').children.length,12);
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),1);
  assert.equal(nodes.get('#estimate-total').textContent,core.money(.75));
  let controls=nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='item-meta').children[0];
  controls.children[2].onclick();
  assert.equal(run('itemsNow().length'),2);
  assert.equal(nodes.get('#estimate-total').textContent,core.money(1.50));
  controls=nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='item-meta').children[0];
  controls.children[1].value='4';controls.children[1].onchange();
  assert.equal(run('itemsNow().length'),4);
  assert.equal(nodes.get('#estimate-total').textContent,core.money(3.00));
  nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='check').onclick();
  assert.equal(nodes.get('#items').children.filter(row=>row.dataset.itemId).length,1);
  assert.ok(nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].className.includes('collapsed'));
  assert.equal(nodes.get('#done-items').children.length,0);
  nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='item-info').children.find(n=>n.className==='item-toggle').onclick();
  assert.ok(!nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].className.includes('collapsed'));
  assert.equal(run('itemsNow().filter(i=>i.checked).length'),4);
  assert.equal(nodes.get('#estimate-total').textContent,core.money(3.00));
  assert.equal(nodes.get('#page-hotspots').children[0]['aria-pressed'],'true');
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),0);
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),1);
  assert.equal(core.projectItems(app.snapshot().base,app.snapshot().pending).length,1);
  nodes.get('#next-page').onclick();
  assert.equal(nodes.get('#page-position').textContent,'2 / 20');
  assert.equal(nodes.get('#page-hotspots').children.length,42);
});

test('i consigli condivisi leggono solo gli scontrini delle liste autorizzate del gruppo aperto',async()=>{
 const {run}=await startApp();
 run(`accountOwner='organaizer:user:alice';accountUser={id:'alice'};sharedGroup={id:'family-a'};groupRows=[{id:'allowed'}];
 database.lists.allowed={historyOwner:'organaizer:user:bob',closure:{receipt:{id:'allowed',date:'2026-11-20',closed_at:'now',items:[]}}};
 database.lists.private={historyOwner:'organaizer:user:alice',groupId:'family-b',closure:{receipt:{id:'private',date:'2026-11-20',closed_at:'now',items:[]}}};`);
 assert.equal(run('JSON.stringify(recommendationReceipts().map(r=>r.id))'),'["allowed"]');
 run('sharedGroup=null');assert.equal(run('recommendationReceipts().length'),0);
});

test('solo un tap breve seleziona il prodotto: trascinamenti, pressione lunga, pinch e annullamento non modificano la lista',async()=>{
  const {nodes,run}=await startApp();
  nodes.get('#open-flyer').onclick();
  const canvas=nodes.get('#page-canvas');
  const touch=(x,y)=>({clientX:x,clientY:y});
  const send=(type,touches,timeStamp,changedTouches=touches)=>canvas.dispatch(type,{touches,changedTouches,timeStamp});
  const click=(detail=1)=>{
    let prevented=false;
    canvas.dispatch('click',{detail,preventDefault(){prevented=true;},stopImmediatePropagation(){}});
    if(!prevented) nodes.get('#page-hotspots').children[0].onclick();
    return prevented;
  };
  const tap=()=>{
    send('touchstart',[touch(100,100)],0);
    send('touchend',[],100,[touch(103,102)]);
    assert.equal(click(),false);
  };
  run('window.visualViewport.scale=2');
  tap();assert.equal(run('itemsNow().length'),1);
  // Un trascinamento deve restare tale anche tornando al punto di partenza.
  for(const [dx,dy] of [[90,0],[0,90],[9,9],[-90,-90]]) {
    send('touchstart',[touch(100,100)],0);
    send('touchmove',[touch(100+dx,100+dy)],100);
    send('touchend',[],200,[touch(100,100)]);
    assert.equal(click(),true);
    assert.equal(run('itemsNow().length'),1);
    assert.equal(nodes.get('#page-position').textContent,'1 / 20');
  }
  send('touchstart',[touch(100,100)],0);
  send('touchend',[],600,[touch(100,100)]);
  assert.equal(click(),true);
  // Pinch: il dito rimasto sullo schermo non avvia un nuovo tap.
  send('touchstart',[touch(100,100)],0);
  send('touchstart',[touch(100,100),touch(200,200)],10);
  send('touchend',[touch(100,100)],50,[touch(200,200)]);
  send('touchend',[],100,[touch(100,100)]);
  assert.equal(click(),true);
  send('touchstart',[touch(100,100)],0);
  send('touchcancel',[],100);
  assert.equal(click(),true);
  assert.equal(run('itemsNow().length'),1);
  tap();assert.equal(run('itemsNow().length'),0);
  // La tastiera continua a funzionare anche dopo un gesto annullato.
  send('touchcancel',[],100);
  assert.equal(click(0),false);assert.equal(run('itemsNow().length'),1);
});

test('lo swipe cambia pagina solo senza zoom e non genera una selezione',async()=>{
  const {nodes,run}=await startApp();
  nodes.get('#open-flyer').onclick();
  const canvas=nodes.get('#page-canvas');
  const swipe=()=>{
    canvas.dispatch('touchstart',{touches:[{clientX:200,clientY:100}],timeStamp:0});
    canvas.dispatch('touchend',{touches:[],changedTouches:[{clientX:100,clientY:102}],timeStamp:150});
  };
  swipe();assert.equal(nodes.get('#page-position').textContent,'2 / 20');
  let prevented=false;
  canvas.dispatch('click',{detail:1,preventDefault(){prevented=true;},stopImmediatePropagation(){}});
  assert.equal(prevented,true);assert.equal(run('itemsNow().length'),0);
  run('window.visualViewport.scale=2');
  swipe();assert.equal(nodes.get('#page-position').textContent,'2 / 20');
  run('window.visualViewport.scale=1');
  swipe();assert.equal(nodes.get('#page-position').textContent,'3 / 20');
});

test('la modifica di quantità viene annullata interamente se il salvataggio fallisce',async()=>{
  const {nodes,run,fail}=await startApp();
  nodes.get('#open-flyer').onclick();nodes.get('#page-hotspots').children[0].onclick();
  fail();
  const controls=nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='item-meta').children[0];
  controls.children[1].value='5';controls.children[1].onchange();
  assert.equal(run('itemsNow().length'),1);
  assert.equal(controls.children[1].value,1);
});


test('la rinomina recupera lista, token e coda offline e conserva la copia precedente',async()=>{
  const app=await startApp({legacy:true});
  assert.equal(app.memory.get('spesa-insieme:v1'),app.original);
  assert.equal(app.memory.get('organaizer:v1'),app.original);
  assert.equal(app.run('itemsNow()[0].name'),'Latte');
  assert.equal(app.snapshot().pending.length,1);
  assert.equal(app.snapshot().token,'a'.repeat(64));
});

test('i dati OrganAIzer esistenti prevalgono sulla copia precedente',async()=>{
  const app=await startApp({both:true});
  assert.equal(app.memory.get('organaizer:v1'),app.original);
  assert.equal(app.run('itemsNow()[0].name'),'Latte');
});

test('memoria piena durante la migrazione conserva intatta la coda precedente',async()=>{
  const app=await startApp({legacy:true,full:true});
  assert.equal(app.memory.get('spesa-insieme:v1'),app.original);
  assert.equal(app.memory.has('organaizer:v1'),false);
  assert.equal(app.nodes.get('#notice').hidden,false);
});

test('chiusura salva totale scontrino e foto, blocca le modifiche e permette una nuova lista',async()=>{
  const app=await startApp(),{nodes,run}=app;
  nodes.get('#open-flyer').onclick();nodes.get('#page-hotspots').children[0].onclick();
  nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='check').onclick();
  nodes.get('#close-shopping').onclick();assert.equal(nodes.get('#checkout-amount').value,'0.75');
  nodes.get('#checkout-amount').value='0,70';
  await nodes.get('#checkout-form').onsubmit({preventDefault(){}});
  const receipt=app.snapshot().closure.receipt;
  assert.equal(receipt.amount_cents,70);assert.equal(receipt.estimate_cents,75);
  assert.equal(receipt.items.length,1);assert.ok(receipt.items[0].photo.path.includes('20001-20261112'));
  assert.equal(app.snapshot().closure.pending,false);
  assert.ok(!nodes.get('#shopping-lists').children.some(chip=>chip.dataset.listId===receipt.id));
  assert.equal(nodes.get('#add-form').hidden,true);
  const operations=app.snapshot().pending.length;
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(app.snapshot().pending.length,operations);
  await nodes.get('#checkout-form').onsubmit({preventDefault(){}});
  assert.equal(app.snapshot().closure.receipt.amount_cents,70);
  nodes.get('#new-shopping').onclick();assert.equal(run('draftList'),true);
  assert.equal(nodes.get('#welcome').hidden,false);assert.equal(app.snapshot().closure.receipt.amount_cents,70);
  nodes.get('#list-name').value='Nuova spesa';await nodes.get('#create-form').onsubmit({preventDefault(){}});
  assert.equal(nodes.get('#offers').children[0].disabled,false);
  assert.notEqual(run('link.id'),receipt.id);
});

test('più liste mantengono prodotti e coda separati e il form non sparisce durante un aggiornamento',async()=>{
  const {nodes,run}=await startApp();
  const first=run('link.id');
  nodes.get('#product-name').value='Pane';nodes.get('#add-form').onsubmit({preventDefault(){}});
  nodes.get('#another-list').onclick();
  nodes.get('#list-name').value='Festa';
  await run('refreshLists()');
  assert.equal(nodes.get('#welcome').hidden,false);
  assert.equal(nodes.get('#list-name').value,'Festa');
  nodes.get('#cancel-create').onclick();
  assert.equal(nodes.get('#workspace').hidden,false);
  assert.equal(run('link.id'),first);
  nodes.get('#another-list').onclick();
  await nodes.get('#create-form').onsubmit({preventDefault(){}});
  const second=run('link.id');assert.notEqual(first,second);
  assert.equal(run('itemsNow().length'),0);
  nodes.get('#product-name').value='Latte';nodes.get('#add-form').onsubmit({preventDefault(){}});
  const firstChip=nodes.get('#shopping-lists').children.find(b=>b.dataset.listId===first);
  run('busy=true;renderListPicker()');
  assert.equal(nodes.get('#shopping-lists').children.find(b=>b.dataset.listId===first),firstChip);
  assert.equal(firstChip['aria-disabled'],'true');firstChip.onclick();assert.equal(run('link.id'),second);
  run('busy=false;renderListPicker()');assert.equal(firstChip['aria-disabled'],'false');
  nodes.get('#shopping-lists').children.find(b=>b.dataset.listId===first).onclick();
  assert.equal(run('itemsNow()[0].name'),'Pane');
  nodes.get('#shopping-lists').children.find(b=>b.dataset.listId===second).onclick();
  assert.equal(run('itemsNow()[0].name'),'Latte');
});

test('i prodotti della precedente edizione conservano la propria foto, anche nello storico',async()=>{
  const app=await startApp(),{run,nodes}=app;
  const old=JSON.parse(await readFile(new URL('../public/data/archived-offers.json',import.meta.url),'utf8')).offers[0];
  const date=d=>d.split('-').reverse().join('/');
  const item={id:'88888888-8888-4888-8888-888888888888',name:[old.brand,old.name].filter(Boolean).join(' '),quantity:old.size,price:old.price,checked:true,created_at:'2026-11-11T10:00:00Z',note:`Offerta dal ${date(old.valid_from)} al ${date(old.valid_until)} · pag. ${old.page}`};
  run(`state.base=[${JSON.stringify(item)}];state.pending=[];render();`);
  const frame=nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='product-photo');
  assert.equal(frame.children[0].src,old.local_page);
  nodes.get('#close-shopping').onclick();await nodes.get('#checkout-form').onsubmit({preventDefault(){}});
  assert.equal(app.snapshot().closure.receipt.items[0].photo.path,old.local_page);
});

test('chiusura con memoria piena lascia la lista aperta e tutti i prodotti intatti',async()=>{
  const app=await startApp(),{nodes,fail,run}=app;
  nodes.get('#open-flyer').onclick();nodes.get('#page-hotspots').children[0].onclick();
  nodes.get('#items').children.filter(row=>row.dataset.itemId)[0].children.find(n=>n.className==='check').onclick();
  nodes.get('#close-shopping').onclick();fail();
  await nodes.get('#checkout-form').onsubmit({preventDefault(){}});
  assert.equal(run('!!state.closure'),false);assert.equal(run('itemsNow().length'),1);
  assert.equal(nodes.get('#checkout-error').hidden,false);assert.equal(nodes.get('#checkout-dialog').open,true);
});


test('i prodotti spuntati vanno in fondo e tornano tra quelli da acquistare togliendo la spunta',async()=>{
  const {nodes,run}=await startApp();
  run("addItem('Latte'); addItem('Pane'); addItem('Uova');");
  const rows=()=>nodes.get('#items').children.filter(row=>row.dataset.itemId);
  const names=()=>rows().map(row=>row.children.find(n=>n.className==='item-info').children[0].textContent);
  const check=row=>row.children.find(n=>n.className==='check').onclick();
  check(rows()[0]);
  assert.deepEqual(names(),['Pane','Uova','Latte']);
  assert.ok(rows()[2].className.includes('collapsed'));
  check(rows()[0]);
  assert.deepEqual(names(),['Uova','Latte','Pane']);
  check(rows()[1]);
  assert.deepEqual(names(),['Latte','Uova','Pane']);
  assert.equal(run('itemsNow().length'),3);
});

test('la spunta è immediatamente salvata senza dissolvenze o attese prima del riordino',async()=>{
  const {nodes,run}=await startApp();
  run("addItem('Latte'); addItem('Pane');");
  const row=nodes.get('#items').children.filter(row=>row.dataset.itemId)[0];
  row.animate=()=>{throw Error('Non deve esserci una fase di sparizione prima del salvataggio');};
  row.children.find(n=>n.className==='check').onclick();
  assert.equal(run('itemsNow().filter(i=>i.checked).length'),1);
  assert.ok(nodes.get('#items').children.filter(row=>row.dataset.itemId).at(-1).className.includes('collapsed'));
});


test('una offerta futura è consultabile ma non aggiungibile come acquisto corrente',async()=>{
 const app=await startApp();
 assert.equal(app.run("addItem('Prodotto futuro','',{...catalog.offers[0],valid_from:'2099-01-01',valid_until:'2099-01-07'})"),false);
 assert.equal(app.run('itemsNow().length'),0);
});

test('la pagina e la lista distinguono due volantini con la stessa offerta sulla stessa pagina',async()=>{
  const {nodes,run}=await startApp();
  run(`
    const first = catalog.flyers[0];
    const original = catalog.offers.find(offer => offer.page === 1);
    const second = {...first,id:'seconda',title:'Seconda edizione',url:first.url+'?edition=2',local_pages:first.local_pages.map(asset=>asset.replace(/flyers\\/[^/]+/,'flyers/seconda'))};
    catalog.flyers=[first,second];
    catalog.offers=[original,{...original,id:'seconda-offerta',flyer_url:second.url,local_page:second.local_pages[0]}];
    catalog.offers= catalog.offers.map(offer=>({...offer,valid_from:'2020-01-01',valid_until:'2099-12-31'}));
    configureCatalog();
  `);
  assert.equal(nodes.get('#flyer-edition').children.length,2);
  nodes.get('#open-flyer').onclick();
  assert.equal(nodes.get('#page-hotspots').children.length,1);
  nodes.get('#page-hotspots').children[0].onclick();
  nodes.get('#flyer-edition').onchange({target:{value:'seconda'}});
  nodes.get('#open-flyer').onclick();
  assert.equal(nodes.get('#page-hotspots').children.length,1);
  assert.equal(nodes.get('#page-hotspots').children[0]['aria-pressed'],'false');
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),2);
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),1);
  assert.equal(run('isSelected(catalog.offers[0])'),true);
});

test('il volantino automatico apre la prima pagina utile e alterna la selezione senza conferma',async()=>{
  const {nodes,run}=await startApp();
  run(`
    catalog.flyers[0].extraction_version=3;
    const product=catalog.offers.find(offer=>offer.page===2);
    catalog.offers=[{...product,extraction:'automatic',geometry_status:'pdf_images_and_text',
      region:[0,0,1,1],touch_regions:[[0,0,1,1]],price_region:[.4,.4,.06,.04],
      description_region:[.3,.4,.08,.04],valid_from:'2020-01-01',valid_until:'2099-12-31'}];
  `);
  nodes.get('#open-flyer').onclick();
  assert.equal(nodes.get('#page-position').textContent,'2 / 20');
  const hotspots=nodes.get('#page-hotspots').children;
  assert.equal(hotspots.length,2);
  assert.equal(hotspots[1].style.width,'6%');
  // A larger background photo cannot steal a price or a smaller photo.
  run(`globalThis.overlap=[{...catalog.offers[0],id:'large',photo_region:[0,0,.8,.8]},
    {...catalog.offers[0],id:'small',photo_region:[.1,.1,.1,.1],price_region:[.6,.6,.1,.1]}]`);
  assert.equal(run("automaticOfferAt(overlap,.15,.15).id"),'small');
  assert.equal(run("automaticOfferAt(overlap,.65,.65).id"),'small');
  assert.equal(run("automaticOfferAt(overlap,.9,.9)"),null);
  hotspots[1].onclick();
  assert.equal(run('itemsNow().length'),1);
  nodes.get('#page-hotspots').children[0].onclick();
  assert.equal(run('itemsNow().length'),0);
  nodes.get('#previous-page').onclick();
  assert.equal(nodes.get('#page-hotspots').children.length,0);
});

test('un errore Ipertriscount non impedisce di caricare Conad e non cancella il catalogo precedente',async()=>{
 const {context,run,nodes}=await startApp();
 const before=run("storeCatalogs.get('ipertriscount').offers.length");
 const original=JSON.parse(await readFile(new URL('../public/data/conad-offers.json',import.meta.url),'utf8'));
 context.fetch=async path=>({ok:!path.endsWith('/offers.json'),json:async()=>path.includes('conad-offers')?original:{offers:[],stores:[]}});
 await run('loadCatalog({force:true})');
 assert.equal(run("storeCatalogs.get('ipertriscount').offers.length"),before);
 assert.equal(run("storeCatalogs.get('conad').offers.length"),original.offers.length);
 assert.equal(run("catalogFailures.has('ipertriscount')"),true);
 nodes.get('#offer-store').onchange({target:{value:'conad'}});
 assert.equal(run('catalog.offers.length'),original.offers.length);
});
