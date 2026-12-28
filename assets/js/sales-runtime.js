(()=> {
 const main=document.querySelector('main');if(!main)return;
 const $=id=>document.getElementById(id);
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const toman=n=>window.VeragMoney.toMinor(n);
 const money=n=>window.VeragMoney.formatDisplay(n);
 // Suggested pricing uses moving weighted-average cost; transaction prices remain editable.
 const state={variants:[],lines:[],customers:[]};let targetMarkupPercent=0;
 const panel=el('section','rounded-md bg-light-surface-container-lowest border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 panel.appendChild(el('h3','font-title text-title-md','افزودن کالا به فاکتور فروش'));
 const row=el('div','grid grid-cols-1 md:grid-cols-7 gap-2 items-end');
 const barcode=el('input','rounded border px-3 py-2');barcode.placeholder='اسکن بارکد USB و فشردن Enter';barcode.setAttribute('aria-label','بارکد کالا');
 const variant=el('select','rounded border px-3 py-2');
 const qty=el('input','rounded border px-3 py-2');qty.type='number';qty.min='0.001';qty.step='0.001';qty.value='1';qty.setAttribute('aria-label','تعداد فروش');
 const targetPercent=el('input','rounded border px-3 py-2');targetPercent.type='number';targetPercent.min='0';targetPercent.max='500';targetPercent.step='0.1';targetPercent.value='0';targetPercent.placeholder='سود هدف ٪';targetPercent.setAttribute('aria-label','درصد سود هدف برای این معامله');
 const price=el('input','rounded border px-3 py-2');price.type='number';price.min='0';price.placeholder='قیمت فروش (تومان)';price.setAttribute('aria-label','قیمت فروش برای این معامله');
 const discount=el('input','rounded border px-3 py-2');discount.type='number';discount.min='0';discount.value='0';discount.placeholder='تخفیف ردیف (تومان)';discount.setAttribute('aria-label','تخفیف ردیف فروش');
 const add=el('button','rounded bg-light-primary text-light-on-primary px-3 py-2','افزودن به فاکتور');add.type='button';
 row.append(barcode,variant,qty,targetPercent,price,discount,add);panel.appendChild(row);
 const status=el('p','text-sm');status.setAttribute('role','status');panel.appendChild(status);
 const anchor=main.querySelector('div.grid.grid-cols-1.lg\\:grid-cols-12');if(anchor)anchor.parentNode.insertBefore(panel,anchor);const oldScanner=main.querySelector('input[type=text]');if(oldScanner){const oldCard=oldScanner.closest('div.rounded-md');if(oldCard)oldCard.hidden=true;}const scanDemo=document.getElementById('open-confirm-btn');if(scanDemo)scanDemo.hidden=true;const oldQrButton=document.getElementById('open-qr-btn');const qrButton=oldQrButton?oldQrButton.cloneNode(true):null;if(oldQrButton)oldQrButton.replaceWith(qrButton);if(qrButton){qrButton.disabled=false;qrButton.title='اتصال موقت دوربین موبایل از طریق شبکه محلی';const label=qrButton.querySelector('span:last-child');if(label)label.textContent='اتصال دوربین موبایل';}
 const qrModal=el('div','fixed inset-0 z-[20000] bg-black/70 flex items-center justify-center p-4');qrModal.hidden=true;const qrCard=el('div','w-full max-w-sm rounded-xl bg-light-surface-container-lowest p-5 flex flex-col items-center gap-3 text-center');qrCard.appendChild(el('h3','font-title text-title-lg','اتصال دوربین موبایل'));const qrImage=el('img','w-56 h-56 object-contain rounded bg-white p-2');qrImage.alt='کد QR اتصال موقت';const qrUrl=el('p','text-xs break-all text-light-on-surface-variant');const qrStatus=el('p','text-sm');const qrClose=el('button','rounded border px-4 py-2','بستن');qrClose.type='button';qrCard.append(qrImage,qrUrl,qrStatus,qrClose);qrModal.appendChild(qrCard);document.body.appendChild(qrModal);
 const table=main.querySelector('table');const body=table?table.querySelector('tbody'):null;
 if(body)body.replaceChildren();
 if(table){const hr=table.querySelector('thead tr');const labels=['کالا و تنوع','بارکد','تعداد','قیمت واحد','تخفیف','جمع ردیف','عملیات'];while(hr.children.length<labels.length)hr.appendChild(el('th','px-3 py-3 text-sm',''));Array.from(hr.children).forEach((h,i)=>h.textContent=labels[i]);}
 const aside=main.querySelector('aside');
 const customer=aside?aside.querySelector('select'):null;if(customer)customer.id='vr-sale-customer';
 const accountLabel=aside?Array.from(aside.querySelectorAll('label')).find(x=>(x.textContent||'').includes('حساب دریافت')):null;const accountSelect=accountLabel?accountLabel.querySelector('select'):null;
 const submit=aside?Array.from(aside.querySelectorAll('button')).find(b=>(b.textContent||'').includes('تأیید و ثبت فروش')):null;
 if(submit)submit.id='vr-sale-submit';
 const summaries=aside?aside.querySelectorAll('div.flex.items-center.justify-between span.tabular-nums'):null;
 if(summaries&&summaries[0])summaries[0].id='vr-sale-subtotal';
 if(summaries&&summaries[1])summaries[1].id='vr-sale-discount';
 if(summaries&&summaries[2])summaries[2].id='vr-sale-total';
 const profit=aside?aside.querySelector('div.bg-light-surface-container-low span:last-child'):null;if(profit)profit.id='vr-sale-profit';
 const pay=el('input','w-full rounded border px-3 py-2');pay.type='number';pay.min='0';pay.value='0';pay.id='vr-sale-paid';
 const payLabel=el('label','flex flex-col gap-1');payLabel.append(el('span','text-sm','مبلغ دریافتی (تومان)'),pay);
 if(submit)aside.insertBefore(payLabel,submit);
 const customerAddButton=aside?Array.from(aside.querySelectorAll('button')).find(b=>(b.textContent||'').includes('مشتری جدید')):null;
 const customerModal=el('div','fixed inset-0 z-[21000] bg-black/60 flex items-center justify-center p-4');customerModal.hidden=true;
 const customerCard=el('div','w-full max-w-sm rounded-xl bg-light-surface-container-lowest dark:bg-dark-surface-container p-5 flex flex-col gap-3');
 customerCard.appendChild(el('h3','font-title text-title-lg','ثبت مشتری جدید'));
 const customerName=el('input','w-full rounded border px-3 py-2');customerName.placeholder='نام مشتری';customerName.autocomplete='name';
 const customerPhone=el('input','w-full rounded border px-3 py-2');customerPhone.placeholder='شماره تماس (اختیاری)';customerPhone.inputMode='tel';
 const customerStatus=el('p','text-sm');customerStatus.setAttribute('role','status');
 const customerActions=el('div','flex gap-2 justify-end');
 const customerCancel=el('button','rounded border px-4 py-2','انصراف');customerCancel.type='button';
 const customerSave=el('button','rounded bg-light-primary text-light-on-primary px-4 py-2','ثبت مشتری');customerSave.type='button';
 customerActions.append(customerCancel,customerSave);customerCard.append(customerName,customerPhone,customerStatus,customerActions);customerModal.appendChild(customerCard);document.body.appendChild(customerModal);
 const closeCustomerModal=()=>{customerModal.hidden=true;customerStatus.textContent='';customerName.value='';customerPhone.value='';customerAddButton?.focus()};customerCancel.onclick=closeCustomerModal;
 const render=()=>{
  if(!body)return;body.replaceChildren();let gross=0,discountTotal=0,costTotal=0;
  state.lines.forEach((l,i)=>{const v=state.variants.find(x=>x.variant_id===l.variant_id);const rowTotal=Math.max(0,l.qty*l.price-l.discount);const cost=(v&&v.quantity_micros>0)?(window.VeragMoney.fromMinor(v.average_unit_cost_minor)*l.qty):0;gross+=l.qty*l.price;discountTotal+=l.discount;costTotal+=cost;
   const tr=el('tr');[v?v.product_name+' — '+v.variant_title:'کالا',l.barcode||'—',String(l.qty),money(l.price),money(l.discount),money(rowTotal)].forEach(t=>tr.appendChild(el('td','px-3 py-3 text-sm',t)));
   const td=el('td','px-3 py-3');const rm=el('button','text-light-error','حذف');rm.type='button';rm.onclick=()=>{state.lines.splice(i,1);render()};td.appendChild(rm);tr.appendChild(td);body.appendChild(tr);
  });
  const total=gross-discountTotal,profitValue=total-costTotal;
  if($('vr-sale-subtotal'))$('vr-sale-subtotal').textContent=money(gross);
  if($('vr-sale-discount'))$('vr-sale-discount').textContent=money(discountTotal);
  if($('vr-sale-total'))$('vr-sale-total').textContent=money(total);
  if(profit)profit.textContent=money(profitValue)+' ('+(total?((profitValue/total)*100).toFixed(1):'0')+'٪)';
  if(customer&&customer.value==='')pay.value=accountSelect?.value?String(total):'0';else if(!pay.dataset.touched)pay.value='0';
 };
 const init=async()=>{try{
  const api=await apiReady();
  if(customerAddButton)customerAddButton.onclick=()=>{customerModal.hidden=false;customerName.focus()}
  customerSave.onclick=async()=>{if(!customerName.value.trim()){customerStatus.textContent='نام مشتری را وارد کنید.';customerName.focus();return}customerSave.disabled=true;try{const created=await api.create_party({party_type:'customer',display_name:customerName.value.trim(),phone:customerPhone.value.trim()||null});if(!created?.ok)throw Error(created?.error||'ثبت مشتری ناموفق بود');const id=created.party_id||created.id;if(customer){const option=el('option','',customerName.value.trim()+(customerPhone.value.trim()?' — '+customerPhone.value.trim():''));option.value=id;customer.appendChild(option);customer.value=String(id);customer.dispatchEvent(new Event('change',{bubbles:true}))}closeCustomerModal();status.textContent='مشتری جدید ثبت شد.'}catch(error){customerStatus.textContent=error?.message||'ثبت مشتری ناموفق بود'}finally{customerSave.disabled=false}};
  const results=await Promise.all([api.get_variants(),api.get_customers(),api.get_accounts(),api.get_app_settings()]);
  if(!results[0]?.ok)throw Error(results[0]?.error||'فهرست کالاها و تنوع‌ها دریافت نشد');
  state.variants=Array.isArray(results[0].items)?results[0].items:[];
  state.customers=results[1]?.ok&&Array.isArray(results[1].items)?results[1].items:[];
  targetMarkupPercent=results[3]?.ok?Number(results[3].settings.target_profit_markup_percent||0):0;
  if(accountSelect){accountSelect.replaceChildren();if(results[2]?.ok)results[2].items.filter(x=>x.is_active).forEach(x=>{const o=el('option','',x.account_name+' — '+money(window.VeragMoney.fromMinor(x.balance_minor)));o.value=x.id;accountSelect.appendChild(o)})}
  variant.replaceChildren();state.variants.forEach(v=>{const o=el('option','',v.product_name+' — '+v.variant_title+' | موجودی '+(v.quantity_micros/1000000));o.value=v.variant_id;variant.appendChild(o)});
  if(customer){customer.replaceChildren();const walk=el('option','','مشتری گذری / نقدی');walk.value='';customer.appendChild(walk);state.customers.forEach(x=>{const o=el('option','',x.display_name+(x.phone?' — '+x.phone:''));o.value=x.id;customer.appendChild(o)});customer.onchange=()=>{pay.dataset.touched='';render()}}
  if(!results[1]?.ok||!results[2]?.ok||!results[3]?.ok)status.textContent='برخی فهرست‌های جانبی بارگذاری نشدند؛ اسکن و افزودن کالا فعال است. برای ثبت پرداخت نقدی، حساب صندوق/بانک لازم است.';
  const averageCostToman=v=>v&&v.quantity_micros>0?window.VeragMoney.fromMinor(v.average_unit_cost_minor):0;
  const suggestedPriceToman=(v,percent)=>{const avg=averageCostToman(v);return percent>0&&avg>0?Math.round(avg*(1+percent/100)):window.VeragMoney.fromMinor(v?.sale_price_minor||0)};
  const pricingSummary=(v,percent)=>'بهای میانگین: '+money(averageCostToman(v))+' | سود هدف این معامله: '+percent+'٪ (Markup) | قیمت پیشنهادی: '+money(suggestedPriceToman(v,percent))+' | قیمت پایه ثبت‌شده: '+money(window.VeragMoney.fromMinor(v?.sale_price_minor||0));
  const setVariant=()=>{const v=state.variants.find(x=>x.variant_id===Number(variant.value));if(v){targetPercent.value=String(targetMarkupPercent);price.value=String(suggestedPriceToman(v,targetMarkupPercent));status.textContent=pricingSummary(v,targetMarkupPercent)+'؛ درصد سود و قیمت این معامله قابل ویرایش‌اند.'}};
  targetPercent.addEventListener('input',()=>{const v=state.variants.find(x=>x.variant_id===Number(variant.value)),percent=Number(targetPercent.value);if(!v)return;if(!Number.isFinite(percent)||percent<0||percent>500){status.textContent='درصد سود این معامله باید بین صفر تا ۵۰۰ باشد.';return}price.value=String(suggestedPriceToman(v,percent));status.textContent=pricingSummary(v,percent)+'؛ قیمت پیشنهادی به‌روزرسانی شد.'});
  variant.onchange=setVariant;setVariant();
  let mobilePoll=null,mobileToken=null;const closeQr=async()=>{if(mobilePoll){clearInterval(mobilePoll);mobilePoll=null}if(mobileToken){await api.stop_mobile_scan_session();mobileToken=null}qrModal.hidden=true;qrButton.disabled=false};qrClose.onclick=closeQr;qrModal.addEventListener('click',e=>{if(e.target===qrModal)closeQr()});if(qrButton)qrButton.onclick=async()=>{qrButton.disabled=true;try{const session=await api.start_mobile_scan_session();if(!session.ok)throw Error(session.error);mobileToken=session.token;qrImage.src=session.qr_data_uri;qrUrl.textContent=session.url;qrStatus.textContent='گوشی و دسکتاپ را به یک Wi-Fi وصل کنید؛ QR را با گوشی باز کنید و از بارکد عکس بگیرید. نشست پس از ۳ دقیقه منقضی می‌شود.';qrModal.hidden=false;let checking=false;mobilePoll=setInterval(async()=>{if(checking||!mobileToken)return;checking=true;try{const result=await api.poll_mobile_scan_session(mobileToken);if(result.status==='received'){clearInterval(mobilePoll);mobilePoll=null;mobileToken=null;qrStatus.textContent='بارکد دریافت شد؛ در حال شناسایی کالا…';barcode.value=result.barcode;barcode.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));qrButton.disabled=false}else if(result.status==='expired'||result.status==='invalid'){clearInterval(mobilePoll);mobilePoll=null;mobileToken=null;qrStatus.textContent='نشست منقضی شد؛ دوباره QR بسازید.';qrButton.disabled=false}}catch(e){qrStatus.textContent=e.message||'خطا در دریافت اسکن'}finally{checking=false}},700)}catch(e){qrStatus.textContent=e.message||'ساخت نشست اسکن ناموفق بود';qrModal.hidden=false;qrButton.disabled=false}};
  const confirmModal=$('confirm-modal'),confirmProduct=$('confirm-product-name'),confirmVariant=$('confirm-variant-name'),confirmBarcode=$('confirm-barcode'),confirmStock=$('confirm-stock'),confirmCost=$('confirm-cost'),confirmBasePrice=$('confirm-base-price'),confirmPercent=$('profit-pct-input'),confirmPrice=$('sell-price-input'),confirmQty=$('confirm-qty-input'),confirmDiscount=$('confirm-discount-input'),confirmSubmit=$('submit-confirm-btn');
  let pendingScan=null,modalVariant=null;
  const closeConfirm=()=>{if(confirmModal)confirmModal.hidden=true;pendingScan=null;modalVariant=null;barcode?.focus()};
  const addLine=(v,code,values={})=>{const q=Number(values.qty??qty.value),p=Number(values.price??price.value),d=Number(values.discount??discount.value??0),percent=Number(values.percent??targetPercent.value);if(!v||!Number.isFinite(q)||!Number.isFinite(p)||!Number.isFinite(d)||!Number.isFinite(percent)||q<=0||p<0||percent<0||percent>500||d<0||d>q*p){status.textContent='مقادیر ردیف فروش معتبر نیست.';return false}state.lines.push({variant_id:v.variant_id,qty:q,price:p,discount:d,barcode:code||''});render();status.textContent='کالا به فاکتور اضافه شد؛ هنوز فروشی ثبت نشده است.';barcode.value='';return true};
  const syncModalPrice=()=>{if(!modalVariant)return;const percent=Number(confirmPercent.value);if(!Number.isFinite(percent)||percent<0||percent>500){status.textContent='درصد سود این معامله باید بین صفر تا ۵۰۰ باشد.';return}confirmPrice.value=String(suggestedPriceToman(modalVariant,percent))};
  const syncModalPercent=()=>{if(!modalVariant)return;const cost=averageCostToman(modalVariant),p=Number(confirmPrice.value);if(cost>0&&Number.isFinite(p)&&p>=0)confirmPercent.value=String(Math.max(0,Math.min(500,((p/cost)-1)*100)).toFixed(1))};
  const openConfirm=(v,code)=>{if(!confirmModal||!v){status.textContent='پنجره تأیید کالا در دسترس نیست.';return}pendingScan={variant_id:v.variant_id,barcode:code};modalVariant=v;confirmProduct.textContent=v.product_name||'—';confirmVariant.textContent=v.variant_title||'—';confirmBarcode.textContent=code||v.variant_code||'—';confirmStock.textContent=(v.quantity_micros/1000000).toLocaleString('fa-IR')+' عدد';confirmCost.textContent=money(averageCostToman(v));confirmBasePrice.textContent=money(window.VeragMoney.fromMinor(v.sale_price_minor||0));confirmPercent.value=String(targetMarkupPercent);confirmPrice.value=String(suggestedPriceToman(v,targetMarkupPercent));confirmQty.value='1';confirmDiscount.value='0';confirmModal.hidden=false;confirmQty.focus()};
  if(confirmPercent)confirmPercent.addEventListener('input',syncModalPrice);
  if(confirmPrice)confirmPrice.addEventListener('input',syncModalPercent);
  if($('close-confirm-btn'))$('close-confirm-btn').onclick=closeConfirm;
  if($('cancel-confirm-btn'))$('cancel-confirm-btn').onclick=closeConfirm;
  if(confirmSubmit)confirmSubmit.onclick=()=>{if(!pendingScan||!modalVariant){closeConfirm();return}const ok=addLine(modalVariant,pendingScan.barcode,{qty:confirmQty.value,price:confirmPrice.value,discount:confirmDiscount.value,percent:confirmPercent.value});if(ok){closeConfirm();barcode.focus()}};
  const panelPriceSync=()=>{const v=state.variants.find(x=>x.variant_id===Number(variant.value)),cost=averageCostToman(v),p=Number(price.value);if(cost>0&&Number.isFinite(p)&&p>=0)targetPercent.value=String(Math.max(0,Math.min(500,((p/cost)-1)*100)).toFixed(1))};
  price.addEventListener('input',panelPriceSync);
  add.onclick=()=>addLine(state.variants.find(x=>x.variant_id===Number(variant.value)),'');
  barcode.addEventListener('keydown',async e=>{if(e.key!=='Enter')return;e.preventDefault();const code=barcode.value.trim();if(!code)return;try{const r=await api.get_variant_by_barcode(code);if(!r.ok)throw Error(r.error);const v=state.variants.find(x=>x.variant_id===r.item.variant_id);if(!v)throw Error('کالای فعال در فهرست یافت نشد');variant.value=String(v.variant_id);setVariant();openConfirm(v,code)}catch(err){status.textContent=err.message||'بارکد یافت نشد'}});
  pay.addEventListener('input',()=>pay.dataset.touched='1');
  if(submit)submit.onclick=async()=>{if(!state.lines.length){status.textContent='ابتدا کالا به فاکتور اضافه کنید.';return}
   const total=state.lines.reduce((s,l)=>s+l.qty*l.price-l.discount,0),paid=Number(pay.value||0);
   if(paid<0||paid>total){status.textContent='مبلغ دریافتی باید بین صفر و جمع فاکتور باشد.';return}
   if(paid>0&&(!accountSelect||!accountSelect.value)){status.textContent='برای ثبت مبلغ دریافتی، ابتدا حساب صندوق یا بانک ایجاد کنید.';return}
   const customerId=customer&&customer.value?Number(customer.value):null;
   const d=new Date(),localDate=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');const payload={document_number:'SAL-'+d.getFullYear()+'-'+String(d.getTime()),document_date:localDate,currency_code:'IRR',customer_id:customerId,paid_minor:toman(paid),account_id:paid>0&&accountSelect?Number(accountSelect.value):null,lines:state.lines.map(l=>({variant_id:l.variant_id,quantity_micros:Math.round(l.qty*1000000),unit_price_minor:toman(l.price),discount_minor:toman(l.discount)}))};
   submit.disabled=true;try{const r=await api.post_sale(payload);if(!r.ok)throw Error(r.error);status.textContent='فروش با موفقیت ثبت شد. شناسه فاکتور: '+r.document_id;status.className='text-sm text-success';state.lines=[];render()}catch(err){status.textContent=err.message||'ثبت فروش ناموفق بود';status.className='text-sm text-light-error'}finally{submit.disabled=false}
  };
  render();if(barcode)barcode.focus();
 }catch(err){status.textContent='اتصال به هسته نرم‌افزار برقرار نشد: '+(err.message||err)}};
 init();
})();
