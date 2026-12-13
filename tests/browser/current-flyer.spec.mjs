import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const catalog=JSON.parse(await readFile(new URL('../../public/data/offers.json',import.meta.url),'utf8'));

test('volantino corrente: aree su tutte le pagine e tocco con aggiunta/rimozione immediata',async({page},testInfo)=>{
 test.setTimeout(60000); // La prova carica tutte le venti immagini, non una sola schermata.
 await page.route('**/config.js',route=>route.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
 await page.goto('/shopping.html');await page.getByRole('button',{name:'Crea la lista'}).click();
 await page.locator('[data-tab=offers]').click();
 await page.locator('#open-flyer').click();
 for(let n=1;n<=20;n++){
  await page.locator('#page-jump').selectOption(String(n));
  await expect(page.locator('.product-hotspot')).toHaveCount(catalog.offers.filter(o=>o.page===n).length);
  await expect(page.locator('#page-image')).toHaveJSProperty('complete',true);
 }
 await page.locator('#page-jump').selectOption('1');
 const product=page.locator('.product-hotspot').first();
 await expect(product).toHaveAccessibleName(/Aggiungi Divella.*0,45/);
 const select=async()=>{if(testInfo.project.name==='mobile')await product.tap();else await product.click();};
 await select();await expect(product).toHaveAttribute('aria-pressed','true');
 await select();await expect(product).toHaveAttribute('aria-pressed','false');
 await select();await page.locator('#page-dialog .close').click();
 await page.locator('[data-tab=list]').click();
 await expect(page.locator('#items .item-name')).toHaveText('Divella Pasta di semola formati normali');
 await expect(page.locator('#estimate-total')).toContainText('0,45');
 await page.reload();await expect(page.locator('#items .item-name')).toHaveText('Divella Pasta di semola formati normali');
});

test('Triscount automatico: foto, prezzo, spazio vuoto e swipe',async({page},info)=>{
  const data=structuredClone(catalog);
  data.flyers[0].extraction_version=3;
  const base=data.offers.find(o=>o.page===2);
  data.offers=[{...base,store_id:'ipertriscount-17',extraction:'automatic',
    region:[.041,.176,.148,.085],description_region:[.053,.188,.052,.059],
    price_region:[.126,.211,.051,.038],photo_region:null,touch_regions:null}];
  await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
  await page.route(/\/data\/offers\.json/,r=>r.fulfill({json:data}));
  await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
  await page.goto('/shopping.html');
  await page.getByRole('button',{name:'Crea la lista',exact:true}).click();
  await page.locator('[data-tab=offers]').click();
  await page.locator('#open-flyer').click();
  const zone=page.locator('.product-hotspot');
  await expect(zone).toHaveCount(1);
  await expect(page.locator('#page-selection')).toHaveCount(0);
  const image=page.locator('#page-image');
  await image.evaluate(img=>img.decode());
  await zone.scrollIntoViewIfNeeded();
  const box=await image.boundingBox();
  const mobile=info.project.name==='mobile';
  const tap=(x,y)=>mobile?page.touchscreen.tap(box.x+x*box.width,box.y+y*box.height):
    page.mouse.click(box.x+x*box.width,box.y+y*box.height);
  await tap(.11,.15);
  await expect(zone).toHaveAttribute('aria-pressed','true');
  await tap(.15,.23);
  await expect(zone).toHaveAttribute('aria-pressed','false');
  await tap(.21,.21);
  await expect(zone).toHaveAttribute('aria-pressed','false');
  if(mobile){
    const session=await page.context().newCDPSession(page);
    const x=box.x+.11*box.width,y=box.y+.15*box.height;
    for(const [type,dx] of [['touchStart',0],['touchMove',85],['touchEnd',0]])
      await session.send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchEnd'?[]:[{x:x+dx,y}]});
    await expect(page.locator('#page-jump')).toHaveValue('1');
    await page.locator('#page-jump').selectOption('2');
    await expect(zone).toHaveAttribute('aria-pressed','false');
    await image.evaluate(img=>img.decode());
    await zone.tap();
    await expect(zone).toHaveAttribute('aria-pressed','true');
  }
});

import {pageHashes} from '../../public/triscount-map.js';

test('Triscount: primo tocco senza passare dalla lista, prodotti vicini e pagine irregolari', async({page},info)=>{
  const data=structuredClone(catalog);
  const flyer=data.flyers[0];
  const files=pageHashes.map((sha256,i)=>({sha256,path:'page-'+String(i+1).padStart(2,'0')+'.jpg'}));
  Object.assign(flyer,{files,store_id:'ipertriscount-17',extraction_version:3,valid_from:'2026-12-12',valid_until:'2026-12-24',
    local_pages:files.map(f=>'./flyers/sample/'+f.path),pages:files.map(f=>'https://www.ipertriscount.it/'+f.path)});
  data.offers=[];
  await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
  await page.route(/\/data\/offers\.json/,r=>r.fulfill({json:data}));
  await page.route('**/flyers/sample/*',r=>r.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="664"/>'}));
  await page.clock.install({time:new Date('2026-12-13T12:00:00Z')});
  await page.goto('/shopping.html');
  await page.getByRole('button',{name:'Crea la lista',exact:true}).click();
  await page.locator('[data-tab=offers]').click();
  await page.locator('#open-flyer').click();
  const tap=async(x,y)=>{
    const image=page.locator('#page-image');
    await image.evaluate(img=>img.decode());
    await image.evaluate((img,y)=>{
      const rect=img.getBoundingClientRect();
      const dialog=img.closest('dialog');
      const target=rect.top+y*rect.height/664;
      if(target>dialog.getBoundingClientRect().bottom-40)dialog.scrollTop+=target-window.innerHeight/2;
    },y);
    const rect=await image.boundingBox();
    const point=[rect.x+x*rect.width/700,rect.y+y*rect.height/664];
    if(info.project.name==='mobile')await page.touchscreen.tap(...point);
    else await page.mouse.click(...point);
  };
  const selected=page.locator('.product-hotspot.selected');
  await tap(60,350);
  await expect(selected).toHaveAccessibleName(/Cirio/);
  await tap(60,395);
  await expect(selected).toHaveCount(0);
  await page.locator('#page-jump').selectOption('2');
  await tap(152,102);
  await expect(selected).toHaveAccessibleName(/Bauli Cioccotop pandoro/);
  await tap(250,102);
  await expect(selected).toHaveCount(2);
  await tap(192,148);
  await expect(selected).toHaveAccessibleName(/Bauli Cioccotop panettone/);
  await page.locator('#page-jump').selectOption('14');
  await tap(170,150);
  await expect(selected).toHaveAccessibleName(/Muscolo/);
  await page.locator('#page-dialog .close').click();
  await page.locator('[data-tab=list]').click();
  await expect(page.locator('#items .item-name')).toHaveText(['Bauli Cioccotop panettone','Muscolo di bovino']);
});

test('Sfogliare avanti e indietro mantiene centrati stampa e bersagli touch',async({page},info)=>{
  await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
  await page.route(/\/flyers\/.*page-\d+\.jpg/,r=>{
    const n=Number(r.request().url().match(/page-(\d+)/)[1]);
    const x=n===3?20:n%2?0:40;
    const body='<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="900"><rect width="1000" height="900" fill="white"/><rect x="'+x+'" width="960" height="900" fill="red"/></svg>';
    return r.fulfill({contentType:'image/svg+xml',body});
  });
  await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
  await page.goto('/shopping.html');
  await page.getByRole('button',{name:'Crea la lista',exact:true}).click();
  await page.locator('[data-tab=offers]').click();
  await page.locator('#open-flyer').click();
  const session=await page.context().newCDPSession(page);
  let top,previous=1;
  for(const n of [1,2,3,2,1]){
    if(top!==undefined){
      const forward=n>previous;
      if(info.project.name==='mobile'){
        const [start,end]=forward?[260,120]:[120,260];
        for(const [type,x] of [['touchStart',start],['touchMove',end],['touchEnd',0]])
          await session.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y:top+70}]:[]});
      }else await page.keyboard.press(forward?'ArrowRight':'ArrowLeft');
    }
    await expect(page.locator('#page-jump')).toHaveValue(String(n));
    await page.locator('#page-image').evaluate(img=>img.decode());
    await expect(page.locator('#page-hotspots')).toBeVisible();
    const image=await page.locator('#page-image').boundingBox();
    const zones=await page.locator('#page-hotspots').boundingBox();
    const printCenter=image.x+image.width*(n===3 ? .5 : n===1 ? .48 : .52);
    expect(Math.abs(printCenter-page.viewportSize().width/2)).toBeLessThan(1);
    expect(zones).toEqual(image);
    top??=image.y;
    expect(image.y).toBe(top);
    await expect(page.locator('.product-hotspot.selected')).toHaveCount(0);
    previous=n;
  }
});
