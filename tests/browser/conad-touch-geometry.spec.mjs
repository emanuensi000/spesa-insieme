import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const catalog=JSON.parse(await readFile(new URL('../../public/data/conad-offers.json',import.meta.url),'utf8'));

async function point(page,x,y){
 return page.evaluate(async({x,y})=>{
  const image=document.querySelector('#page-image'),dialog=document.querySelector('#page-dialog');
  let r=image.getBoundingClientRect();dialog.scrollTop+=r.top+y*r.height-innerHeight*.53;
  await new Promise(requestAnimationFrame);
  r=image.getBoundingClientRect();const px=r.left+x*r.width,py=r.top+y*r.height;
  return {x:px,y:py,id:document.elementFromPoint(px,py)?.closest('[data-offer-id]')?.dataset.offerId};
 },{x,y});
}
async function open(page){
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.route('https://fonts.googleapis.com/**',r=>r.abort());
 await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
 await page.goto('/shopping.html');await page.getByRole('button',{name:'Crea la lista'}).click();
 await page.locator('[data-tab=offers]').click();await page.locator('#offer-store').selectOption('conad');
 await page.locator('#open-flyer').click();
 await page.locator('#page-image').evaluate(async image=>{await image.decode();await new Promise(requestAnimationFrame);});
}

test('Conad: tocchi sulle confezioni originali e sui prezzi agiscono sullo stesso prodotto',async({page},info)=>{
 test.setTimeout(60000);
 await open(page);
 const cases=[['LAVAZZA',.47,.80,.13,.80],['DE CECCO',.83,.48,.88,.81],['GRANAROLO',.17,.38,.25,.59]];
 for(const [name,ix,iy,px,py] of cases){
  const offer=catalog.offers.find(o=>o.page===1&&o.name.includes(name));
  for(const [x,y,selected] of [[ix,iy,true],[px,py,false]]){
   const target=await point(page,x,y);expect(target.id,name).toBe(offer.id);
   if(info.project.name==='mobile')await page.touchscreen.tap(target.x,target.y);else await page.mouse.click(target.x,target.y);
   await expect(page.locator(`#page-hotspots [data-offer-id="${offer.id}"]`).first()).toHaveAttribute('aria-pressed',String(selected));
  }
 }
 await page.screenshot({path:info.outputPath('conad-whole-products.png')});
 const coffee=catalog.offers.find(o=>o.page===1&&o.name.includes('LAVAZZA')),target=await point(page,.47,.80);
 if(info.project.name==='mobile')await page.touchscreen.tap(target.x,target.y);else await page.mouse.click(target.x,target.y);
 await page.locator('#page-dialog .close').click();await page.locator('[data-tab=list]').click();
 await expect(page.locator('#items .product-photo img')).toHaveAttribute('src',coffee.photo_path);
 await expect(page.locator('#items .product-photo img')).toHaveCSS('width',/px$/);
});

test('Conad: tutte le foto e i prezzi hanno un bersaglio proprio su tutte le pagine',async({page})=>{
 test.setTimeout(180000);await open(page);
 for(let n=1;n<=catalog.flyers[0].pages.length;n++){
  await page.locator('#page-jump').selectOption(String(n));
  await page.locator('#page-image').evaluate(async image=>{await image.decode();await new Promise(requestAnimationFrame);});
  for(const offer of catalog.offers.filter(o=>o.page===n)){
   for(const [region,fraction] of [[offer.photo_region,.25],[offer.photo_region,.5],[offer.photo_region,.75],[offer.price_region,.5]]){
    const target=await point(page,region[0]+region[2]*fraction,region[1]+region[3]*fraction);
    const occluder=catalog.offers.find(p=>(offer.occluded_by||[]).includes(p.id)&&p.id===target.id);
    if(!occluder)expect(target.id,`pagina ${n}: ${offer.name}`).toBe(offer.id);
    else expect(occluder.touch_priority).toBeGreaterThan(offer.touch_priority);
   }
  }
 }
});
