import {test,expect} from '@playwright/test';

async function local(page){
 await page.route('https://fonts.googleapis.com/**',route=>route.abort());
 await page.route('**/config.js',route=>route.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.clock.install({time:new Date('2026-11-29T12:00:00Z')});
 await page.goto('/');await page.getByRole('button',{name:'Continua senza account'}).click();
}

test('Spesa: tutte le liste, apertura dal riquadro e azioni indipendenti',async({page},info)=>{
 await local(page);
 await page.evaluate(()=>{
  const db=JSON.parse(localStorage.getItem('organaizer:local')),group=db.active;
  db.snapshots[group].items=[{id:'22222222-2222-4222-8222-222222222222',group_id:group,kind:'shopping',version:1,data:{title:'Spesa del weekend',status:'done',note:'Tocca qui per aprire',url:'./shopping.html#list=33333333-3333-4333-8333-333333333333&key='+ 'a'.repeat(64)}}];
  localStorage.setItem('organaizer:local',JSON.stringify(db));
 });
 await page.reload();await page.locator('#dashboard .dashboard-card').first().click();
 await expect(page.locator('#module-description')).toBeHidden();
 await expect(page.locator('#item-search')).toBeHidden();await expect(page.locator('#item-filter')).toBeHidden();
 const card=page.locator('.shopping-resource');await expect(card).toHaveCount(1);
 await expect(card.locator('.status-button')).toHaveCount(0);await expect(card.getByText('Apri lista',{exact:false})).toHaveCount(0);
 await card.getByRole('button',{name:'Modifica',exact:true}).click();
 await expect(page.locator('#editor-dialog')).toBeVisible();await page.locator('#editor-dialog .close-dialog').click();
 await expect(page).not.toHaveURL(/shopping.html/);
 await page.screenshot({path:info.outputPath('shopping-lists.png'),fullPage:true});
 await card.getByText('Tocca qui per aprire',{exact:true}).click();
 await expect(page).toHaveURL(/shopping.html\?group=/);
 await expect(page.locator('#shopping-group-label')).toBeHidden();await expect(page.locator('#rename-shopping')).toBeHidden();
 await expect(page.locator('#shopping-lists > button').last()).toHaveAttribute('id','another-list');
});

test('Conad Pollio: cambio negozio, prodotto touch e conservazione passando a Triscount',async({page},info)=>{
 await local(page);await page.goto('/shopping.html');await page.getByRole('button',{name:'Crea la lista'}).click();
 await page.locator('[data-tab=offers]').click();await page.locator('#offer-store').selectOption('conad');
 await expect(page.locator('.offer-banner')).toHaveCount(0);await expect(page.locator('#offer-store')).toHaveValue('conad');
 await expect(page.locator('#catalog-status,#offer-results,#store-freshness,#refresh-flyers')).toHaveCount(0);
 await page.locator('#open-flyer').click();await expect(page.locator('#page-position')).toHaveText('1 / 40');
 const product=page.locator('.product-hotspot').first();await expect(product).toHaveAccessibleName(/LAVAZZA.*11,29/);
 if(info.project.name==='mobile')await product.tap();else await product.click();
 await expect(product).toHaveAttribute('aria-pressed','true');
 await page.screenshot({path:info.outputPath('conad-touch.png')});
 await page.locator('#page-dialog .close').click();await page.locator('#offer-store').selectOption('ipertriscount');
 await page.locator('[data-tab=list]').click();await expect(page.locator('#items .item-name')).toContainText('LAVAZZA');
 await expect(page.locator('#items .product-photo img')).toHaveAttribute('src',/conad-photo-/);
 await expect(page.locator('#estimate-total')).toContainText('11,29');
});
