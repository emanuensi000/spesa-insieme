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
