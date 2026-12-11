import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const original=await readFile(new URL('../../public/data/offers.json',import.meta.url),'utf8');
const conad=await readFile(new URL('../../public/data/conad-offers.json',import.meta.url),'utf8');
const id='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa';
async function setup(page,{account=true}={}){
 await page.route('https://fonts.googleapis.com/**',r=>r.abort());
 await page.addInitScript(({account})=>{
  sessionStorage.setItem('organaizer:mode','local');
  if(account)localStorage.setItem('organaizer:auth:test.supabase.co',JSON.stringify({access_token:'test-session',refresh_token:'test-refresh',expires_at:Date.now()+3600000,user:{id:'test-user'}}));
 },{account});
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {supabaseUrl:"https://test.supabase.co",supabasePublishableKey:"sb_publishable_test"};'}));
 await page.route('https://test.supabase.co/**',r=>r.fulfill({json:{}}));
 await page.goto('/shopping.html');await page.getByRole('button',{name:'Crea la lista',exact:true}).click();
}
for(const status of ['SUCCEEDED','PARTIAL_SUCCESS','FAILED'])test('refresh '+status+': una POST, manifest e cataloghi verificati senza navigazione',async({page},info)=>{
 let requests=0,published=false;
 await setup(page);
 await page.route('**/data/refresh-status.json',r=>r.fulfill({json:published?{request_id:id,status,stores:[{store:'ipertriscount',status:status==='FAILED'?'deferred':'unchanged',version:createHash('sha256').update(original).digest('hex')},{store:'conad',status:'unchanged',version:createHash('sha256').update(conad).digest('hex')}]}:{}}));
 await page.route('https://test.supabase.co/functions/v1/refresh-flyers*',r=>{
  if(r.request().method()==='POST'){requests++;published=true;expect(r.request().headers().authorization).toBe('Bearer test-session');return r.fulfill({json:{id,requested_at:new Date().toISOString()}});}
  return r.fulfill({json:{status:'RUNNING'}});
 });
 await page.locator('[data-tab=offers]').click();await expect(page.locator('a[href*="actions/workflows/flyers"]')).toHaveCount(0);await page.getByRole('button',{name:'Aggiorna volantini',exact:true}).click();
 await expect(page.locator('#refresh-status')).toContainText({SUCCEEDED:'Aggiornamento completato',PARTIAL_SUCCESS:'Aggiornamento parziale',FAILED:'Aggiornamento non riuscito'}[status]);expect(requests).toBe(1);await expect(page).toHaveURL(/shopping.html/);
 await page.screenshot({path:info.outputPath('refresh-'+status+'.png'),fullPage:true});
});
test('account e rete richiesti; errore configurazione esplicito',async({page})=>{
 await setup(page,{account:false});await page.locator('[data-tab=offers]').click();
 await page.getByRole('button',{name:'Aggiorna volantini',exact:true}).click();await expect(page.locator('#refresh-status')).toContainText('Accedi');
 await page.context().setOffline(true);await page.getByRole('button',{name:'Aggiorna volantini',exact:true}).click();await expect(page.locator('#refresh-status')).toContainText('connessione');
});
test('lista unica: tre sezioni, quantità, cambio negozio e reload persistiti',async({page},info)=>{
 if(info.project.name==='mobile')await page.setViewportSize({width:360,height:800});
 await setup(page,{account:false});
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
test('modulo Spesa avvia il refresh senza link obbligatori a GitHub',async({page})=>{
 await page.route('**/config.js',r=>r.fulfill({contentType:'text/javascript',body:'export default {};'}));
 await page.goto('/');await page.getByRole('button',{name:'Continua senza account'}).click();await page.locator('#dashboard .dashboard-card').first().click();
 const tools=page.locator('#module-tools');
 const refresh=tools.getByRole('button',{name:'Aggiorna volantini'});
 const [openBox,refreshBox]=await Promise.all([tools.getByRole('link',{name:/Apri spesa/}).boundingBox(),refresh.boundingBox()]);
 expect(refreshBox.y).toBe(openBox.y);
 expect(refreshBox.x).toBeGreaterThan(openBox.x+openBox.width);
 await refresh.click();
 await expect(page.locator('#module-tools')).toContainText('non è configurato');await expect(page.locator('#module-tools a[href*="github.com"]')).toHaveCount(0);
});

test('un errore di rete del refresh diagnostica una Edge Function assente',async({page})=>{
 await setup(page);
 await page.route('https://test.supabase.co/functions/v1/refresh-flyers',route=>
  route.request().method()==='POST'?route.abort('failed'):route.fulfill({
   status:404,headers:{'access-control-allow-origin':'*'},json:{message:'Function not found'}
  })
 );
 await page.locator('[data-tab=offers]').click();
 await page.getByRole('button',{name:'Aggiorna volantini',exact:true}).click();
 await expect(page.locator('#refresh-status')).toContainText('deve essere attivato su Supabase');
});
