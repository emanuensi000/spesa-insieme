import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const catalog=JSON.parse(await readFile(new URL('../../public/data/offers.json',import.meta.url),'utf8'));

async function local(page){
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.route('https://fonts.googleapis.com/**',r=>r.abort());
 await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
 await page.goto('/shopping.html');await page.getByRole('button',{name:'Crea la lista'}).click();
 await page.getByRole('button',{name:'Offerte',exact:true}).click();
}

test('offerte in righe: niente banner o spunte, tocco ripetuto e tastiera aggiungono unità',async({page},info)=>{
 await local(page);await expect(page.locator('.offer-banner')).toHaveCount(0);
 await expect(page.locator('#open-flyer + .recommendations')).toBeVisible();
 await expect(page.locator('#recommendations-note')).toContainText('almeno due spese');
 const rows=page.locator('#offers .offer-row'),first=rows.first();await expect(first).toBeVisible();
 await expect(first.locator('.item-info .item-name')).toBeVisible();await expect(first.locator('.price-tag')).toBeVisible();
 await expect(first.locator('input,.check,button')).toHaveCount(0);
 const boxes=await rows.evaluateAll(nodes=>nodes.slice(0,2).map(n=>{const r=n.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height};}));
 expect(boxes[1].y).toBeGreaterThanOrEqual(boxes[0].y+boxes[0].height);expect(boxes[1].x).toBe(boxes[0].x);
 if(info.project.name==='mobile'){await first.tap();await first.tap();}else{await first.click();await first.click();}
 await expect(first).toContainText('Nella lista: 2');await first.focus();await page.keyboard.press('Enter');
 await expect(first).toBeFocused();await expect(first).toContainText('Nella lista: 3');
 await page.screenshot({path:info.outputPath('offers-rows.png')});
 await page.locator('[data-tab=list]').click();await expect(page.locator('#items .quantity-controls input').first()).toHaveValue('3');
});

test('consigli da scontrini: ricorrenza reale, nessun dato di altri account, tap aggiunge e toglie dal consiglio',async({page},info)=>{
 await local(page);
 await page.evaluate(([product,other])=>{
  const db=JSON.parse(localStorage.getItem('organaizer:v1'));
  for(const [index,date] of ['2026-11-10','2026-11-20'].entries()){
   const make=(id,name,owner,checked)=>({token:'a'.repeat(64),name,historyOwner:owner,base:[],pending:[],localOnly:true,closure:{pending:false,receipt:{id,name,date,closed_at:date+'T12:00:00Z',items:[{name:[product.brand,product.name].join(' '),quantity:product.size,price:product.price,checked},{name:[other.brand,other.name].join(' '),checked:false}]}}});
   db.lists['history-'+index]=make('history-'+index,'Spesa precedente','organaizer:local',true);
   const privateReceipt=make('private-'+index,'Altro account','organaizer:user:bob',true);
   privateReceipt.closure.receipt.items=[{name:[other.brand,other.name].join(' '),checked:true}];
   db.lists['private-'+index]=privateReceipt;
  }
  localStorage.setItem('organaizer:v1',JSON.stringify(db));
 },catalog.offers.slice(0,2));
 await page.reload();await page.getByRole('button',{name:'Offerte',exact:true}).click();
 const recommendations=page.locator('#recommendations .offer-row');await expect(recommendations).toHaveCount(1);
 await expect(recommendations.first()).toContainText(catalog.offers[0].name);await expect(recommendations.first()).toContainText('2 spese');
 await page.screenshot({path:info.outputPath('recommendations.png')});
 if(info.project.name==='mobile')await recommendations.first().tap();else await recommendations.first().click();
 await expect(recommendations).toHaveCount(0);
 await page.locator('[data-tab=list]').click();await expect(page.locator('#items .item-name')).toContainText(catalog.offers[0].name);
 await page.reload();await expect(page.locator('#items .item-name')).toContainText(catalog.offers[0].name);
});
