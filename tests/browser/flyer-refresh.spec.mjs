import {test,expect} from '@playwright/test';

async function setup(page){
 await page.route('https://fonts.googleapis.com/**',r=>r.abort());
 await page.addInitScript(()=>sessionStorage.setItem('organaizer:mode','local'));
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.goto('/shopping.html');
 await page.getByRole('button',{name:'Crea la lista',exact:true}).click();
}
test('lista unica: tre sezioni, quantità, cambio negozio e reload persistiti',async({page},info)=>{
 if(info.project.name==='mobile')await page.setViewportSize({width:360,height:800});
 await setup(page);
 for(const [name,store] of [['Latte','ipertriscount-17'],['Pane','ipertriscount-17'],['Latte','conad-010154'],['Pasta','conad-010154'],['Sale','']]){
  await page.locator('#product-name').fill(name);await page.locator('#manual-store').selectOption(store);await page.locator('#add-form button[type=submit]').click();
 }
 await expect(page.locator('#items .store-section')).toHaveCount(3);await expect(page.locator('#items .item')).toHaveCount(5);
 const productBox=await page.locator('#product-name').boundingBox();expect(productBox.width).toBeGreaterThan(100);
 const storeBox=await page.locator('#manual-store').boundingBox();expect(storeBox.x+storeBox.width).toBeLessThanOrEqual(page.viewportSize().width);

 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.getByRole('button',{name:'Segna acquistato: Pane',exact:true}).click();
 await page.reload();await expect(page.locator('#items .store-section')).toHaveCount(3);await expect(page.getByRole('button',{name:'Da acquistare: Pane',exact:true})).toHaveAttribute('aria-pressed','true');
 await page.getByRole('combobox',{name:'Supermercato di Pasta'}).selectOption('ipertriscount-17');
 await expect(page.locator('#items .store-section').first()).toContainText('3 totali');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(errors).toEqual([]);
 await page.screenshot({path:info.outputPath('store-sections.png'),fullPage:true});
});
test('i volantini si aprono dal modulo Spesa e la vista resta compatta',async({page})=>{
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.goto('/');
 await page.getByRole('button',{name:'Continua senza account'}).click();
 await page.locator('#dashboard .dashboard-card').first().click();
 const tools=page.locator('#module-tools');
 await expect(tools.getByRole('link',{name:/Apri spesa/})).toHaveAttribute('href',/shopping\.html/);
 await expect(tools.getByRole('button',{name:'Aggiorna volantini'})).toHaveCount(0);

 await setup(page);
 await page.locator('[data-tab=offers]').click();
 await expect(page.locator('#catalog-status,#offer-results,#store-freshness,#refresh-flyers,#flyer-refresh-status')).toHaveCount(0);
 await page.locator('#open-flyer').click();
 const dialog=page.getByRole('dialog',{name:'Volantino'});
 await expect(dialog).toBeVisible();
 await expect(dialog.locator('#page-title, :scope > p')).toHaveCount(0);
 await expect(dialog.locator('#page-image')).toBeVisible();
 await dialog.locator('#next-page').click();
 await expect(dialog.locator('#page-jump')).toHaveValue('2');
 await dialog.getByRole('button',{name:'Chiudi'}).click();
 await expect(dialog).not.toBeVisible();
});
