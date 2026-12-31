import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const pages=[['dashboard','Dashboard.html'],['onboarding-setup','FirstLaunchSetup.html'],['new-sale','NewSaleAndBarcode.html'],['mobile-scanner','MobileBarcodeScanner.html'],['settings-backup','SettingsAndBackup.html'],['products-inventory','ProductsAndInventory.html'],['purchasing','PurchasingAndSuppliers.html'],['parties','PartiesAndLedger.html'],['finance','FinanceAndAccounting.html'],['reports','ReportsAndAnalytics.html'],['sales-history','SalesInvoicesAndReturns.html'],['settings-advanced','SettingsAndActivation.html']];
const viewports=[['desktop',1440,960],['tablet',820,1180],['mobile',390,844]];
const browser=await chromium.launch({headless:true});const results=[];
for(const [dir,file] of pages){const fp=path.join(root,'screens',dir,file);for(const [name,width,height] of viewports){const page=await browser.newPage({viewport:{width,height}});const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.route(/^https?:/,route=>route.abort());await page.goto('file://'+fp,{waitUntil:'load'});
const loadedScripts=await page.locator('script[src]').evaluateAll(nodes=>nodes.map(node=>node.getAttribute('src')));
const sharedRuntimeIndex=loadedScripts.findIndex(src=>src?.endsWith('/assets/js/app-shell-runtime.js'));
const expectsSharedRuntime=!['mobile-scanner','onboarding-setup'].includes(dir);
if(expectsSharedRuntime&&sharedRuntimeIndex!==0)throw new Error('Shared desktop runtime must be the first external script: '+dir);
let sidebarCollapse='not-applicable';const sidebar=page.locator('#app-sidebar');const navButton=page.locator('#app-sidebar .nav-group > button').first();const navChild=page.locator('#app-sidebar .nav-group > .nav-children, #app-sidebar .nav-group > div.mt-gutter-xs').first();if(name!=='mobile'&&await sidebar.count()&&await navButton.count()&&await navButton.isVisible()){await navChild.waitFor({state:'attached'});const initiallyClosed=await navChild.evaluate(x=>x.hidden);await navButton.click();const opened=!(await navChild.evaluate(x=>x.hidden));await navButton.click();const closed=await navChild.evaluate(x=>x.hidden);sidebarCollapse=initiallyClosed&&opened&&closed?'passed':'failed';}else if(name==='mobile'&&await navChild.count()){sidebarCollapse=await navChild.evaluate(x=>x.hidden)?'passed':'failed';}if(name!=='mobile'){
 const expandable=page.locator('#app-sidebar .nav-group > button[aria-haspopup="true"]');
 for(let n=0;n<await expandable.count();n++){
  const trigger=expandable.nth(n);await trigger.click();
  const submenu=trigger.locator('xpath=following-sibling::*[self::div][1]');
  if(!(await submenu.isVisible())||!(await submenu.locator('a').count()))throw new Error('Sidebar menu did not open a working submenu: '+await trigger.innerText());
  await trigger.click();
 }
}
const d=await page.evaluate(()=>({title:document.title,lang:document.documentElement.lang,dir:document.documentElement.dir,localCssLoaded:[...document.styleSheets].some(s=>s.href&&s.href.endsWith('/assets/css/app.css')),scrollWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,bodyWidth:document.body.scrollWidth,overflowNodes:[...document.querySelectorAll('body *')].map(e=>({tag:e.tagName,id:e.id,cls:typeof e.className==='string'?e.className.slice(0,90):'',left:Math.round(e.getBoundingClientRect().left),right:Math.round(e.getBoundingClientRect().right),width:Math.round(e.getBoundingClientRect().width),scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,overflow:getComputedStyle(e).overflowX,before:getComputedStyle(e,'::before').content,after:getComputedStyle(e,'::after').content})).filter(e=>(e.right>document.documentElement.clientWidth+1||e.left< -1||e.scrollWidth>e.clientWidth+1)&&e.overflow!=='hidden'&&e.overflow!=='auto').slice(0,40),links:[...document.querySelectorAll('a[href]')].map(a=>a.getAttribute('href')).filter(h=>h&&!h.startsWith('#')&&!/^(https?:|mailto:|tel:|javascript:)/.test(h))}));const broken=d.links.filter(h=>!fs.existsSync(path.resolve(path.dirname(fp),h.split('#')[0])));
let mobileNavigation='not-applicable';if(name==='mobile'&&await page.locator('.verag-mobile-menu').count()){await page.locator('.verag-mobile-menu:visible').click({timeout:5000});const opened=await page.locator('body > div[class*="min-h-"] > aside').getAttribute('data-mobile-open')==='true';await page.locator('#verag-mobile-overlay').click({position:{x:4,y:4}});const closed=await page.locator('body > div[class*="min-h-"] > aside').getAttribute('data-mobile-open')===null;mobileNavigation=opened&&closed?'passed':'failed';}
// Reproduce the reported blank-area interaction on every screen size.
await page.mouse.click(2,height-2);
await page.waitForTimeout(100);
const blankClickResponsive=await page.evaluate(()=>document.readyState==='complete'&&!!document.documentElement&&document.documentElement.isConnected);
if(!blankClickResponsive)throw new Error('The page stopped responding after a blank-area click');
let demoControl='not-applicable';const demoButtons=page.locator('button[data-demo-action]:visible');if(await demoButtons.count()){await demoButtons.first().click({timeout:5000});demoControl=(await page.locator('#verag-demo-toast').isVisible())?'passed':'failed';}
let screenshot='';if(name!=='tablet'){const folder=path.join(root,'test-results','screenshots');fs.mkdirSync(folder,{recursive:true});screenshot=dir+'-'+name+'.png';await page.screenshot({path:path.join(folder,screenshot),fullPage:true});}
const finalMetrics=await page.evaluate(()=>({scrollWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,bodyWidth:document.body.scrollWidth}));
results.push({page:dir,viewport:name,...d,...finalMetrics,horizontalOverflow:finalMetrics.scrollWidth>finalMetrics.clientWidth||finalMetrics.bodyWidth>finalMetrics.clientWidth,brokenLocalLinks:broken,jsErrors:errors,mobileNavigation,sidebarCollapse,blankClickResponsive,demoControl,screenshot});await page.close();}}

// Exercise the sale-pricing flow against a deterministic desktop-bridge stub.
const pricingPage=await browser.newPage({viewport:{width:1440,height:960}});const pricingErrors=[];pricingPage.on('pageerror',e=>pricingErrors.push(e.message));
await pricingPage.addInitScript(()=>{window.__postedSales=[];window.__barcodeLookupCalls=[];window.pywebview={api:{
 get_variants:async()=>({ok:true,items:[{variant_id:7,product_name:'آزمایش',variant_title:'نسخه پایه',quantity_micros:1000000,inventory_value_minor:100000,average_unit_cost_minor:100000,sale_price_minor:110000}]}),
 get_customers:async()=>({ok:true,items:[]}),get_accounts:async()=>({ok:true,items:[]}),
 get_app_settings:async()=>({ok:true,settings:{target_profit_markup_percent:'25'}}),
 get_variant_by_barcode:async code=>{window.__barcodeLookupCalls.push(code);return {ok:true,item:{variant_id:7}}},
 post_sale:async payload=>{window.__postedSales.push(payload);return {ok:true,document_id:91}},
 start_mobile_scan_session:async()=>({ok:false,error:'unused'}),stop_mobile_scan_session:async()=>({ok:true}),poll_mobile_scan_session:async()=>({status:'pending'})
}}});
const pricingFile=path.join(root,'screens','new-sale','NewSaleAndBarcode.html');
await pricingPage.goto('file://'+pricingFile,{waitUntil:'domcontentloaded'});
const percentInput=pricingPage.locator('input[aria-label="درصد سود هدف برای این معامله"]');
const priceInput=pricingPage.locator('input[aria-label="قیمت فروش برای این معامله"]');
await percentInput.waitFor({state:'visible'});
try{await pricingPage.waitForFunction(()=>document.querySelector('input[aria-label="قیمت فروش برای این معامله"]')?.value==='12500',null,{timeout:5000})}catch{const debug=await pricingPage.evaluate(()=>({status:[...document.querySelectorAll('[role="status"]')].map(x=>x.textContent),variantOptions:document.querySelectorAll('select option').length,hasMoney:!!window.VeragMoney,unit:document.documentElement.dataset.currencyUnit,base:window.VeragMoney?.fromMinor(100000)}));throw new Error('Sale pricing initialization failed: '+JSON.stringify(debug)+'; page errors: '+JSON.stringify(pricingErrors))}
if(await percentInput.inputValue()!=='25')throw new Error('Business target markup was not loaded into the sale form');
if(await priceInput.inputValue()!=='12500')throw new Error('Initial suggested price is not weighted-average cost plus target markup');
await percentInput.fill('0');
if(await priceInput.inputValue()!=='11000')throw new Error('Zero markup should preserve the catalog sale price');
await percentInput.fill('30');
if(await priceInput.inputValue()!=='13000')throw new Error('Per-sale markup edit did not recalculate suggested price');
await priceInput.fill('14000');
const quantityInput=pricingPage.locator('input[aria-label="تعداد فروش"]');
await quantityInput.fill('');
await pricingPage.getByRole('button',{name:'افزودن به فاکتور'}).click();
if(await pricingPage.locator('table tbody tr').count()!==0)throw new Error('Blank sale quantity was incorrectly accepted');
await quantityInput.fill('1');
await pricingPage.getByRole('button',{name:'افزودن به فاکتور'}).click();
await pricingPage.locator('table tbody tr').first().waitFor({state:'visible'});
await pricingPage.locator('#vr-sale-submit').click();
await pricingPage.waitForFunction(()=>window.__postedSales?.length===1);
const posted=await pricingPage.evaluate(()=>window.__postedSales[0]);
if(posted.lines[0].unit_price_minor!==140000)throw new Error('Manual transaction price was not preserved in the posted sale');
if(posted.lines[0].quantity_micros!==1000000)throw new Error('Sale quantity was not preserved');

// A scanned product must open the confirmation modal; confirming the line must not post a sale.
const scanInput=pricingPage.locator('input[aria-label="بارکد کالا"]');
await scanInput.fill('VRG-BC-00000007');
await scanInput.press('Enter');
await pricingPage.waitForFunction(()=>window.__barcodeLookupCalls?.length===1,{timeout:5000});
try {
 await pricingPage.locator('#confirm-modal:not([hidden])').waitFor({state:'visible',timeout:5000});
} catch {
 const scanStatus=await pricingPage.locator('main [role="status"]').allTextContents();
 const modalElements=await pricingPage.evaluate(()=>Object.fromEntries(['confirm-modal','confirm-product-name','confirm-variant-name','confirm-barcode','confirm-stock','confirm-cost','confirm-base-price','profit-pct-input','sell-price-input','confirm-qty-input','confirm-discount-input'].map(id=>[id,Boolean(document.getElementById(id))])));
 throw new Error('Barcode lookup completed but confirmation modal did not open. Lookup: '+JSON.stringify(await pricingPage.evaluate(()=>window.__barcodeLookupCalls))+'; status: '+JSON.stringify(scanStatus)+'; modal elements: '+JSON.stringify(modalElements));
}
if(await pricingPage.locator('#confirm-product-name').textContent()!=='آزمایش')throw new Error('Scanned product details were not loaded into the confirmation modal');
const confirmPercent=pricingPage.locator('#profit-pct-input');
const confirmPrice=pricingPage.locator('#sell-price-input');
await confirmPercent.fill('40');
if(await confirmPrice.inputValue()!=='14000')throw new Error('Confirmation modal did not recalculate price from the weighted-average cost');
await confirmPrice.fill('14500');
if(await confirmPercent.inputValue()!=='45.0')throw new Error('Manual confirmation price did not update the displayed markup');
await pricingPage.locator('#confirm-qty-input').fill('0.5');
await pricingPage.locator('#confirm-discount-input').fill('500');
await pricingPage.locator('#submit-confirm-btn').click();
if(await pricingPage.locator('#confirm-modal').isVisible())throw new Error('Confirmation modal did not close after adding the item');
if(await pricingPage.evaluate(()=>window.__postedSales.length)!==1)throw new Error('Adding a scanned item incorrectly registered the sale before final approval');
await pricingPage.locator('#vr-sale-submit').click();
await pricingPage.waitForFunction(()=>window.__postedSales?.length===2);
const scannedSale=await pricingPage.evaluate(()=>window.__postedSales[1]);
if(scannedSale.lines[0].unit_price_minor!==145000||scannedSale.lines[0].discount_minor!==5000||scannedSale.lines[0].quantity_micros!==500000)throw new Error('Scanned confirmation values were not preserved in the final sale');

await pricingPage.close();


const barcodePage=await browser.newPage({viewport:{width:1440,height:960},acceptDownloads:true});
const barcodeErrors=[];barcodePage.on('pageerror',e=>barcodeErrors.push(e.message));barcodePage.on('console',m=>{if(m.type()==='error')barcodeErrors.push(m.text())});
await barcodePage.addInitScript(()=>{
 window.__printCalled=false;window.print=()=>{window.__printCalled=true};
 window.__catalogProducts=[
  {product_id:1,variant_id:8,product_name:'کالای آزمایشی',variant_title:'آبی',variant_code:'VRG-SKU-00000008',attributes_json:'{"رنگ":"آبی"}',sku:'SKU-8',category_id:2,category_name:'تیشرت',parent_category_name:'پوشاک',quantity_micros:2000000,purchase_price_minor:90000,sale_price_minor:120000,barcodes:'VRG-BC-00000008',product_active:1,variant_active:1},
  {product_id:2,variant_id:9,product_name:'کالای دوم',variant_title:'قرمز',variant_code:'VRG-SKU-00000009',attributes_json:'{"رنگ":"قرمز"}',sku:'SKU-9',category_id:2,category_name:'تیشرت',parent_category_name:'پوشاک',quantity_micros:1000000,purchase_price_minor:80000,sale_price_minor:110000,barcodes:'VRG-BC-00000009',product_active:1,variant_active:1}
 ];
 window.__catalogVariants=[
  {variant_id:8,product_id:1,product_name:'کالای آزمایشی',variant_title:'آبی',quantity_micros:2000000},
  {variant_id:9,product_id:2,product_name:'کالای دوم',variant_title:'قرمز',quantity_micros:1000000}
 ];
 window.__catalogCreatePayload=null;
 window.pywebview={api:{
  get_products:async()=>({ok:true,items:window.__catalogProducts}),
  get_categories:async()=>({ok:true,items:[{id:1,name:'پوشاک',parent_id:null,parent_name:null},{id:2,name:'تیشرت',parent_id:1,parent_name:'پوشاک'}]}),
  get_variants:async()=>({ok:true,items:window.__catalogVariants}),
  get_stock_movements:async()=>({ok:true,items:[]}),
  get_inventory_summary:async()=>({ok:true,summary:{variant_count:2,quantity_micros:3000000,inventory_value_minor:260000}}),
  create_product_with_variants:async payload=>{
   window.__catalogCreatePayload=payload;const productId=3,variantIds=[];
   payload.variants.forEach((v,i)=>{const id=10+i;variantIds.push(id);const row={product_id:productId,variant_id:id,product_name:payload.name,variant_title:v.title,variant_code:'VRG-SKU-'+String(id).padStart(8,'0'),attributes_json:JSON.stringify(v.attributes),sku:payload.sku,category_id:payload.category_id,category_name:'تیشرت',parent_category_name:'پوشاک',quantity_micros:v.initial_quantity_micros,purchase_price_minor:v.purchase_price_minor,sale_price_minor:v.sale_price_minor,barcodes:'VRG-BC-'+String(id).padStart(8,'0'),product_active:1,variant_active:1};window.__catalogProducts.push(row);window.__catalogVariants.push({variant_id:id,product_id:productId,product_name:payload.name,variant_title:v.title,quantity_micros:v.initial_quantity_micros})});
   return {ok:true,product_id:productId,variant_ids:variantIds};
  },
  get_variant_barcodes:async id=>({ok:true,variant:{variant_id:id,product_name:id>=10?'کالای تازه':id===8?'کالای آزمایشی':'کالای دوم',variant_title:id>=10?'مشکی / L':id===8?'آبی':'قرمز',sale_price_minor:120000},items:[{barcode:'VRG-BC-'+String(id).padStart(8,'0'),symbology:'CODE128',image_data_uri:'data:image/svg+xml;base64,PHN2Zy8+'}]}),
  update_product:async payload=>{window.__updatedProduct=payload;window.__catalogProducts=window.__catalogProducts.map(x=>x.product_id===payload.product_id?{...x,product_name:payload.name,sku:payload.sku}:x);return {ok:true}},
  update_variant:async payload=>{window.__updatedVariant=payload;return {ok:true}},
  create_product_category:async()=>({ok:true,category_id:3}),
  post_inventory_adjustment:async()=>({ok:true,movement_id:1})
 }};
});
await barcodePage.route(/^https?:/,route=>route.abort());
await barcodePage.goto('file://'+path.join(root,'screens','products-inventory','ProductsAndInventory.html'),{waitUntil:'domcontentloaded'});
await barcodePage.locator('#open-add-product-btn').click();
const productNameInput=barcodePage.locator('#tab-products input[placeholder="نام کالا"]');
try{await productNameInput.waitFor({state:'visible',timeout:5000})}catch{
 const debug=await barcodePage.evaluate(()=>({
  readyState:document.readyState,
  scripts:[...document.scripts].map(x=>x.src).filter(Boolean),
  tabHidden:document.querySelector('#tab-products')?.hidden,
  inputs:[...document.querySelectorAll('#tab-products input')].map(x=>({placeholder:x.placeholder,visible:!!(x.offsetWidth||x.offsetHeight||x.getClientRects().length)})),
  api:!!window.pywebview?.api,
  money:!!window.VeragMoney
 }));
 throw new Error('Product registration form did not become visible: '+JSON.stringify(debug)+'; JS errors: '+JSON.stringify(barcodeErrors));
}
await productNameInput.fill('کالای تازه');
await barcodePage.locator('#tab-products select').first().selectOption('2');
const axisKeys=barcodePage.locator('input[placeholder="نام ویژگی؛ مثال: رنگ"]');
const axisValues=barcodePage.locator('input[placeholder="گزینه‌ها با ویرگول؛ مثال: مشکی، آبی، سفید"]');
await axisKeys.first().fill('رنگ');await axisValues.first().fill('مشکی، آبی');
await barcodePage.getByRole('button',{name:'افزودن ویژگی'}).click();
await axisKeys.nth(1).fill('سایز');await axisValues.nth(1).fill('L، XL');
await barcodePage.getByRole('button',{name:'ساخت ترکیب‌های تنوع'}).click();
if(await barcodePage.locator('#tab-products tbody tr').count()!==4)throw new Error('Variant combination builder did not generate the expected 2×2 combinations');
for(let i=0;i<4;i++){const row=barcodePage.locator('#tab-products tbody tr').nth(i);await row.locator('input').nth(0).fill('4');await row.locator('input').nth(1).fill('10000');await row.locator('input').nth(2).fill('15000')}
await barcodePage.getByRole('button',{name:'ثبت کالا و تنوع‌ها'}).click();
await barcodePage.waitForFunction(()=>window.__catalogCreatePayload?.variants?.length===4);
if(await barcodePage.locator('#barcode-modal').isVisible())throw new Error('Barcode should not be displayed automatically after product creation');
if((await barcodePage.locator('#tab-products [role="status"]').textContent()).includes('VRG-BC-'))throw new Error('Barcode value leaked into the product registration status');
if(await barcodePage.locator('[data-tab-target="tab-barcodes"]').count()!==0)throw new Error('Separate barcode navigation should not be displayed');
const newProductCard=barcodePage.locator('#tab-products article').filter({hasText:'کالای تازه'});
if(await newProductCard.locator('button[aria-label^="نمایش بارکد"]:visible').count()!==0)throw new Error('Barcode action should stay hidden until the product variants are opened');
await newProductCard.getByRole('button',{name:'نمایش تنوع‌ها'}).click();
const barcodeIcon=newProductCard.locator('button[aria-label^="نمایش بارکد کالای تازه"]');
await barcodeIcon.first().waitFor({state:'visible'});
await barcodeIcon.first().click();
await barcodePage.locator('#barcode-modal:not([hidden])').waitFor({state:'visible'});
if(!(await barcodePage.locator('#barcode-preview-list img').getAttribute('src')).startsWith('data:image/svg+xml;base64,'))throw new Error('Generated barcode preview was not displayed from the variant details');
await barcodePage.locator('#print-barcode-btn').click();
if(!(await barcodePage.evaluate(()=>window.__printCalled)))throw new Error('Barcode print action was not invoked');
await barcodePage.locator('#close-barcode-modal').click();
if(await barcodePage.locator('#barcode-modal').isVisible())throw new Error('Barcode preview modal did not close');
await newProductCard.getByRole('button',{name:'ویرایش'}).first().click();
await barcodePage.locator('#tab-products input[placeholder="نام کالا"]').fill('کالای تازه ویرایش‌شده');
await barcodePage.getByRole('button',{name:'ذخیره تغییرات'}).click();
await barcodePage.waitForFunction(()=>window.__updatedProduct?.name==='کالای تازه ویرایش‌شده'&&window.__updatedVariant?.variant_id===10);
await barcodePage.locator('html').evaluate(node=>node.classList.add('dark'));
const darkControl=await barcodePage.locator('input[placeholder="نام کالا"]').evaluate(node=>({color:getComputedStyle(node).color,background:getComputedStyle(node).backgroundColor}));
if(darkControl.color!=='rgb(218, 226, 253)'||darkControl.background!=='rgb(23, 31, 51)')throw new Error('Runtime-generated form controls are not readable in dark mode: '+JSON.stringify(darkControl));
const logoImage=barcodePage.locator('img[alt="وراگ بیزینس"]').first();
const localLogo=await logoImage.getAttribute('src');
const logoLoaded=await logoImage.evaluate(node=>node.complete&&node.naturalWidth>0);
if(!localLogo?.includes('/stitch_verag_business_desktop_ui_ux/brand_full_78dbe5.png/screen.png')||!logoLoaded)throw new Error('Original VERAG brand artwork did not load from the local UI assets');
await barcodePage.close();


const purchasePage=await browser.newPage({viewport:{width:1440,height:960}});
await purchasePage.addInitScript(()=>{
 window.__purchases=[];
 window.pywebview={api:{
  get_suppliers:async()=>({ok:true,items:[{id:2,display_name:'تأمین‌کننده آزمون',party_type:'supplier'}]}),
  get_variants:async()=>({ok:true,items:[{variant_id:8,product_id:1,product_name:'کالای آزمایشی',variant_title:'آبی',purchase_price_minor:90000,sale_price_minor:120000,quantity_micros:0}]}),
  get_accounts:async()=>({ok:true,items:[{id:1,account_name:'صندوق اصلی',account_type:'cash',balance_minor:0,is_active:1}]}),
  post_purchase:async payload=>{window.__purchases.push(payload);return {ok:true,document_id:77}},
  get_purchase_history:async()=>({ok:true,items:window.__purchases.map(p=>({document_number:p.document_number,document_date:p.document_date,supplier_name:'تأمین‌کننده آزمون',total_minor:p.lines.reduce((sum,line)=>sum+line.unit_cost_minor*line.quantity_micros/1000000,0)}))})
 }};
});
await purchasePage.route(/^https?:/,route=>route.abort());
await purchasePage.goto('file://'+path.join(root,'screens','purchasing','PurchasingAndSuppliers.html'),{waitUntil:'domcontentloaded'});
await purchasePage.locator('#vr-purchase-variant').waitFor({state:'visible'});
await purchasePage.locator('#vr-purchase-supplier').selectOption('2');
await purchasePage.locator('#vr-purchase-variant').selectOption('8');
await purchasePage.locator('input[placeholder="قیمت خرید واحد (تومان)"]').fill('9000');
await purchasePage.getByRole('button',{name:'افزودن کالا'}).click();
await purchasePage.locator('#vr-purchase-submit').click();
await purchasePage.waitForFunction(()=>window.__purchases?.length===1);
const purchasePayload=await purchasePage.evaluate(()=>window.__purchases[0]);
if(purchasePayload.supplier_id!==2||purchasePayload.lines[0].variant_id!==8)throw new Error('Purchase form did not submit the selected supplier and product');
const purchaseSubnav=purchasePage.locator('[data-tab-target="tab-purchase-list"]').first();
const purchaseNavGroup=purchaseSubnav.locator('xpath=ancestor::*[contains(concat(" ",normalize-space(@class)," ")," nav-group ")][1]');
if(!(await purchaseSubnav.isVisible()))await purchaseNavGroup.locator(':scope > button').first().click();
await purchaseSubnav.click();
if(!(await purchasePage.locator('#tab-purchase-list').textContent()).includes(purchasePayload.document_number))throw new Error('Purchase history did not display the newly saved document');
await purchasePage.close();


const salesPage=await browser.newPage({viewport:{width:1440,height:960}});
await salesPage.addInitScript(()=>{
 window.__sales=[];
 window.pywebview={api:{
  get_variants:async()=>({ok:true,items:[{variant_id:8,product_id:1,product_name:'کالای آزمایشی',variant_title:'آبی',variant_code:'VRG-SKU-00000008',sale_price_minor:120000,purchase_price_minor:90000,average_unit_cost_minor:100000,quantity_micros:5000000}]}),
  get_customers:async()=>({ok:true,items:[]}),
  get_accounts:async()=>({ok:true,items:[{id:1,account_name:'صندوق اصلی',balance_minor:0,is_active:true}]}),
  get_app_settings:async()=>({ok:true,settings:{target_profit_markup_percent:'20'}}),
  create_party:async payload=>({ok:true,party_id:99}),
  get_variant_by_barcode:async code=>({ok:true,item:{variant_id:8,barcode:code}}),
  post_sale:async payload=>{window.__sales.push(payload);return {ok:true,document_id:88}}
 }};
});
await salesPage.route(/^https?:/,route=>route.abort());
await salesPage.goto('file://'+path.join(root,'screens','new-sale','NewSaleAndBarcode.html'),{waitUntil:'domcontentloaded'});
const saleBarcode=salesPage.locator('input[aria-label="بارکد کالا"]');
await saleBarcode.waitFor({state:'visible'});
await salesPage.getByRole('button',{name:/مشتری جدید/}).click();
await salesPage.locator('input[placeholder="نام مشتری"]').fill('مشتری سریع');
await salesPage.locator('input[placeholder="شماره تماس (اختیاری)"]').fill('09120000000');
await salesPage.getByRole('button',{name:'ثبت مشتری'}).click();
if(await salesPage.locator('#vr-sale-customer').inputValue()!=='99')throw new Error('Quick-add customer did not select the newly created customer');
if(!(await saleBarcode.evaluate(node=>document.activeElement===node)))throw new Error('Sales barcode input is not focused on page load');
await saleBarcode.fill('VRG-BC-00000008');
await saleBarcode.press('Enter');
await salesPage.locator('#confirm-modal:not([hidden])').waitFor({state:'visible'});
if((await salesPage.locator('#confirm-product-name').textContent())!=='کالای آزمایشی')throw new Error('Barcode scan did not identify the matching product');
await salesPage.locator('#submit-confirm-btn').click();
if(await salesPage.locator('#confirm-modal').isVisible())throw new Error('Product confirmation did not close after adding the line');
if(await salesPage.locator('main tbody tr').count()!==1)throw new Error('Scanned product was not added to the sales invoice');
if(await salesPage.evaluate(()=>window.__sales.length)!==0)throw new Error('Sale was registered before the final sale confirmation');
await salesPage.getByRole('button',{name:/تأیید و ثبت فروش/}).click();
await salesPage.waitForFunction(()=>window.__sales?.length===1);
if((await salesPage.evaluate(()=>window.__sales[0].lines[0].variant_id))!==8)throw new Error('Final sale confirmation did not submit the scanned product');
await salesPage.close();


const historyPage=await browser.newPage({viewport:{width:1440,height:960}});
await historyPage.addInitScript(()=>{
 window.pywebview={api:{
  get_sales_history:async()=>({ok:true,items:[{id:7,document_number:'SAL-TEST-7',document_date:'2026-12-28',customer_name:'مشتری واقعی',total_minor:250000}]}),
  get_sales_return_history:async()=>({ok:true,items:[]}),
  get_sales_returnable_lines:async id=>({ok:true,items:[{sales_line_id:70,variant_id:8,product_name:'کالای ثبت‌شده',variant_title:'آبی',quantity_micros:1000000,line_total_minor:250000,available_quantity_micros:1000000}]}),
  post_sales_return:async()=>({ok:true,return_id:1})
 }};
});
await historyPage.route(/^https?:/,route=>route.abort());
await historyPage.goto('file://'+path.join(root,'screens','sales-history','SalesInvoicesAndReturns.html'),{waitUntil:'domcontentloaded'});
await historyPage.locator('#tab-invoices tbody tr').first().waitFor({state:'visible'});
if(await historyPage.locator('#tab-invoices tbody tr').count()!==1)throw new Error('Real sales history was not rendered');
await historyPage.getByRole('button',{name:'جزئیات',exact:true}).click();
await historyPage.getByText('کالای ثبت‌شده').waitFor({state:'visible'});
await historyPage.getByRole('button',{name:'ثبت مرجوعی این فاکتور'}).click();
if(await historyPage.locator('#tab-returns').isHidden())throw new Error('Return tab did not open from the selected invoice');
if(await historyPage.locator('#tab-returns select').first().inputValue()!=='7')throw new Error('Selected invoice was not carried into the return form');
await historyPage.close();


const reportsPage=await browser.newPage({viewport:{width:1440,height:960}});
await reportsPage.addInitScript(()=>{
 window.__printReport=false;window.print=()=>{window.__printReport=true};
 window.pywebview={api:{
  get_reports:async()=>({ok:true,sales:{gross_sales_minor:100000,refund_minor:0,net_sales_minor:100000,document_count:1,units_sold_micros:1000000,units_returned_micros:0},financial:{net_revenue_minor:100000,cogs_minor:60000,expenses_minor:10000,purchase_return_variance_minor:0,inventory_loss_minor:0,inventory_gain_minor:0,net_profit_minor:30000,inventory_value_minor:40000},purchases:{},top_products:[{product_name:'کالا',variant_title:'اصلی',quantity_sold_micros:1000000,sales_minor:100000,cogs_minor:60000}]}),
  get_inventory_report:async()=>({ok:true,summary:{variant_count:1,quantity_micros:1000000,inventory_value_minor:40000},items:[{product_name:'کالا',variant_title:'اصلی',quantity_micros:1000000,average_cost_minor:60000,inventory_value_minor:40000}]}),
  get_expense_history:async()=>({ok:true,items:[]}),
  get_party_balances:async()=>({ok:true,items:[]})
 }};
});
await reportsPage.route(/^https?:/,route=>route.abort());
await reportsPage.goto('file://'+path.join(root,'screens','reports','ReportsAndAnalytics.html'),{waitUntil:'domcontentloaded'});
await reportsPage.getByRole('button',{name:/چاپ \/ پی‌دی‌اف/}).click();
if(!(await reportsPage.evaluate(()=>window.__printReport)))throw new Error('Report print/PDF action is not connected');
if(await reportsPage.getByRole('button',{name:/خروجی اکسل/}).isVisible())throw new Error('Unsupported Excel export is still presented as an available action');
await reportsPage.close();


const settingsPage=await browser.newPage({viewport:{width:1440,height:960}});
await settingsPage.addInitScript(()=>{
 window.__savedSettings=[];
 window.pywebview={api:{
  get_business_profile:async()=>({ok:true,profile:{business_name:'فروشگاه آزمون'}}),
  get_app_settings:async()=>({ok:true,settings:{theme_mode:'light',font_scale:'medium',display_unit:'toman'}}),
  save_business_profile:async payload=>({ok:true,profile:payload}),
  save_app_setting:async(key,value)=>{window.__savedSettings.push({key,value});return {ok:true}},
  get_backup_history:async()=>({ok:true,items:[]}),
  create_database_backup:async()=>({ok:true,path:'backup.sqlite3'}),
  select_restore_backup_file:async()=>({ok:true,cancelled:true}),
  restore_database_backup:async()=>({ok:true,safety_backup_path:'safety.sqlite3'})
 }};
});
await settingsPage.route(/^https?:/,route=>route.abort());
await settingsPage.goto('file://'+path.join(root,'screens','settings-backup','SettingsAndBackup.html'),{waitUntil:'domcontentloaded'});
await settingsPage.getByRole('button',{name:/پوسته تیره/}).click();
if(!(await settingsPage.locator('html').evaluate(node=>node.classList.contains('dark'))))throw new Error('Dark theme button did not apply dark mode');
await settingsPage.getByRole('button',{name:'بزرگ'}).click();
await settingsPage.waitForFunction(()=>document.documentElement.dataset.fontScale==='large');
const rootFont=await settingsPage.locator('html').evaluate(node=>getComputedStyle(node).fontSize);
if(rootFont!=='18px')throw new Error('Global font size was not applied immediately: '+rootFont);
if(await settingsPage.getByRole('button',{name:/اعمال اندازه قلم/}).isVisible())throw new Error('Font size still requires a separate apply action');
await settingsPage.locator('#profile-settings input').fill('نام نمایشی تازه');
await settingsPage.getByRole('button',{name:'ذخیره نام نمایشی'}).click();
await settingsPage.locator('#currency select').selectOption('rial');
await settingsPage.getByRole('button',{name:'ذخیره واحد پول'}).click();
await settingsPage.waitForFunction(()=>document.documentElement.dataset.currencyUnit==='rial');
const rialDisplay=await settingsPage.evaluate(()=>window.VeragMoney.formatMinor(123450));
if(!rialDisplay.includes('۱۲۳٬۴۵۰')||!rialDisplay.includes('ریال'))throw new Error('Rial display unit is not reflected in money formatting: '+rialDisplay);
await settingsPage.locator('#currency select').selectOption('toman');
await settingsPage.getByRole('button',{name:'ذخیره واحد پول'}).click();
await settingsPage.waitForFunction(()=>document.documentElement.dataset.currencyUnit==='toman');
const savedSettings=await settingsPage.evaluate(()=>window.__savedSettings);
if(!savedSettings.some(x=>x.key==='theme_mode'&&x.value==='dark')||!savedSettings.some(x=>x.key==='font_scale'&&x.value==='large'))throw new Error('Theme and font-size preferences were not persisted');
if(!(await settingsPage.locator('#profile-settings [role="status"]').textContent()).includes('ذخیره شد'))throw new Error('Business display name was not saved');
await settingsPage.close();


const setupPage=await browser.newPage({viewport:{width:1440,height:960}});
const setupCalls=[];
await setupPage.exposeFunction('__recordSetupCall',(name,payload)=>setupCalls.push({name,payload}));
await setupPage.addInitScript(()=>{window.pywebview={api:{
 save_business_profile:async payload=>{await window.__recordSetupCall('profile',payload);return {ok:true}},
 save_app_setting:async (key,value)=>{await window.__recordSetupCall('setting',{key,value});return {ok:true}}
}}});
await setupPage.goto('file://'+path.join(root,'screens','onboarding-setup','FirstLaunchSetup.html'),{waitUntil:'domcontentloaded'});
await setupPage.locator('#business-name-input').fill('فروشگاه آزمون');
await setupPage.locator('.family-btn[data-family="grocery"]').click();
const groceryOptions=await setupPage.locator('.occ-item:visible').allTextContents();
if(groceryOptions.length!==1||!groceryOptions[0].includes('سوپرمارکت'))throw new Error('Grocery family did not filter the available occupations');
await setupPage.locator('.family-btn[data-family="services"]').click();
const serviceOptions=await setupPage.locator('.occ-item:visible').allTextContents();
if(serviceOptions.length!==1||!serviceOptions[0].includes('موبایل'))throw new Error('Services family did not filter the available occupations');
await setupPage.locator('.family-btn[data-family="retail-clothing"]').click();
await setupPage.locator('.occ-item:visible').first().click();
if(await setupPage.locator('#verag-demo-toast').count())throw new Error('Onboarding still exposes the demo-only control message');
await setupPage.locator('#finish-setup-btn').click();
await setupPage.waitForURL(/Dashboard\.html$/,{timeout:5000});
if(!setupCalls.some(c=>c.name==='profile'&&c.payload.business_name==='فروشگاه آزمون'))throw new Error('Onboarding did not persist the business profile');
if(!setupCalls.some(c=>c.name==='setting'&&c.payload.key==='display_unit'&&c.payload.value==='toman'))throw new Error('Onboarding did not persist the display unit');
if(!setupCalls.some(c=>c.name==='setting'&&c.payload.key==='business_occupation'))throw new Error('Onboarding did not persist the selected business occupation');
await setupPage.close();



const entryPage=await browser.newPage();
await entryPage.goto('file://'+path.join(root,'index.html'),{waitUntil:'domcontentloaded'});
await entryPage.waitForURL(url=>url.toString().includes('/screens/dashboard/Dashboard.html'),{timeout:5000});
if(!entryPage.url().endsWith('/screens/dashboard/Dashboard.html'))throw new Error('Desktop entry page did not reach the dashboard');
await entryPage.close();

await browser.close();fs.mkdirSync(path.join(root,'test-results'),{recursive:true});fs.writeFileSync(path.join(root,'test-results','uiux-smoke.json'),JSON.stringify(results,null,2));const failed=results.filter(r=>r.horizontalOverflow||r.brokenLocalLinks.length||r.jsErrors.length||r.dir!=='rtl'||r.lang!=='fa'||!r.localCssLoaded||r.mobileNavigation==='failed'||r.sidebarCollapse==='failed'||!r.blankClickResponsive||r.demoControl==='failed');console.log(JSON.stringify({tested:results.length,failed:failed.length,failures:failed},null,2));if(failed.length)process.exit(1);
