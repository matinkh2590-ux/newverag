(()=> {
 const tab=document.getElementById('tab-returns');if(!tab)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>new Intl.NumberFormat('fa-IR').format(Math.round((n||0)/10))+' تومان';
 const card=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 card.appendChild(el('h2','font-headline text-headline-sm','ثبت مرجوعی فروش'));
 const grid=el('div','grid grid-cols-1 md:grid-cols-3 gap-3');
 const sale=el('select','w-full rounded border px-3 py-2'),line=el('select','w-full rounded border px-3 py-2');
 const qty=el('input','w-full rounded border px-3 py-2');qty.type='number';qty.min='0.001';qty.step='0.001';qty.value='1';
 const labels=[['فاکتور فروش مرجع',sale],['کالای قابل مرجوعی',line],['تعداد مرجوعی',qty]];
 labels.forEach(([t,x])=>{const l=el('label','flex flex-col gap-1');l.append(el('span','text-sm',t),x);grid.appendChild(l)});
 card.appendChild(grid);
 const restockLabel=el('label','flex items-center gap-2 text-sm');const restock=el('input');restock.type='checkbox';restock.checked=true;restockLabel.append(restock,el('span','','کالا سالم و قابل بازگشت به موجودی است'));card.appendChild(restockLabel);
 card.appendChild(el('p','text-xs text-light-on-surface-variant','در صورت غیرفعال‌کردن این گزینه، مبلغ مرجوعی ثبت می‌شود اما موجودی و بهای تمام‌شده انبار افزایش نمی‌یابد.'));
 const status=el('p','text-sm');status.setAttribute('role','status');card.appendChild(status);
 const submit=el('button','self-start rounded bg-light-primary text-light-on-primary px-4 py-2','ثبت مرجوعی فروش');submit.type='button';card.appendChild(submit);
 const history=el('div','flex flex-col gap-2');card.appendChild(el('h3','font-title text-title-md','سوابق مرجوعی فروش'));card.appendChild(history);
 tab.replaceChildren(card);
 const invoiceTab=document.getElementById('tab-invoices');
 const invoiceBody=invoiceTab?.querySelector('table tbody');
 const invoiceSearch=invoiceTab?.querySelector('input[type="search"]');
 const detail=invoiceTab?.querySelector('div.lg\\:col-span-5');
 if(invoiceBody)invoiceBody.replaceChildren();
 if(detail){detail.hidden=false;detail.replaceChildren(el('p','text-sm text-light-on-surface-variant','برای مشاهده جزئیات، یک فاکتور را انتخاب کنید.'))}
 const oldModal=document.getElementById('return-modal');if(oldModal)oldModal.hidden=true;
 const openModal=document.getElementById('open-return-modal-btn');if(openModal)openModal.remove();
 let api,lines=[],salesDocuments=[];
 const renderHistory=items=>{history.replaceChildren();if(!items.length){history.appendChild(el('p','text-sm text-light-on-surface-variant','هنوز مرجوعی فروشی ثبت نشده است.'));return}items.forEach(x=>history.appendChild(el('div','rounded border p-2 text-sm',x.document_number+' | فاکتور '+x.sale_number+' | '+(x.customer_name||'مشتری گذری')+' | بازپرداخت '+money(x.refund_total_minor))))};
 const renderInvoiceRows=()=>{
  if(!invoiceBody)return;
  invoiceBody.replaceChildren();
  const term=(invoiceSearch?.value||'').trim().toLocaleLowerCase();
  const rows=salesDocuments.filter(d=>!term||[d.document_number,d.customer_name||'',d.document_date].some(v=>String(v).toLocaleLowerCase().includes(term)));
  if(!rows.length){const tr=el('tr','');const td=el('td','px-3 py-4 text-sm text-light-on-surface-variant','فاکتوری برای نمایش پیدا نشد.');td.colSpan=5;tr.appendChild(td);invoiceBody.appendChild(tr);return}
  rows.forEach(d=>{
   const tr=el('tr','border-t hover:bg-light-surface-container-low/60');
   [d.document_number,d.document_date,d.customer_name||'مشتری گذری',money(d.total_minor)].forEach(value=>tr.appendChild(el('td','px-gutter-md py-gutter-sm text-sm',value)));
   const action=el('td','px-gutter-md py-gutter-sm');
   const open=el('button','rounded border px-3 py-1 text-xs','جزئیات');open.type='button';
   open.onclick=()=>showInvoiceDetails(d);
   action.appendChild(open);tr.appendChild(action);invoiceBody.appendChild(tr);
  });
 };
 const showInvoiceDetails=async document=>{
  if(!detail)return;
  detail.replaceChildren(el('h2','font-headline text-headline-sm','فاکتور '+document.document_number),el('p','text-sm text-light-on-surface-variant','تاریخ: '+document.document_date+' | مشتری: '+(document.customer_name||'مشتری گذری')),el('p','text-sm','مبلغ کل: '+money(document.total_minor)));
  const loading=el('p','text-sm text-light-on-surface-variant','در حال دریافت اقلام فاکتور…');detail.appendChild(loading);
  try{
   const result=await api.get_sales_returnable_lines(document.id);
   if(!result.ok)throw Error(result.error||'دریافت جزئیات فاکتور ناموفق بود');
   loading.remove();
   if(!result.items.length)detail.appendChild(el('p','text-sm text-light-on-surface-variant','اقلام قابل مرجوعی برای این فاکتور باقی نمانده است.'));
   result.items.forEach(item=>detail.appendChild(el('div','rounded border p-2 text-sm flex justify-between gap-3',item.product_name+' — '+item.variant_title+' | '+(item.quantity_micros/1000000)+' عدد | '+money(item.line_total_minor))));
   const returnButton=el('button','self-start rounded border border-light-error/50 text-light-error px-3 py-1.5 text-sm','ثبت مرجوعی این فاکتور');returnButton.type='button';
   returnButton.onclick=()=>{document.querySelector('[data-tab-target="tab-returns"]')?.click();sale.value=String(document.id);sale.dispatchEvent(new Event('change',{bubbles:true}))};
   detail.appendChild(returnButton);
  }catch(error){loading.textContent=error.message||'دریافت جزئیات فاکتور ناموفق بود';loading.className='text-sm text-light-error'}
 };
 const init=async()=>{try{
  api=await apiReady();const [docs,returns]=await Promise.all([api.get_sales_history(),api.get_sales_return_history()]);
  if(!docs.ok)throw Error(docs.error);sale.replaceChildren();sale.appendChild(el('option','','انتخاب فاکتور فروش'));docs.items.forEach(d=>{const o=el('option','',d.document_number+' — '+(d.customer_name||'مشتری گذری')+' — '+money(d.total_minor));o.value=d.id;sale.appendChild(o)});
  renderHistory(returns.ok?returns.items:[]);
  salesDocuments=docs.items||[];renderInvoiceRows();if(invoiceSearch)invoiceSearch.addEventListener('input',renderInvoiceRows);
  sale.onchange=async()=>{line.replaceChildren();lines=[];if(!sale.value)return;const r=await api.get_sales_returnable_lines(Number(sale.value));if(!r.ok){status.textContent=r.error;return}lines=r.items;line.appendChild(el('option','','انتخاب کالا'));lines.forEach(x=>{const o=el('option','',x.product_name+' — '+x.variant_title+' | مانده قابل مرجوعی '+(x.available_quantity_micros/1000000));o.value=x.sales_line_id;line.appendChild(o)})};
  submit.onclick=async()=>{const selected=lines.find(x=>x.sales_line_id===Number(line.value)),count=Number(qty.value);if(!sale.value||!selected||count<=0||Math.round(count*1000000)>selected.available_quantity_micros){status.textContent='فاکتور، کالا یا تعداد مرجوعی معتبر نیست.';return}
   const d=new Date(),localDate=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');const payload={sale_id:Number(sale.value),document_number:'SR-'+d.getFullYear()+'-'+String(d.getTime()),document_date:localDate,lines:[{sales_line_id:selected.sales_line_id,quantity_micros:Math.round(count*1000000),restockable:restock.checked}]};
   submit.disabled=true;try{const r=await api.post_sales_return(payload);if(!r.ok)throw Error(r.error);status.textContent='مرجوعی فروش ثبت شد؛ شناسه: '+r.return_id;status.className='text-sm text-success';const refreshed=await api.get_sales_return_history();renderHistory(refreshed.items||[]);await sale.onchange()}catch(e){status.textContent=e.message||'ثبت مرجوعی ناموفق بود';status.className='text-sm text-light-error'}finally{submit.disabled=false}
  };
 }catch(e){status.textContent='اتصال به هسته نرم‌افزار برقرار نشد: '+(e.message||e)}};
 init();
})();
