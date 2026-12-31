// Product catalog workflow: category > subcategory > product > sellable variants.
(()=> {
 const ids=['tab-products','tab-categories','tab-variants','tab-barcodes','tab-warehouses','tab-movements'];
 const tabs=Object.fromEntries(ids.map(id=>[id,document.getElementById(id)]));
 if(!tabs['tab-products'])return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true})});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x};
 const money=n=>window.VeragMoney.formatMinor(Number(n||0));
 const rial=n=>window.VeragMoney.toMinor(Number(n||0));
 const quantity=n=>new Intl.NumberFormat('fa-IR',{maximumFractionDigits:3}).format((Number(n)||0)/1000000);
 const field=(label,control)=>{const x=el('label','flex flex-col gap-1 min-w-0');x.append(el('span','text-sm',label),control);return x};
 const input=(placeholder,type='text')=>{const x=el('input','w-full min-w-0 rounded border px-3 py-2 bg-light-surface dark:bg-dark-surface');x.placeholder=placeholder;x.type=type;return x};
 const select=()=>el('select','w-full min-w-0 rounded border px-3 py-2 bg-light-surface dark:bg-dark-surface');
 const button=(label,secondary=false)=>{const x=el('button',secondary?'rounded border px-3 py-2':'rounded bg-light-primary text-light-on-primary px-3 py-2',label);x.type='button';return x};
 const panel=title=>{const x=el('section','w-full min-w-0 rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');x.append(el('h2','font-headline text-headline-sm',title));return x};
 const status=()=>{const x=el('p','text-sm');x.setAttribute('role','status');return x};
 const productTab=tabs['tab-products'],categoryTab=tabs['tab-categories'],movementTab=tabs['tab-movements'];
 if(tabs['tab-variants'])tabs['tab-variants'].hidden=true;
 if(tabs['tab-barcodes'])tabs['tab-barcodes'].hidden=true;
 let api,products=[],categories=[],variants=[],editing=null,axes=[],variantRows=[];
 const pPanel=panel('ثبت کالا و تنوع‌ها در یک مرحله');
 const pName=input('نام کالا'),pSku=input('کد کالا / SKU (اختیاری)'),pCategory=select(),pDesc=input('توضیحات (اختیاری)');
 const pGrid=el('div','grid grid-cols-1 md:grid-cols-2 gap-3');
 pGrid.append(field('نام کالا',pName),field('کد کالا',pSku),field('دسته‌بندی / زیر‌دسته',pCategory),field('توضیحات',pDesc));
 pPanel.append(pGrid,el('p','text-sm text-light-on-surface-variant','ویژگی‌ها را تعریف کنید؛ وراگ ترکیب‌ها را می‌سازد. فقط ترکیب‌هایی را نگه دارید که واقعاً قابل فروش هستند.'));
 const axisPanel=el('div','flex flex-col gap-2');pPanel.append(el('h3','font-title text-title-md','تعریف ویژگی‌های تنوع'),axisPanel);
 const axisActions=el('div','flex flex-wrap gap-2');
 const addAxisButton=button('افزودن ویژگی',true),buildButton=button('ساخت ترکیب‌های تنوع');
 axisActions.append(addAxisButton,buildButton);pPanel.append(axisActions);
 const variantTableWrap=el('div','w-full overflow-x-auto rounded border');const variantTable=el('table','w-full text-right border-collapse');const variantHead=el('thead','bg-light-surface-container-low dark:bg-dark-surface-container-high');const headRow=el('tr');
 ['ترکیب تنوع','موجودی اولیه','بهای خرید (تومان)','قیمت فروش (تومان)',''].forEach(t=>headRow.append(el('th','px-3 py-2 text-xs',t)));
 variantHead.append(headRow);const variantBody=el('tbody','divide-y divide-light-outline-variant/30');variantTable.append(variantHead,variantBody);variantTableWrap.append(variantTable);pPanel.append(variantTableWrap);
 const pStatus=status();pPanel.append(pStatus);
 const pActions=el('div','flex flex-wrap gap-2');const pSave=button('ثبت کالا و تنوع‌ها'),pCancel=button('انصراف',true);pCancel.hidden=true;pActions.append(pSave,pCancel);pPanel.append(pActions);
 const search=input('جستجو در کالاها');const productList=el('div','flex flex-col gap-3');
 productTab.replaceChildren(pPanel,el('h2','font-title text-title-md','فهرست کالاها بر اساس دسته‌بندی'),search,productList);
 const cPanel=panel('مدیریت دسته‌بندی‌ها');
 const cName=input('نام دسته‌بندی یا زیر‌دسته'),cParent=select(),cSave=button('افزودن دسته‌بندی'),cStatus=status(),cList=el('div','flex flex-col gap-2');
 cPanel.append(field('نام دسته‌بندی',cName),field('دسته‌بندی والد (برای ساخت زیر‌دسته)',cParent),cSave,cStatus,el('h3','font-title text-title-md','ساختار دسته‌بندی‌ها'),cList);
 if(categoryTab)categoryTab.replaceChildren(cPanel);
 const mPanel=panel('اصلاح موجودی و گردش انبار');
 const mVariant=select(),mDirection=select(),mQty=input('تعداد','number'),mCost=input('بهای واحد برای افزایش موجودی (تومان، اختیاری)','number'),mReason=input('دلیل اصلاح موجودی'),mDate=input('تاریخ','date'),mSave=button('ثبت اصلاح موجودی'),mStatus=status(),mSummary=el('p','text-sm text-light-on-surface-variant'),mList=el('div','flex flex-col gap-2');
 [['increase','افزایش موجودی'],['decrease','کاهش موجودی']].forEach(([v,t])=>{const o=el('option','',t);o.value=v;mDirection.append(o)});
 mQty.min='0.001';mQty.step='0.001';mCost.min='0';mDate.value=new Date().toISOString().slice(0,10);
 [[mVariant,'کالا و تنوع'],[mDirection,'نوع اصلاح'],[mQty,'تعداد'],[mCost,'بهای واحد (فقط افزایش)'],[mReason,'دلیل اصلاح'],[mDate,'تاریخ']].forEach(([x,t])=>mPanel.append(field(t,x)));
 mPanel.append(mSave,mStatus,mSummary,el('h3','font-title text-title-md','گردش‌های اخیر موجودی'),mList);
 if(movementTab)movementTab.replaceChildren(mPanel);
 if(tabs['tab-warehouses']){const w=panel('انبارها');w.append(el('p','text-sm text-light-on-surface-variant','در این نسخه، موجودی به‌صورت یکپارچه در انبار اصلی ثبت می‌شود.'));tabs['tab-warehouses'].replaceChildren(w)}
 const barcodeModal=document.getElementById('barcode-modal'),barcodePreview=document.getElementById('barcode-preview-list'),barcodeTitle=document.getElementById('barcode-modal-title'),barcodeStatus=document.getElementById('barcode-modal-status');
 let firstDownload=null;
 const downloadData=(href,name)=>{const a=el('a');a.href=href;a.download=name;document.body.append(a);a.click();a.remove()};
 const closeButton=document.getElementById('close-barcode-modal');if(closeButton){const fresh=closeButton.cloneNode(true);closeButton.replaceWith(fresh);fresh.onclick=()=>{barcodeModal.hidden=true}};
 const printButton=document.getElementById('print-barcode-btn');if(printButton){const fresh=printButton.cloneNode(true);printButton.replaceWith(fresh);fresh.onclick=()=>{if(!barcodePreview.querySelector('.barcode-print-label')){barcodeStatus.textContent='برچسب قابل چاپی وجود ندارد.';return}window.print()}};
 const downloadButton=document.getElementById('download-barcode-btn');if(downloadButton){const fresh=downloadButton.cloneNode(true);downloadButton.replaceWith(fresh);fresh.onclick=()=>{if(firstDownload)firstDownload();else barcodeStatus.textContent='بارکدی برای دانلود وجود ندارد.'}};
 const ensureApi=async()=>api||(api=await apiReady());
 const openBarcode=async variantId=>{
  barcodeModal.hidden=false;barcodeStatus.textContent='در حال آماده‌سازی برچسب…';barcodePreview.replaceChildren();firstDownload=null;
  try{
   const result=await (await ensureApi()).get_variant_barcodes(variantId);if(!result?.ok)throw Error(result?.error||'دریافت بارکد ناموفق بود');
   barcodeTitle.textContent='برچسب بارکد — '+result.variant.product_name+' / '+result.variant.variant_title;
   barcodeStatus.textContent='بارکد فقط در این بخش جزئیات نمایش داده می‌شود. اندازه برچسب ۵۰ × ۳۰ میلی‌متر است.';
   for(const item of result.items||[]){
    if(!item.image_data_uri){barcodePreview.append(el('p','text-xs text-light-error',item.render_error||'تصویر بارکد تولید نشد'));continue}
    const label=el('div','barcode-print-label w-full max-w-sm border border-light-outline-variant rounded bg-white text-slate-900 p-3 flex flex-col items-center gap-1');
    label.append(el('div','text-xs font-semibold text-center',result.variant.product_name+' — '+result.variant.variant_title));
    const image=el('img','w-full max-h-24 object-contain');image.alt='برچسب بارکد';image.src=item.image_data_uri;label.append(image);
    const ext=item.symbology==='QR'?'png':'svg';const action=()=>downloadData(image.src,'verag-'+variantId+'-'+item.barcode+'.'+ext);
    label.append(el('div','text-[11px] font-mono text-center break-all',item.barcode));
    label.append(el('div','text-[11px] text-center',money(result.variant.sale_price_minor)));
    barcodePreview.append(label);if(!firstDownload)firstDownload=action;
   }
   if(!result.items?.length)barcodeStatus.textContent='برای این تنوع بارکد فعالی ثبت نشده است.';
  }catch(error){barcodeStatus.textContent=error.message||'نمایش بارکد ناموفق بود'}
 };
 const parseAttributes=x=>{try{return JSON.parse(x||'{}')}catch{return {}}};
 const categoryPath=categoryId=>{const c=categories.find(x=>Number(x.id)===Number(categoryId));if(!c)return 'بدون دسته‌بندی';return c.parent_name?c.parent_name+' / '+c.name:c.name};
 const fillCategories=()=>{
  const roots=categories.filter(x=>!x.parent_id),children=categories.filter(x=>x.parent_id);
  pCategory.replaceChildren(el('option','','انتخاب دسته‌بندی'));
  categories.filter(x=>!roots.some(r=>Number(r.id)===Number(x.id)&&children.some(ch=>Number(ch.parent_id)===Number(r.id)))).forEach(x=>{const o=el('option','',x.parent_name?x.parent_name+' / '+x.name:x.name);o.value=x.id;pCategory.append(o)});
  cParent.replaceChildren(el('option','','دسته اصلی (بدون والد)'));
  roots.forEach(x=>{const o=el('option','',x.name);o.value=x.id;cParent.append(o)});
 };
 const addAxis=(key='',values='')=>{
  const row=el('div','grid grid-cols-1 md:grid-cols-[1fr_2fr_auto] gap-2 items-center');
  const k=input('نام ویژگی؛ مثال: رنگ'),v=input('گزینه‌ها با ویرگول؛ مثال: مشکی، آبی، سفید');
  k.value=key;v.value=values;const remove=button('حذف',true);remove.onclick=()=>row.remove();
  row.append(k,v,remove);axisPanel.append(row);
 };
 const readAxes=()=>{
  const rows=[...axisPanel.children];const result=[],seen=new Set();
  for(const row of rows){const inputs=row.querySelectorAll('input');const key=inputs[0]?.value.trim();const values=(inputs[1]?.value||'').split(/[,،]/).map(x=>x.trim()).filter(Boolean);
   if(!key&&!values.length)continue;
   if(!key||!values.length)throw Error('نام ویژگی و دست‌کم یک گزینه برای هر ویژگی الزامی است.');
   if(seen.has(key))throw Error('نام ویژگی تکراری است: '+key);seen.add(key);result.push({key,values:[...new Set(values)]});
  }
  return result;
 };
 const combinations=axes=>{
  if(!axes.length)return [{title:'اصلی',attributes:{}}];
  return axes.reduce((rows,axis)=>rows.flatMap(row=>axis.values.map(value=>({attributes:{...row.attributes,[axis.key]:value}}))),[{attributes:{}}]).map(x=>({...x,title:Object.values(x.attributes).join(' / ')}));
 };
 const renderVariantRows=()=>{
  variantBody.replaceChildren();
  if(!variantRows.length)return;
  variantRows.forEach((v,index)=>{
   const tr=el('tr');tr.append(el('td','px-3 py-2 text-sm',v.title));
   const qty=input('۰','number');qty.min='0';qty.step='0.001';qty.value=String(Number(v.quantity_micros||0)/1000000);
   const buy=input('۰','number');buy.min='0';buy.value=String(window.VeragMoney.fromMinor(v.purchase_price_minor));
   const sell=input('۰','number');sell.min='0';sell.value=String(window.VeragMoney.fromMinor(v.sale_price_minor));
   if(editing?.variant_id){qty.disabled=true;qty.title='موجودی از طریق اصلاح موجودی یا خرید تغییر می‌کند.'}
   qty.addEventListener('input',()=>{v.quantity_micros=Math.round(Number(qty.value||0)*1000000)});
   buy.addEventListener('input',()=>{v.purchase_price_minor=rial(buy.value||0)});
   sell.addEventListener('input',()=>{v.sale_price_minor=rial(sell.value||0)});
   [qty,buy,sell].forEach(x=>{const td=el('td','px-2 py-2');td.append(x);tr.append(td)});
   const td=el('td','px-2 py-2');if(!editing?.variant_id){const remove=button('حذف',true);remove.onclick=()=>{variantRows.splice(index,1);renderVariantRows()};td.append(remove)}tr.append(td);variantBody.append(tr);
  });
 };
 const resetForm=()=>{
  editing=null;axes=[];variantRows=[];[pName,pSku,pDesc].forEach(x=>x.value='');pCategory.value='';
  axisPanel.replaceChildren();addAxis();variantBody.replaceChildren();pSave.textContent='ثبت کالا و تنوع‌ها';pCancel.hidden=true;
  pPanel.querySelector('h2').textContent='ثبت کالا و تنوع‌ها در یک مرحله';
  addAxisButton.hidden=false;buildButton.hidden=false;pStatus.textContent='';
 };
 const startEdit=(product,variant)=>{
  editing={product_id:product.product_id,variant_id:variant.variant_id,category_id:product.category_id};
  pName.value=product.product_name||'';pSku.value=product.sku||'';pDesc.value=product.description||'';
  if(product.category_id&&!Array.from(pCategory.options).some(o=>o.value===String(product.category_id))){const o=el('option','',categoryPath(product.category_id));o.value=product.category_id;pCategory.append(o)}
  pCategory.value=product.category_id?String(product.category_id):'';
  axisPanel.replaceChildren();addAxisButton.hidden=true;buildButton.hidden=true;
  const attrs=parseAttributes(variant.attributes_json);variantRows=[{title:variant.variant_title,attributes:attrs,quantity_micros:Number(variant.quantity_micros||0),purchase_price_minor:Number(variant.purchase_price_minor||0),sale_price_minor:Number(variant.sale_price_minor||0)}];
  pPanel.querySelector('h2').textContent='ویرایش مشخصات کالا و این تنوع';
  pSave.textContent='ذخیره تغییرات';pCancel.hidden=false;renderVariantRows();pStatus.textContent='تغییر موجودی از بخش گردش و اصلاح موجودی یا ثبت خرید انجام می‌شود.';
  document.querySelector('[data-tab-target="tab-products"]')?.click();pName.focus();
 };
 const startAddVariant=product=>{
  editing={product_id:product.product_id,addVariant:true,category_id:product.category_id};
  pName.value=product.product_name||'';pSku.value=product.sku||'';pDesc.value=product.description||'';
  if(product.category_id&&!Array.from(pCategory.options).some(o=>o.value===String(product.category_id))){const o=el('option','',categoryPath(product.category_id));o.value=product.category_id;pCategory.append(o)}
  pCategory.value=product.category_id?String(product.category_id):'';
  axisPanel.replaceChildren();variantRows=[];addAxisButton.hidden=false;buildButton.hidden=false;
  pPanel.querySelector('h2').textContent='افزودن تنوع به '+product.product_name;
  pSave.textContent='ثبت تنوع‌های جدید';pCancel.hidden=false;addAxis();pStatus.textContent='ویژگی‌ها و گزینه‌های تنوع جدید را تعریف کنید.';renderVariantRows();
  document.querySelector('[data-tab-target="tab-products"]')?.click();pName.focus();
 };
 const productGroups=()=>{
  const map=new Map();
  products.filter(x=>x.product_id).forEach(row=>{if(!map.has(row.product_id))map.set(row.product_id,{...row,variants:[]});if(row.variant_id)map.get(row.product_id).variants.push(row)});
  return [...map.values()];
 };
 const renderProductTree=()=>{
  productList.replaceChildren();
  const term=search.value.trim().toLocaleLowerCase();
  const groups=productGroups().filter(p=>!term||[p.product_name,p.sku,p.category_name,p.parent_category_name].join(' ').toLocaleLowerCase().includes(term));
  if(!groups.length){productList.append(el('p','text-sm text-light-on-surface-variant','هنوز کالایی ثبت نشده یا موردی مطابق جستجو پیدا نشد.'));return}
  const roots=categories.filter(c=>!c.parent_id),rendered=new Set();
  const renderProducts=(container,items)=>{
   items.forEach(product=>{
    rendered.add(product.product_id);
    const total=product.variants.reduce((sum,v)=>sum+Number(v.quantity_micros||0),0);
    const card=el('article','rounded border p-3 flex flex-col gap-2');
    const top=el('div','flex flex-wrap items-center justify-between gap-2'),info=el('div','flex-1 min-w-0');
    info.append(el('div','font-semibold',product.product_name),el('div','text-xs text-light-on-surface-variant',product.variants.length+' تنوع · موجودی کل '+quantity(total)));
    const actions=el('div','flex flex-wrap gap-2'),details=button('مشاهده تنوع‌ها',true),add=button('افزودن تنوع',true);
    actions.append(details,add);top.append(info,actions);card.append(top);
    const variantsBox=el('div','flex flex-col gap-1 border-t pt-2');variantsBox.hidden=true;
    details.onclick=()=>{variantsBox.hidden=!variantsBox.hidden;details.textContent=variantsBox.hidden?'مشاهده تنوع‌ها':'بستن تنوع‌ها'};
    add.onclick=()=>startAddVariant(product);
    product.variants.forEach(variant=>{
     const row=el('div','flex flex-wrap items-center gap-2 rounded bg-light-surface-container-low dark:bg-dark-surface-container-high px-3 py-2');
     const attrs=parseAttributes(variant.attributes_json),detail=Object.keys(attrs).length?Object.entries(attrs).map(([k,v])=>k+': '+v).join(' · '):variant.variant_title;
     row.append(el('span','flex-1 min-w-0 text-sm',detail+' · موجودی '+quantity(variant.quantity_micros)+' · فروش '+money(variant.sale_price_minor)));
     const edit=button('ویرایش',true);edit.onclick=()=>startEdit(product,variant);row.append(edit);
     const barcode=button('');barcode.className='p-1.5 rounded text-light-primary hover:bg-light-surface-container-low';barcode.title='نمایش بارکد این تنوع';barcode.setAttribute('aria-label','نمایش بارکد '+product.product_name+' '+variant.variant_title);barcode.append(el('span','material-symbols-outlined text-lg','barcode'));barcode.onclick=()=>openBarcode(variant.variant_id);row.append(barcode);
     variantsBox.append(row);
    });
    card.append(variantsBox);container.append(card);
   });
  };
  roots.forEach(root=>{
   const rootItems=groups.filter(p=>Number(p.category_id)===Number(root.id));
   const children=categories.filter(c=>Number(c.parent_id)===Number(root.id));
   const rootSection=el('section','rounded-md border border-light-outline-variant/50 p-3 flex flex-col gap-2');
   const rootButton=button(root.name+' · '+children.length+' زیر‌دسته',true);
   rootButton.className='w-full text-right rounded border px-3 py-2 font-semibold';
   const rootBody=el('div','flex flex-col gap-2');rootBody.hidden=true;
   rootButton.onclick=()=>{rootBody.hidden=!rootBody.hidden};
   rootSection.append(rootButton,rootBody);
   if(children.length){
    children.forEach(child=>{
     const childItems=groups.filter(p=>Number(p.category_id)===Number(child.id));
     const childSection=el('section','rounded border p-2 flex flex-col gap-2');
     const childButton=button(child.name+' · '+childItems.length+' کالا',true);
     childButton.className='w-full text-right rounded border px-3 py-2';
     const childBody=el('div','flex flex-col gap-2');childBody.hidden=true;
     childButton.onclick=()=>{childBody.hidden=!childBody.hidden};
     childSection.append(childButton,childBody);renderProducts(childBody,childItems);rootBody.append(childSection);
    });
    if(rootItems.length){
     const other=el('section','rounded border p-2 flex flex-col gap-2');
     const otherButton=button('سایر کالاهای '+root.name+' · '+rootItems.length,true);
     const otherBody=el('div','flex flex-col gap-2');otherBody.hidden=true;
     otherButton.className='w-full text-right rounded border px-3 py-2';
     otherButton.onclick=()=>{otherBody.hidden=!otherBody.hidden};
     other.append(otherButton,otherBody);renderProducts(otherBody,rootItems);rootBody.append(other);
    }
   }else renderProducts(rootBody,rootItems);
   productList.append(rootSection);
  });
  const uncategorized=groups.filter(p=>!p.category_id||!categories.some(c=>Number(c.id)===Number(p.category_id))||!rendered.has(p.product_id));
  if(uncategorized.length){
   const section=el('section','rounded-md border border-light-outline-variant/50 p-3 flex flex-col gap-2');
   const title=button('بدون دسته‌بندی / سایر · '+uncategorized.length+' کالا',true);
   const body=el('div','flex flex-col gap-2');body.hidden=true;title.className='w-full text-right rounded border px-3 py-2 font-semibold';title.onclick=()=>{body.hidden=!body.hidden};
   section.append(title,body);renderProducts(body,uncategorized);productList.append(section);
  }
 };
 const renderCategories=()=>{
  cList.replaceChildren();
  if(!categories.length){cList.append(el('p','text-sm text-light-on-surface-variant','هنوز دسته‌بندی ثبت نشده است.'));return}
  categories.filter(c=>!c.parent_id).forEach(root=>{
   const block=el('div','rounded border p-3 flex flex-col gap-2');block.append(el('div','font-semibold',root.name));
   categories.filter(c=>Number(c.parent_id)===Number(root.id)).forEach(child=>block.append(el('div','mr-4 rounded bg-light-surface-container-low dark:bg-dark-surface-container-high p-2 text-sm','↳ '+child.name)));
   cList.append(block);
  });
 };
 const renderMovements=items=>{
  mList.replaceChildren();
  if(!items.length){mList.append(el('p','text-sm text-light-on-surface-variant','گردشی ثبت نشده است.'));return}
  items.forEach(x=>{const sign=x.quantity_delta_micros>0?'+':'';mList.append(el('div','rounded border p-2 text-sm',x.product_name+' — '+x.variant_title+' | '+sign+quantity(x.quantity_delta_micros)+' | '+x.movement_type+' | '+String(x.occurred_at||'').slice(0,10)+(x.adjustment_reason?' | '+x.adjustment_reason:''))});
 };
 const refresh=async()=>{
  const bridge=await ensureApi(),call=method=>Promise.resolve().then(()=>bridge[method]()).catch(error=>({ok:false,error:error.message||String(error)}));
  const [p,c,v,m,s]=await Promise.all(['get_products','get_categories','get_variants','get_stock_movements','get_inventory_summary'].map(call));
  const errors=[];
  if(p.ok)products=Array.isArray(p.items)?p.items:[];else errors.push('کالاها: '+(p.error||'خطای دریافت'));
  if(c.ok)categories=Array.isArray(c.items)?c.items:[];else errors.push('دسته‌بندی‌ها: '+(c.error||'خطای دریافت'));
  if(v.ok)variants=Array.isArray(v.items)?v.items:[];else errors.push('تنوع‌ها: '+(v.error||'خطای دریافت'));
  renderProductTree();renderCategories();renderMovements(m.ok&&Array.isArray(m.items)?m.items:[]);fillCategories();
  mVariant.replaceChildren(el('option','','انتخاب تنوع'));
  variants.forEach(x=>{const o=el('option','',x.product_name+' — '+x.variant_title+' | موجودی '+quantity(x.quantity_micros));o.value=x.variant_id;mVariant.append(o)});
  if(s.ok&&s.summary)mSummary.textContent='تنوع‌های ارزش‌گذاری‌شده: '+s.summary.variant_count+' | موجودی کل: '+quantity(s.summary.quantity_micros)+' | ارزش موجودی: '+money(s.summary.inventory_value_minor);
  if(!m.ok)errors.push('گردش موجودی: '+(m.error||'خطای دریافت'));
  if(errors.length){pStatus.textContent='برخی اطلاعات بارگذاری نشدند: '+errors.join(' | ');pStatus.className='text-sm text-light-error'}
  return {ok:errors.length===0,errors};
 };
 const runAction=async(btn,node,action)=>{btn.disabled=true;try{await action()}catch(error){node.textContent=error?.message||'عملیات انجام نشد';node.className='text-sm text-light-error'}finally{btn.disabled=false}};
 addAxisButton.onclick=()=>addAxis();
 buildButton.onclick=()=>{
  try{axes=readAxes();const combos=combinations(axes);if(combos.length>200)throw Error('تعداد ترکیب‌ها بیش از ۲۰۰ است؛ گزینه‌ها را محدود کنید.');
   variantRows=combos.map(x=>({title:x.title,attributes:x.attributes,quantity_micros:0,purchase_price_minor:0,sale_price_minor:0}));
   renderVariantRows();pStatus.textContent=combos.length+' ترکیب ساخته شد؛ ترکیب‌های غیرقابل فروش را حذف کنید.';pStatus.className='text-sm text-success';
  }catch(error){pStatus.textContent=error.message;pStatus.className='text-sm text-light-error'}
 };
 pCancel.onclick=()=>resetForm();
 pSave.onclick=()=>runAction(pSave,pStatus,async()=>{
  if(!pName.value.trim()||(!pCategory.value&&!editing?.addVariant))throw Error('نام کالا و دسته‌بندی را مشخص کنید.');
  if(!variantRows.length)throw Error('ابتدا ترکیب‌های تنوع را بسازید.');
  const variantsPayload=variantRows.map(v=>({title:v.title,attributes:v.attributes,initial_quantity_micros:Number(v.quantity_micros||0),purchase_price_minor:Number(v.purchase_price_minor||0),sale_price_minor:Number(v.sale_price_minor||0)}));
  let successMessage='';
  if(editing?.variant_id){
   const productResult=await (await ensureApi()).update_product({product_id:editing.product_id,name:pName.value.trim(),sku:pSku.value.trim()||null,category_id:pCategory.value?Number(pCategory.value):(editing.category_id||null),description:pDesc.value,is_active:true});
   if(!productResult?.ok)throw Error(productResult?.error||'ویرایش کالا ناموفق بود');
   const v=variantRows[0],variantResult=await (await ensureApi()).update_variant({variant_id:editing.variant_id,title:v.title,attributes:v.attributes,purchase_price_minor:v.purchase_price_minor,sale_price_minor:v.sale_price_minor,is_active:true});
   if(!variantResult?.ok)throw Error(variantResult?.error||'ویرایش تنوع ناموفق بود');
   successMessage='اطلاعات کالا و تنوع به‌روزرسانی شد.';
  }else{
   const payload={name:pName.value.trim(),sku:pSku.value.trim()||null,category_id:pCategory.value?Number(pCategory.value):null,description:pDesc.value,variants:variantsPayload};
   if(editing?.addVariant)payload.product_id=editing.product_id;
   const result=await (await ensureApi()).create_product_with_variants(payload);
   if(!result?.ok)throw Error(result?.error||'ثبت کالا و تنوع‌ها ناموفق بود');
   successMessage=editing?.addVariant?'تنوع‌های جدید ثبت شدند.':'کالا و '+result.variant_ids.length+' تنوع ثبت شدند. بارکد هر تنوع از داخل جزئیات همان کالا در دسترس است.';
  }
  resetForm();pStatus.textContent=successMessage;pStatus.className='text-sm text-success';await refresh();
 });
 cSave.onclick=()=>runAction(cSave,cStatus,async()=>{
  if(!cName.value.trim())throw Error('نام دسته‌بندی را وارد کنید.');
  const r=await (await ensureApi()).create_product_category({name:cName.value.trim(),parent_id:cParent.value?Number(cParent.value):null});
  if(!r?.ok)throw Error(r?.error||'ثبت دسته‌بندی ناموفق بود');
  cStatus.textContent='دسته‌بندی ثبت شد.';cStatus.className='text-sm text-success';cName.value='';await refresh();
 });
 mSave.onclick=()=>runAction(mSave,mStatus,async()=>{
  const q=Number(mQty.value),delta=Math.round(q*1000000)*(mDirection.value==='increase'?1:-1);
  if(!mVariant.value||!Number.isFinite(q)||q<=0||!mReason.value.trim())throw Error('تنوع، تعداد و دلیل اصلاح را تکمیل کنید.');
  const cost=mDirection.value==='increase'&&mCost.value.trim()?rial(mCost.value):null;
  const r=await (await ensureApi()).post_inventory_adjustment({variant_id:Number(mVariant.value),quantity_delta_micros:delta,reason:mReason.value.trim(),occurred_on:mDate.value,unit_cost_minor:cost});
  if(!r?.ok)throw Error(r?.error||'ثبت اصلاح موجودی ناموفق بود');
  mStatus.textContent='اصلاح موجودی ثبت شد.';mStatus.className='text-sm text-success';mReason.value='';mQty.value='';mCost.value='';await refresh();
 });
 search.addEventListener('input',renderProductTree);
 const oldAdd=document.getElementById('open-add-product-btn');if(oldAdd){const fresh=oldAdd.cloneNode(true);oldAdd.replaceWith(fresh);fresh.onclick=()=>{resetForm();document.querySelector('[data-tab-target="tab-products"]')?.click();pName.focus()}};
 const oldAdjust=document.getElementById('open-adjust-btn');if(oldAdjust){const fresh=oldAdjust.cloneNode(true);oldAdjust.replaceWith(fresh);fresh.onclick=()=>{document.querySelector('[data-tab-target="tab-movements"]')?.click();mQty.focus()}};
 const init=async()=>{try{api=await apiReady();addAxis();await refresh()}catch(error){pStatus.textContent='اتصال به هسته کالا و موجودی برقرار نشد: '+(error?.message||error);pStatus.className='text-sm text-light-error'}};
 init();
})();