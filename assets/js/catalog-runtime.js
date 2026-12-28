// Barcode label artwork is generated locally by DesktopApi; the UI only previews, downloads and prints it.
(()=> {
 const tabs=['tab-products','tab-categories','tab-variants','tab-barcodes','tab-warehouses','tab-movements'].map(id=>document.getElementById(id));
 if(!tabs.some(Boolean))return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>new Intl.NumberFormat('fa-IR').format(Math.round((n||0)/10))+' تومان';
 const rial=n=>Math.round(Number(n||0)*10);
 const quantity=n=>new Intl.NumberFormat('fa-IR',{maximumFractionDigits:3}).format((n||0)/1000000);
 const makeField=(label,control)=>{const l=el('label','flex flex-col gap-1 min-w-0');l.append(el('span','text-sm',label),control);return l};
 const input=(placeholder,type='text')=>{const x=el('input','w-full min-w-0 rounded border px-3 py-2');x.placeholder=placeholder;x.type=type;return x};
 const select=()=>el('select','w-full min-w-0 rounded border px-3 py-2');
 const button=(label)=>{const x=el('button','rounded bg-light-primary text-light-on-primary px-4 py-2',label);x.type='button';return x};
 const panel=title=>{const p=el('div','w-full min-w-0 rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');p.appendChild(el('h2','font-headline text-headline-sm',title));return p};
 const statusNode=()=>{const x=el('p','text-sm');x.setAttribute('role','status');return x};
 const productTab=document.getElementById('tab-products'),categoryTab=document.getElementById('tab-categories'),variantTab=document.getElementById('tab-variants'),barcodeTab=document.getElementById('tab-barcodes'),warehouseTab=document.getElementById('tab-warehouses'),movementTab=document.getElementById('tab-movements');
 const pPanel=panel('ثبت و مدیریت کالا و تنوع‌ها');
 const pGrid=el('div','grid grid-cols-1 md:grid-cols-3 gap-3');
 const pName=input('نام کالا'),pSku=input('کد کالا / SKU'),pCategory=select(),pDesc=input('توضیحات'),vTitle=input('عنوان تنوع، مانند آبی / سایز ۳۲'),vCode=input('کد تنوع'),vColor=input('رنگ'),vSize=input('سایز'),pBuy=input('قیمت خرید (تومان)','number'),pSell=input('قیمت فروش (تومان)','number'),pBarcode=input('بارکد (اختیاری)'),pSym=select();
 pBuy.min='0';pSell.min='0';pSym.append(...[['EAN13','EAN-13'],['EAN8','EAN-8'],['UPCA','UPC-A'],['CODE128','Code 128'],['QR','QR']].map(([v,t])=>{const o=el('option','',t);o.value=v;return o}));
 [[pName,'نام کالا'],[pSku,'کد کالا'],[pCategory,'دسته‌بندی'],[pDesc,'توضیحات'],[vTitle,'عنوان تنوع'],[vCode,'کد تنوع'],[vColor,'رنگ'],[vSize,'سایز'],[pBuy,'قیمت خرید'],[pSell,'قیمت فروش'],[pBarcode,'بارکد'],[pSym,'نوع بارکد']].forEach(([x,t])=>pGrid.appendChild(makeField(t,x)));
 pPanel.appendChild(pGrid);const pStatus=statusNode();pPanel.appendChild(pStatus);const pSave=button('ثبت کالا و اولین تنوع'),pCancel=button('انصراف از ویرایش');pCancel.className='rounded border px-4 py-2';pCancel.hidden=true;const pActions=el('div','flex flex-wrap gap-2');pActions.append(pSave,pCancel);pPanel.appendChild(pActions);
 const pList=el('div','flex flex-col gap-2');pPanel.appendChild(el('h3','font-title text-title-md','فهرست کالاها و تنوع‌ها'));pPanel.appendChild(pList);if(productTab)productTab.replaceChildren(pPanel);
 const cPanel=panel('مدیریت دسته‌بندی کالاها');const cName=input('نام دسته‌بندی'),cParent=select();const cSave=button('افزودن دسته‌بندی'),cStatus=statusNode(),cList=el('div','flex flex-col gap-2');cPanel.append(makeField('نام دسته‌بندی',cName),makeField('دسته‌بندی والد',cParent),cSave,cStatus,el('h3','font-title text-title-md','دسته‌بندی‌های ثبت‌شده'),cList);if(categoryTab)categoryTab.replaceChildren(cPanel);
 const vPanel=panel('افزودن تنوع به کالای موجود');const vProduct=select(),vTitle2=input('عنوان تنوع'),vCode2=input('کد تنوع'),vColor2=input('رنگ'),vSize2=input('سایز'),vBuy=input('قیمت خرید (تومان)','number'),vSell=input('قیمت فروش (تومان)','number'),vSave=button('ثبت تنوع'),vStatus=statusNode(),vList=el('div','flex flex-col gap-2');vBuy.min='0';vSell.min='0';[[vProduct,'کالا'],[vTitle2,'عنوان تنوع'],[vCode2,'کد تنوع'],[vColor2,'رنگ'],[vSize2,'سایز'],[vBuy,'قیمت خرید'],[vSell,'قیمت فروش']].forEach(([x,t])=>vPanel.appendChild(makeField(t,x)));vPanel.append(vSave,vStatus,el('h3','font-title text-title-md','تنوع‌های موجود'),vList);if(variantTab)variantTab.replaceChildren(vPanel);
 const bPanel=panel('مدیریت بارکد تنوع‌ها');const bVariant=select(),bCode=input('شماره بارکد'),bSym=select(),bSave=button('ثبت بارکد'),bStatus=statusNode(),bPrint=button('چاپ گروهی بارکدهای انتخاب‌شده'),bList=el('div','flex flex-col gap-2');bPrint.disabled=true;const selectedBarcodeVariantIds=new Set();[['EAN13','EAN-13'],['EAN8','EAN-8'],['UPCA','UPC-A'],['CODE128','Code 128'],['QR','QR']].forEach(([v,t])=>{const o=el('option','',t);o.value=v;bSym.appendChild(o)});[[bVariant,'کالا و تنوع'],[bCode,'بارکد'],[bSym,'نوع بارکد']].forEach(([x,t])=>bPanel.appendChild(makeField(t,x)));bPanel.append(bSave,bStatus,bPrint,el('h3','font-title text-title-md','بارکدهای فعال — برای چاپ گروهی انتخاب کنید'),bList);if(barcodeTab)barcodeTab.replaceChildren(bPanel);
 const mPanel=panel('اصلاح موجودی و گردش انبار');const mVariant=select(),mDirection=select(),mQty=input('تعداد','number'),mCost=input('بهای واحد برای افزایش موجودی (تومان، اختیاری)','number'),mReason=input('دلیل اصلاح موجودی'),mDate=input('تاریخ','date'),mSave=button('ثبت اصلاح موجودی'),mStatus=statusNode(),mSummary=el('p','text-sm text-light-on-surface-variant'),mList=el('div','flex flex-col gap-2');[['increase','افزایش موجودی'],['decrease','کاهش موجودی']].forEach(([v,t])=>{const o=el('option','',t);o.value=v;mDirection.appendChild(o)});mQty.min='0.001';mQty.step='0.001';mCost.min='0';mDate.value=new Date().toISOString().slice(0,10);[[mVariant,'کالا و تنوع'],[mDirection,'نوع اصلاح'],[mQty,'تعداد'],[mCost,'بهای واحد (فقط افزایش)'],[mReason,'دلیل اصلاح'],[mDate,'تاریخ']].forEach(([x,t])=>mPanel.appendChild(makeField(t,x)));mPanel.append(mSave,mStatus,mSummary,el('h3','font-title text-title-md','گردش‌های اخیر موجودی'),mList);if(movementTab)movementTab.replaceChildren(mPanel);
 if(warehouseTab){const wPanel=panel('انبارها');wPanel.appendChild(el('p','text-sm text-light-on-surface-variant','در این نسخه، موجودی به‌صورت یکپارچه در انبار اصلی ثبت می‌شود. تفکیک چند انبار هنوز در مدل داده فعال نشده است.'));warehouseTab.replaceChildren(wPanel)}
 const oldAdd=document.getElementById('open-add-product-btn');if(oldAdd){const b=oldAdd.cloneNode(true);oldAdd.replaceWith(b);b.onclick=()=>{document.querySelector('[data-tab-target="tab-products"]')?.click();pName.focus()}};
 const oldAdjust=document.getElementById('open-adjust-btn');if(oldAdjust){const b=oldAdjust.cloneNode(true);oldAdjust.replaceWith(b);b.onclick=()=>{document.querySelector('[data-tab-target="tab-movements"]')?.click();mQty.focus()}};
 const oldBarcode=document.getElementById('open-barcode-print-btn');if(oldBarcode){const b=oldBarcode.cloneNode(true);oldBarcode.replaceWith(b);b.onclick=()=>{document.querySelector('[data-tab-target="tab-barcodes"]')?.click();bCode.focus();b.textContent='مدیریت بارکد'}};
 ['product-modal','barcode-modal'].forEach(id=>{const x=document.getElementById(id);if(x)x.hidden=true});
 let api,products=[],categories=[],variants=[],editingProduct=null;
 const clearProductForm=()=>{editingProduct=null;[pName,pSku,pDesc,vTitle,vCode,vColor,vSize,pBuy,pSell,pBarcode].forEach(x=>x.value='');pCategory.value='';pSave.textContent='ثبت کالا و اولین تنوع';pCancel.hidden=true;pPanel.querySelector('h2').textContent='ثبت و مدیریت کالا و تنوع‌ها';};
 const fillSelect=(target,items,placeholder,labelFn,idFn)=>{target.replaceChildren();target.appendChild(el('option','',placeholder));items.forEach(x=>{const o=el('option','',labelFn(x));o.value=idFn(x);target.appendChild(o)})};
 const barcodeModal=document.getElementById('barcode-modal'),barcodePreview=document.getElementById('barcode-preview-list'),barcodeModalTitle=document.getElementById('barcode-modal-title'),barcodeModalStatus=document.getElementById('barcode-modal-status');
 let firstBarcodeDownload=null;
 const downloadData=(href,name)=>{const a=el('a');a.href=href;a.download=name;document.body.appendChild(a);a.click();a.remove()};
 const closeBarcode=document.getElementById('close-barcode-modal');if(closeBarcode){const fresh=closeBarcode.cloneNode(true);closeBarcode.replaceWith(fresh);fresh.onclick=()=>{barcodeModal.hidden=true}};
 const printBarcode=document.getElementById('print-barcode-btn');if(printBarcode){const fresh=printBarcode.cloneNode(true);printBarcode.replaceWith(fresh);fresh.onclick=()=>{if(!barcodePreview.querySelector('.barcode-print-label')){barcodeModalStatus.textContent='برچسب قابل چاپی وجود ندارد.';return}window.print()}};
 const downloadBarcode=document.getElementById('download-barcode-btn');if(downloadBarcode){const fresh=downloadBarcode.cloneNode(true);downloadBarcode.replaceWith(fresh);fresh.onclick=()=>{if(firstBarcodeDownload)firstBarcodeDownload();else barcodeModalStatus.textContent='بارکدی برای دانلود وجود ندارد.'}};
 const openBarcodeLabels=async variantIds=>{try{const results=await Promise.all(variantIds.map(id=>api.get_variant_barcodes(id)));barcodePreview.replaceChildren();firstBarcodeDownload=null;const valid=results.filter(x=>x.ok);if(valid.length!==results.length)throw Error(results.find(x=>!x.ok)?.error||'دریافت بارکد ناموفق بود');barcodeModalTitle.textContent=valid.length===1?'برچسب بارکد — '+valid[0].variant.product_name+' / '+valid[0].variant.variant_title:'چاپ گروهی برچسب بارکد ('+valid.length+' تنوع)';barcodeModalStatus.textContent='اندازه هر برچسب ۵۰ × ۳۰ میلی‌متر است؛ مقیاس و حاشیه را در پنجره چاپ بررسی کنید.';for(const result of valid){const variant=result.variant;for(const item of result.items){if(!item.image_data_uri){barcodePreview.appendChild(el('p','text-xs text-light-error',variant.product_name+' — '+item.barcode+' — '+(item.render_error||'تصویر بارکد قابل تولید نیست')));continue}const label=el('div','barcode-print-label w-full max-w-sm border border-light-outline-variant rounded bg-white text-slate-900 p-3 flex flex-col items-center gap-1');label.appendChild(el('div','text-xs font-semibold text-center',variant.product_name+' — '+variant.variant_title));const image=el('img','w-full max-h-24 object-contain');image.alt='بارکد '+item.barcode;image.src=item.image_data_uri;label.appendChild(image);const extension=item.symbology==='QR'?'png':'svg';const downloadAction=()=>downloadData(image.src,'verag-'+variant.variant_id+'-'+item.barcode+'.'+extension);label.appendChild(el('div','text-[11px] font-mono text-center break-all',item.barcode));label.appendChild(el('div','text-[11px] text-center',money(variant.sale_price_minor)));const download=button('دانلود این برچسب');download.className='barcode-modal-actions mt-1 rounded border px-3 py-1 text-xs';download.onclick=downloadAction;label.appendChild(download);barcodePreview.appendChild(label);if(!firstBarcodeDownload)firstBarcodeDownload=downloadAction}}}catch(error){barcodePreview.replaceChildren();barcodeModalStatus.textContent=error.message||'نمایش بارکد ناموفق بود'}};
 const openBarcodeLabel=variantId=>openBarcodeLabels([variantId]);
 const renderProducts=()=>{pList.replaceChildren();if(!products.length){pList.appendChild(el('p','text-sm text-light-on-surface-variant','هنوز کالایی ثبت نشده است.'));return}products.forEach(x=>{const row=el('div','rounded border p-3 flex flex-wrap items-center justify-between gap-3');const text=x.product_name+(x.variant_title?' — '+x.variant_title:'')+' | کد: '+(x.variant_code||'—')+' | SKU: '+(x.sku||'—')+' | موجودی: '+quantity(x.quantity_micros)+' | خرید: '+money(x.purchase_price_minor)+' | فروش: '+money(x.sale_price_minor);row.appendChild(el('span','text-sm flex-1',text));const active=el('span','text-xs',x.product_active&&x.variant_active?'فعال':'غیرفعال');row.appendChild(active);if(x.variant_id){const editButton=button('');editButton.className='p-1.5 rounded text-light-on-surface-variant hover:bg-light-surface-container-low';editButton.title='ویرایش کالا و تنوع';editButton.setAttribute('aria-label','ویرایش کالا '+x.product_name+' '+(x.variant_title||''));editButton.appendChild(el('span','material-symbols-outlined text-lg','edit'));editButton.onclick=()=>{let attrs={};try{attrs=JSON.parse(x.attributes_json||'{}')}catch{}editingProduct={product_id:x.product_id,variant_id:x.variant_id};pStatus.textContent='';pName.value=x.product_name||'';pSku.value=x.sku||'';pCategory.value=x.category_id?String(x.category_id):'';pDesc.value=x.description||'';vTitle.value=x.variant_title||'';vCode.value=x.variant_code||'';vColor.value=attrs.color||'';vSize.value=attrs.size||'';pBuy.value=String(Math.round((x.purchase_price_minor||0)/10));pSell.value=String(Math.round((x.sale_price_minor||0)/10));pBarcode.value='';pSave.textContent='ذخیره تغییرات کالا و تنوع';pCancel.hidden=false;pPanel.querySelector('h2').textContent='ویرایش کالا و تنوع';document.querySelector('[data-tab-target="tab-products"]')?.click();pName.focus()};row.appendChild(editButton);const barcodeButton=button('');barcodeButton.className='p-1.5 rounded text-light-primary hover:bg-light-surface-container-low';barcodeButton.title='نمایش، دانلود و چاپ بارکد';barcodeButton.setAttribute('aria-label','نمایش بارکد '+x.product_name+' '+(x.variant_title||''));barcodeButton.appendChild(el('span','material-symbols-outlined text-lg','barcode'));barcodeButton.onclick=async()=>{barcodeModal.hidden=false;barcodeModalStatus.textContent='در حال آماده‌سازی برچسب…';await openBarcodeLabel(x.variant_id)};row.appendChild(barcodeButton)}pList.appendChild(row)})};
 const renderCategories=()=>{cList.replaceChildren();if(!categories.length){cList.appendChild(el('p','text-sm text-light-on-surface-variant','دسته‌بندی ثبت نشده است.'));return}categories.forEach(x=>cList.appendChild(el('div','rounded border p-2 text-sm',x.name+(x.parent_name?' — زیرمجموعه '+x.parent_name:''))))};
 const renderVariants=()=>{vList.replaceChildren();variants.forEach(x=>vList.appendChild(el('div','rounded border p-2 text-sm',x.product_name+' — '+x.variant_title+' | '+money(x.purchase_price_minor)+' / '+money(x.sale_price_minor)+' | موجودی '+quantity(x.quantity_micros))))};
 const renderBarcodes=()=>{bList.replaceChildren();const active=products.filter(x=>x.variant_id&&x.barcodes);for(const id of [...selectedBarcodeVariantIds])if(!active.some(x=>x.variant_id===id))selectedBarcodeVariantIds.delete(id);active.forEach(x=>{const row=el('label','rounded border p-2 text-sm flex items-center gap-2 cursor-pointer');const check=el('input','w-4 h-4');check.type='checkbox';check.checked=selectedBarcodeVariantIds.has(x.variant_id);check.onchange=()=>{if(check.checked)selectedBarcodeVariantIds.add(x.variant_id);else selectedBarcodeVariantIds.delete(x.variant_id);bPrint.disabled=selectedBarcodeVariantIds.size===0};row.append(check,el('span','flex-1',x.product_name+' — '+x.variant_title+' | '+x.barcodes));bList.appendChild(row)});bPrint.disabled=selectedBarcodeVariantIds.size===0};
 const renderMovements=items=>{mList.replaceChildren();if(!items.length){mList.appendChild(el('p','text-sm text-light-on-surface-variant','گردشی ثبت نشده است.'));return}items.forEach(x=>{const sign=x.quantity_delta_micros>0?'+':'';const row=el('div','rounded border p-2 text-sm',x.product_name+' — '+x.variant_title+' | '+sign+quantity(x.quantity_delta_micros)+' | '+x.movement_type+' | '+x.occurred_at.slice(0,10)+(x.adjustment_reason?' | '+x.adjustment_reason:''));mList.appendChild(row)})};
 const ensureApi=async()=>api||(api=await apiReady());
 const refresh=async()=>{
  const bridge=await ensureApi();
  const call=method=>Promise.resolve().then(()=>bridge[method]()).catch(error=>({ok:false,error:error.message||String(error)}));
  const [p,c,v,m,s]=await Promise.all(['get_products','get_categories','get_variants','get_stock_movements','get_inventory_summary'].map(call));
  const errors=[];
  if(p.ok)products=Array.isArray(p.items)?p.items:[];else errors.push('کالاها: '+(p.error||'خطای دریافت'));
  if(c.ok)categories=Array.isArray(c.items)?c.items:[];else errors.push('دسته‌بندی‌ها: '+(c.error||'خطای دریافت'));
  if(v.ok)variants=Array.isArray(v.items)?v.items:[];else errors.push('تنوع‌ها: '+(v.error||'خطای دریافت'));
  renderProducts();renderCategories();renderVariants();renderBarcodes();renderMovements(m.ok&&Array.isArray(m.items)?m.items:[]);
  fillSelect(pCategory,categories,'بدون دسته‌بندی',x=>x.name,x=>x.id);
  fillSelect(cParent,categories,'بدون والد',x=>x.name,x=>x.id);
  fillSelect(vProduct,products.filter(x=>x.product_id).filter((x,i,a)=>a.findIndex(y=>y.product_id===x.product_id)===i),'انتخاب کالا',x=>x.product_name,x=>x.product_id);
  fillSelect(bVariant,variants,'انتخاب تنوع',x=>x.product_name+' — '+x.variant_title,x=>x.variant_id);
  fillSelect(mVariant,variants,'انتخاب تنوع',x=>x.product_name+' — '+x.variant_title,x=>x.variant_id);
  if(s.ok&&s.summary)mSummary.textContent='تعداد تنوع‌های دارای ارزش‌گذاری: '+s.summary.variant_count+' | تعداد موجودی: '+quantity(s.summary.quantity_micros)+' | ارزش موجودی: '+money(s.summary.inventory_value_minor);
  else if(!s.ok)errors.push('خلاصه موجودی: '+(s.error||'خطای دریافت'));
  if(!m.ok)errors.push('گردش موجودی: '+(m.error||'خطای دریافت'));
  if(errors.length&&!pStatus.classList.contains('text-success')){pStatus.textContent='بخشی از اطلاعات بارگذاری نشد؛ عملیات ثبت همچنان فعال است. '+errors.join(' | ');pStatus.className='text-sm text-light-error'}
  return {ok:errors.length===0,errors};
 };
 const runAction=async(button,status,action)=>{
  button.disabled=true;
  try{await action()}
  catch(error){status.textContent=error?.message||'عملیات انجام نشد';status.className='text-sm text-light-error'}
  finally{button.disabled=false}
 };
 const bindActions=()=>{
  pCancel.onclick=()=>{clearProductForm();pStatus.textContent=''};
  pSave.onclick=()=>runAction(pSave,pStatus,async()=>{
   if(!pName.value.trim()||!vTitle.value.trim()){pStatus.textContent='نام کالا و عنوان اولین تنوع الزامی است.';return}
   const bridge=await ensureApi(),attrs={};
   if(vColor.value.trim())attrs.color=vColor.value.trim();
   if(vSize.value.trim())attrs.size=vSize.value.trim();
   let variantId=editingProduct?.variant_id||null,productId=editingProduct?.product_id||null,issuedBarcode='';
   if(editingProduct){
    const productResult=await bridge.update_product({product_id:productId,name:pName.value.trim(),sku:pSku.value.trim()||null,category_id:pCategory.value?Number(pCategory.value):null,description:pDesc.value,is_active:true});
    if(!productResult?.ok)throw Error(productResult?.error||'ویرایش اطلاعات کالا ناموفق بود');
    const variantResult=await bridge.update_variant({variant_id:variantId,title:vTitle.value.trim(),variant_code:vCode.value.trim()||null,attributes:attrs,purchase_price_minor:rial(pBuy.value),sale_price_minor:rial(pSell.value),is_active:true});
    if(!variantResult?.ok)throw Error(variantResult?.error||'ویرایش تنوع کالا ناموفق بود');
    pStatus.textContent='اطلاعات کالا و تنوع با موفقیت به‌روزرسانی شد.';pStatus.className='text-sm text-success';clearProductForm();await refresh();return;
   }
   const r=await bridge.create_product({name:pName.value.trim(),sku:pSku.value.trim()||null,category_id:pCategory.value?Number(pCategory.value):null,description:pDesc.value,variant_title:vTitle.value.trim(),variant_code:vCode.value.trim()||null,attributes:attrs,purchase_price_minor:rial(pBuy.value),sale_price_minor:rial(pSell.value),barcode:pBarcode.value.trim()||null,symbology:pSym.value});
   if(!r?.ok)throw Error(r?.error||'ثبت کالا ناموفق بود');
   variantId=r.variant_id;productId=r.product_id;
   const barcodeResult=await bridge.get_variant_barcodes(variantId);
   if(barcodeResult?.ok&&barcodeResult.items?.length)issuedBarcode=barcodeResult.items[0].barcode||'';
   pStatus.textContent='کالا و تنوع ثبت شد. '+(issuedBarcode?'بارکد صادرشده: '+issuedBarcode:'برای مشاهده بارکد از آیکون انتهای ردیف کالا استفاده کنید.');
   pStatus.className='text-sm text-success';clearProductForm();await refresh();
   if(issuedBarcode){barcodeModal.hidden=false;await openBarcodeLabel(variantId)}
  });
  cSave.onclick=()=>runAction(cSave,cStatus,async()=>{
   if(!cName.value.trim()){cStatus.textContent='نام دسته‌بندی را وارد کنید.';return}
   const r=await (await ensureApi()).create_product_category({name:cName.value.trim(),parent_id:cParent.value?Number(cParent.value):null});
   if(!r?.ok)throw Error(r?.error||'ثبت دسته‌بندی ناموفق بود');
   cStatus.textContent='دسته‌بندی ثبت شد.';cStatus.className='text-sm text-success';cName.value='';await refresh();
  });
  vSave.onclick=()=>runAction(vSave,vStatus,async()=>{
   if(!vProduct.value||!vTitle2.value.trim()){vStatus.textContent='کالا و عنوان تنوع را انتخاب کنید.';return}
   const attrs={};if(vColor2.value.trim())attrs.color=vColor2.value.trim();if(vSize2.value.trim())attrs.size=vSize2.value.trim();
   const r=await (await ensureApi()).create_variant({product_id:Number(vProduct.value),title:vTitle2.value.trim(),variant_code:vCode2.value.trim()||null,attributes:attrs,purchase_price_minor:rial(vBuy.value),sale_price_minor:rial(vSell.value)});
   if(!r?.ok)throw Error(r?.error||'ثبت تنوع ناموفق بود');
   vStatus.textContent='تنوع ثبت شد.';vStatus.className='text-sm text-success';[vTitle2,vCode2,vColor2,vSize2,vBuy,vSell].forEach(x=>x.value='');await refresh();
  });
  bSave.onclick=()=>runAction(bSave,bStatus,async()=>{
   if(!bVariant.value||!bCode.value.trim()){bStatus.textContent='تنوع و بارکد را وارد کنید.';return}
   const r=await (await ensureApi()).assign_barcode({variant_id:Number(bVariant.value),barcode:bCode.value.trim(),symbology:bSym.value});
   if(!r?.ok)throw Error(r?.error||'ثبت بارکد ناموفق بود');
   bStatus.textContent='بارکد '+bCode.value.trim()+' با موفقیت به تنوع انتخاب‌شده اختصاص یافت.';bStatus.className='text-sm text-success';bCode.value='';await refresh();
  });
  bPrint.onclick=()=>runAction(bPrint,bStatus,async()=>{
   const ids=[...selectedBarcodeVariantIds];if(!ids.length){bStatus.textContent='ابتدا دست‌کم یک تنوع را انتخاب کنید.';return}
   barcodeModal.hidden=false;barcodeModalStatus.textContent='در حال آماده‌سازی برچسب‌های انتخاب‌شده…';await openBarcodeLabels(ids);
  });
  mSave.onclick=()=>runAction(mSave,mStatus,async()=>{
   const q=Number(mQty.value),delta=Math.round(q*1000000)*(mDirection.value==='increase'?1:-1);
   if(!mVariant.value||!Number.isFinite(q)||q<=0||!mReason.value.trim()){mStatus.textContent='تنوع، تعداد و دلیل اصلاح را تکمیل کنید.';return}
   const cost=mDirection.value==='increase'&&mCost.value.trim()?rial(mCost.value):null;
   const r=await (await ensureApi()).post_inventory_adjustment({variant_id:Number(mVariant.value),quantity_delta_micros:delta,reason:mReason.value.trim(),occurred_on:mDate.value,unit_cost_minor:cost});
   if(!r?.ok)throw Error(r?.error||'ثبت اصلاح موجودی ناموفق بود');
   mStatus.textContent='اصلاح موجودی ثبت شد.';mStatus.className='text-sm text-success';mReason.value='';mQty.value='';mCost.value='';await refresh();
  });
 };
 const init=async()=>{
  bindActions();
  const today=new Date();mDate.value=[today.getFullYear(),String(today.getMonth()+1).padStart(2,'0'),String(today.getDate()).padStart(2,'0')].join('-');
  try{api=await apiReady();await refresh()}
  catch(error){pStatus.textContent='اتصال به هسته کالا و موجودی برقرار نشد: '+(error?.message||error);pStatus.className='text-sm text-light-error'}
 };
 init();
})();
