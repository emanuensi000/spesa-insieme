import {activeOffers,matchesOffer,romeDate} from './core.js';

const filler=new Set(['di','del','della','delle','dei','degli','da','al','alla','alle','agli','lo','la','le','il','gli','i','e','con','per','un','una','vari','varie','tipi','tipo','formati','formato','assortiti','assortite','g','kg','gr','ml','cl','l','litro','litri','x','pz','pezzi','confezione']);
function tokens(value){return [...new Set(String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z\s]/g,' ').split(/\s+/).filter(w=>w.length>1&&!filler.has(w)))].sort();}
const dietary=['senza','lattosio','glutine','integrale','vegetale','vegano','vegana'];
function sameProduct(history,offer){
 const current=new Set(offer);
 if(dietary.some(word=>history.includes(word)&&!current.has(word)))return false;
 const overlap=history.filter(word=>current.has(word)).length;
 return history.length===1?overlap===1:overlap>=2&&overlap/history.length>=.8;
}

// Ricorrenza = spese distinte, non numero di confezioni nello stesso scontrino.
export function recurringOffers(receipts,offers,{today=romeDate(),items=[],limit=8}={}){
 const start=new Date(today+'T12:00:00Z');start.setUTCDate(start.getUTCDate()-180);
 const cutoff=start.toISOString().slice(0,10),history=new Map();
 for(const [index,receipt] of receipts.entries()){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(receipt.date||'')||receipt.date<cutoff||receipt.date>today)continue;
  for(const item of receipt.items||[]){
   if(!item.checked||item.deleted)continue;
   const words=tokens(item.name);if(!words.length)continue;
   const key=words.join(' '),entry=history.get(key)||{words,purchases:new Map()};
   entry.purchases.set(receipt.id||String(index),receipt.date);history.set(key,entry);
  }
 }
 const candidates=[],seen=new Set();
 for(const offer of activeOffers(offers,today)){
  const words=tokens([offer.brand,offer.name].join(' ')),purchases=new Map();
  if(items.some(item=>!item.deleted&&(matchesOffer(item,offer)||sameProduct(tokens(item.name),words))))continue;
  for(const entry of history.values())if(sameProduct(entry.words,words))for(const [id,date] of entry.purchases)purchases.set(id,date);
  if(purchases.size<2)continue;
  const key=JSON.stringify([offer.store_group,words,offer.size,offer.price,offer.discount_percent]);
  if(seen.has(key))continue;seen.add(key);
  candidates.push({offer,count:purchases.size,last:[...purchases.values()].sort().at(-1)});
 }
 return candidates.sort((a,b)=>b.count-a.count||b.last.localeCompare(a.last)||a.offer.name.localeCompare(b.offer.name,'it')).slice(0,limit);
}
