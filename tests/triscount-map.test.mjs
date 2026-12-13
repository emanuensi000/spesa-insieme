import test from 'node:test';
import assert from 'node:assert/strict';
import {mapTriscount,pageHashes} from '../public/triscount-map.js';

function sample(){
  const files=pageHashes.map((sha256,i)=>({sha256,path:'page-'+String(i+1).padStart(2,'0')+'.jpg'}));
  const flyer={files,store_id:'ipertriscount-17',local_pages:files.map(f=>'./flyers/sample/'+f.path),url:'sample',valid_from:'2026-12-12',valid_until:'2026-12-24'};
  return {flyers:[flyer],offers:[]};
}

test('Triscount: celle distinte, interne alla pagina, anche senza dati OCR',()=>{
  const data=sample();
  mapTriscount(data);
  assert.equal(new Set(data.offers.map(o=>o.id)).size,768);
  for(let page=1;page<=24;page++){
    const products=data.offers.filter(o=>o.page===page);
    assert.equal(products.length,[9,42,42,42,42,42,42,42,42,7,31,34,32,8,11,42,42,42,42,42,42,31,17,0][page-1],String(page));
    for(const [i,p] of products.entries()){
      const [x,y,w,h]=p.region;
      assert.ok(x>=0&&y>=0&&w>0&&h>0&&x+w<=1.000001&&y+h<=1.000001);
      assert.ok(p.name&&Number.isFinite(p.price)&&p.price>0);
      for(const q of products.slice(i+1)){
        const [a,b,d,e]=q.region;
        assert.ok(Math.min(x+w,a+d)-Math.max(x,a)<1e-6||Math.min(y+h,b+e)-Math.max(y,b)<1e-6,p.name+' / '+q.name);
      }
    }
  }
});

test('Triscount: una sola pagina diversa lascia intatto il catalogo originale',()=>{
  const data=sample();
  data.flyers[0].files[4].sha256='other';
  data.offers.push({id:'original'});
  mapTriscount(data);
  assert.deepEqual(data.offers,[{id:'original'}]);
});
