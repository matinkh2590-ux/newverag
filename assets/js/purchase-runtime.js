(()=> {
 const section=document.getElementById('tab-new-purchase'); if(!section)return;
 const $=id=>document.getElementById(id);
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>window.VeragMoney.formatDisplay(n);
 const rial=n=>window.VeragMoney.toMinor(n);
 let api;const state={variants:[],lines:[],expenses:[]};
 const historyTab=document.getElementById('tab-purchase-list');
 let purchaseHistory=[];
 const historyPanel=el('div','w-full min-w-0 rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 const historyTitle=el('h3','font-title text-title-md','فاکتورهای خرید ثبت‌شده');
 const historySearch=el('input','w-full rounded border px-3 py-2');historySearch.placeholder='جستجو بر اساس شماره فاکتور یا تأمین‌کننده';
 const historyStatus=el('p','text-sm text-light-on-surface-variant');historyStatus.setAttribute('role','status');
 const historyWrap=el('div','w-full overflow-x-auto rounded border');
 const historyTable=el('table','w-full text-right border-collapse');
 const historyHead=el('thead','bg-light-surface-container-low dark:bg-dark-surface-container-high'),historyHeadRow=el('tr','');
 ['شماره فاکتور','تاریخ','تأمین‌کننده','مبلغ کل','وضعیت'].forEach(label=>historyHeadRow.appendChild(el('th','px-3 py-2 text-xs',label)));
 historyHead.appendChild(historyHeadRow);historyTable.appendChild(historyHead);
 const historyBody=el('tbody','');historyTable.appendChild(historyBody);historyWrap.appendChild(historyTable);
 historyPanel.append(historyTitle,historySearch,historyStatus,historyWrap);
 if(historyTab)historyTab.replaceChildren(historyPanel);
 const renderPurchaseHistory=()=>{historyBody.replaceChildren();const q=(historySearch.value||'').trim().toLocaleLowerCase('fa').replace(/[يى]/g,'ی').replace(/ك/g,'ک');const rows=purchaseHistory.filter(x=>!q||[x.document_number,x.supplier_name].some(v=>String(v||'').toLocaleLowerCase('fa').replace(/[يى]/g,'ی').replace(/ك/g,'ک').includes(q)));if(!rows.length){const tr=el('tr','');tr.appendChild(el('td','px-3 py-4 text-sm text-light-on-surface-variant','فاکتوری برای نمایش وجود ندارد.'));historyBody.appendChild(tr);return}rows.forEach(x=>{const tr=el('tr','border-t');[x.document_number,x.document_date,x.supplier_name||'—',money(x.total_minor),'ثبت‌شده'].forEach(value=>tr.appendChild(el('td','px-3 py-2 text-sm',String(value??'—'))));historyBody.appendChild(tr)})};
 const refreshPurchaseHistory=async()=>{if(!historyTab)return;const r=await api.get_purchase_history(200);if(!r?.ok)throw Error(r?.error||'دریافت تاریخچه خرید ناموفق بود');purchaseHistory=Array.isArray(r.items)?r.items:[];historyStatus.textContent='تعداد فاکتورهای ثبت‌شده: '+purchaseHistory.length;renderPurchaseHistory()};
 historySearch.addEventListener('input',renderPurchaseHistory);
 const panel=el('div','w-full min-w-0 max-w-full rounded-md bg-light-surface-container-lowest border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');panel.style.minWidth='0';panel.style.maxWidth='100%';
 panel.appendChild(el('h3','font-title text-title-md','ثبت عملیاتی فاکتور خرید'));
 const top=el('div','grid grid-cols-1 md:grid-cols-4 gap-3');
 const number=el('input','rounded border px-3 py-2');number.placeholder='شماره فاکتور';number.id='vr-purchase-number';
 const date=el('input','rounded border px-3 py-2');date.type='date';date.id='vr-purchase-date';
 const supplier=section.querySelector('select');supplier.id='vr-purchase-supplier';const oldSupplierLabel=supplier.closest('label');if(oldSupplierLabel)oldSupplierLabel.hidden=true;const supplierLabel=el('label','flex flex-col gap-1');supplierLabel.append(el('span','text-sm','تأمین‌کننده'),supplier);
 number.classList.add('w-full','min-w-0');date.classList.add('w-full','min-w-0');supplier.classList.add('w-full','min-w-0','max-w-full');top.append(number,date,supplierLabel);panel.appendChild(top);
 const lineForm=el('div','grid grid-cols-1 md:grid-cols-6 gap-2 items-end');
 const variant=el('select','rounded border px-3 py-2');variant.id='vr-purchase-variant';
 const qty=el('input','rounded border px-3 py-2');qty.type='number';qty.min='0.001';qty.step='0.001';qty.value='1';
 const price=el('input','rounded border px-3 py-2');price.type='number';price.min='0';price.placeholder='قیمت خرید واحد (تومان)';
 const discount=el('input','rounded border px-3 py-2');discount.type='number';discount.min='0';discount.placeholder='تخفیف ردیف (تومان)';discount.value='0';
 const specific=el('input','rounded border px-3 py-2');specific.type='number';specific.min='0';specific.placeholder='هزینه اختصاصی (تومان)';specific.value='0';
 const add=el('button','rounded bg-light-primary text-light-on-primary px-3 py-2','افزودن کالا');add.type='button';
 [variant,qty,price,discount,specific,add].forEach(x=>x.classList.add('w-full','min-w-0','max-w-full'));lineForm.append(variant,qty,price,discount,specific,add);panel.appendChild(lineForm);
 const expenseHead=el('div','flex items-center justify-between');expenseHead.appendChild(el('strong','text-sm','هزینه‌های مشترک فاکتور'));
 const addExpense=el('button','text-light-primary text-sm','افزودن هزینه مشترک');addExpense.type='button';expenseHead.appendChild(addExpense);panel.appendChild(expenseHead);
 const expenseList=el('div','flex flex-col gap-2');panel.appendChild(expenseList);
 const status=el('p','text-sm');status.setAttribute('role','status');panel.appendChild(status);
 const table=section.querySelector('table');const body=table.querySelector('tbody');body.replaceChildren();
 const headerRow=table.querySelector('thead tr');const labels=['کالا و تنوع','تعداد','قیمت واحد','تخفیف','هزینه اختصاصی','جمع بهای تمام‌شده','عملیات'];while(headerRow.children.length<labels.length)headerRow.appendChild(el('th','px-3 py-3 text-sm',''));Array.from(headerRow.children).forEach((h,i)=>h.textContent=labels[i]);
 const aside=section.querySelector('aside');const account=aside?.querySelector('select');const summary=aside.querySelectorAll('div.flex.justify-between span.tabular-nums');
 if(summary[0])summary[0].id='vr-purchase-goods';if(summary[1])summary[1].id='vr-purchase-extra';if(summary[2])summary[2].id='vr-purchase-total';
 const paid=aside.querySelector('input[type=number]');paid.id='vr-purchase-paid';paid.value='0';paid.min='0';
 const balance=aside.querySelector('div.bg-warning-container span:last-child');if(balance)balance.id='vr-purchase-balance';
 const submit=aside.querySelector('button');submit.id='vr-purchase-submit';
 const contentColumn=section.querySelector('div.lg\\:col-span-8');if(contentColumn)contentColumn.insertBefore(panel,contentColumn.firstChild);else section.insertBefore(panel,section.firstChild);
 const renderExpenses=()=>{expenseList.replaceChildren();state.expenses.forEach((e,i)=>{
  const row=el('div','grid grid-cols-1 md:grid-cols-12 gap-2');
  const title=el('input','md:col-span-7 rounded border px-3 py-2');title.placeholder='عنوان هزینه، مانند حمل';title.value=e.title;title.oninput=()=>e.title=title.value;
  const amount=el('input','md:col-span-4 rounded border px-3 py-2');amount.type='number';amount.min='0';amount.placeholder='مبلغ تومان';amount.value=e.amount||'';amount.oninput=()=>{e.amount=Math.max(0,Number(amount.value||0));refresh()};
  const remove=el('button','text-light-error','حذف');remove.type='button';remove.onclick=()=>{state.expenses.splice(i,1);renderExpenses();refresh()};
  row.append(title,amount,remove);expenseList.appendChild(row);
 })};
 const refresh=()=>{
  body.replaceChildren();let goods=0,specificTotal=0;
  state.lines.forEach((l,i)=>{const v=state.variants.find(x=>x.variant_id===l.variant_id);const net=Math.max(0,l.qty*l.price-l.discount);goods+=net;specificTotal+=l.specific;
   const tr=el('tr');[v?v.product_name+' — '+v.variant_title:'کالا',String(l.qty),money(l.price),money(l.discount),money(l.specific),money(net+l.specific)].forEach(t=>tr.appendChild(el('td','px-3 py-3 text-sm',t)));
   const td=el('td','px-3 py-3');const rm=el('button','text-light-error','حذف');rm.type='button';rm.onclick=()=>{state.lines.splice(i,1);refresh()};td.appendChild(rm);tr.appendChild(td);body.appendChild(tr);
  });
  const shared=state.expenses.reduce((s,x)=>s+x.amount,0),total=goods+specificTotal+shared,payment=Number(paid.value||0);
  if($('vr-purchase-goods'))$('vr-purchase-goods').textContent=money(goods);
  if($('vr-purchase-extra'))$('vr-purchase-extra').textContent=money(specificTotal+shared);
  if($('vr-purchase-total'))$('vr-purchase-total').textContent=money(total);
  if(balance)balance.textContent=money(Math.max(0,total-payment));
 };
 const init=async()=>{try{
  api=await apiReady();try{await refreshPurchaseHistory()}catch(historyError){historyStatus.textContent=historyError.message||'تاریخچه خرید بارگذاری نشد'}const results=await Promise.all([api.get_suppliers(),api.get_variants(),api.get_accounts()]);
  if(!results[0]?.ok||!results[1]?.ok)throw Error(results[0]?.error||results[1]?.error||'فهرست تأمین‌کنندگان یا کالاها دریافت نشد');
  state.variants=Array.isArray(results[1].items)?results[1].items:[];
  if(account)account.replaceChildren();if(account&&results[2]?.ok)results[2].items.filter(x=>x.is_active).forEach(x=>{const o=el('option','',x.account_name+' — '+money(window.VeragMoney.fromMinor(x.balance_minor)));o.value=x.id;account.appendChild(o)});
  supplier.replaceChildren();results[0].items.forEach(x=>{const o=el('option','',x.display_name);o.value=x.id;supplier.appendChild(o)});
  variant.replaceChildren();state.variants.forEach(x=>{const o=el('option','',x.product_name+' — '+x.variant_title);o.value=x.variant_id;variant.appendChild(o)});
  if(!results[2]?.ok)status.textContent='فهرست حساب‌ها بارگذاری نشد؛ می‌توانید فاکتور را بدون پرداخت ثبت کنید.';
  const d=new Date();date.value=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');number.value='PUR-'+d.getFullYear()+'-'+String(d.getTime());const setPurchasePrice=()=>{const v=state.variants.find(x=>x.variant_id===Number(variant.value));if(v)price.value=String(window.VeragMoney.fromMinor(v.purchase_price_minor))};variant.onchange=setPurchasePrice;setPurchasePrice();
  add.onclick=()=>{const l={variant_id:Number(variant.value),qty:Number(qty.value),price:Number(price.value),discount:Number(discount.value||0),specific:Number(specific.value||0)};
   if(!l.variant_id||l.qty<=0||l.price<0||l.discount<0||l.specific<0){status.textContent='مقادیر ردیف خرید معتبر نیست.';return}
   state.lines.push(l);refresh();status.textContent=''};
  addExpense.onclick=()=>{state.expenses.push({title:'',amount:0});renderExpenses()};
  paid.oninput=refresh;
  submit.onclick=async()=>{if(!state.lines.length){status.textContent='حداقل یک ردیف کالا اضافه کنید.';return}
   const total=state.lines.reduce((s,l)=>s+l.qty*l.price-l.discount+l.specific,0)+state.expenses.reduce((s,e)=>s+e.amount,0),payment=Number(paid.value||0);
   if(payment<0||payment>total){status.textContent='مبلغ پرداختی از جمع فاکتور بیشتر است.';return}
   if(payment>0&&!account?.value){status.textContent='برای ثبت پرداخت، ابتدا یک حساب صندوق یا بانک ایجاد کنید.';return}
   if(!supplier.value){status.textContent='ابتدا تأمین‌کننده را انتخاب کنید.';return}
   if(state.expenses.some(e=>!e.title.trim()||e.amount<=0)){status.textContent='عنوان و مبلغ هزینه‌های مشترک را تکمیل یا ردیف خالی را حذف کنید.';return}
   const payload={document_number:number.value.trim(),supplier_id:Number(supplier.value),document_date:date.value,currency_code:'IRR',paid_minor:rial(payment),account_id:payment>0?Number(account.value):null,lines:state.lines.map(l=>({variant_id:l.variant_id,quantity_micros:Math.round(l.qty*1000000),unit_cost_minor:rial(l.price),discount_minor:rial(l.discount),specific_expense_minor:rial(l.specific)})),shared_expenses:state.expenses.map(e=>({title:e.title.trim(),amount_minor:rial(e.amount)}))};
   submit.disabled=true;try{const r=await api.post_purchase(payload);if(!r.ok)throw Error(r.error);status.textContent='فاکتور خرید ثبت شد. شناسه: '+r.document_id;status.className='text-sm text-success';state.lines=[];state.expenses=[];renderExpenses();refresh();try{await refreshPurchaseHistory()}catch(historyError){historyStatus.textContent=historyError.message||'تاریخچه خرید به‌روزرسانی نشد'}}catch(e){status.textContent=e.message||'ثبت خرید ناموفق بود';status.className='text-sm text-light-error'}finally{submit.disabled=false}
  };
  renderExpenses();refresh();
 }catch(e){status.textContent='اتصال به هسته نرم‌افزار برقرار نشد: '+(e.message||e)}};
 init();
})();
