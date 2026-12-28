(()=> {
 const section=document.getElementById('tab-purchase-return');if(!section)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>new Intl.NumberFormat('fa-IR').format(Math.round((n||0)/10))+' تومان';
 const card=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 card.appendChild(el('h2','font-headline text-headline-sm','ثبت مرجوعی خرید به تأمین‌کننده'));
 const grid=el('div','grid grid-cols-1 md:grid-cols-3 gap-3');
 const purchase=el('select','w-full rounded border px-3 py-2');const line=el('select','w-full rounded border px-3 py-2');
 const qty=el('input','w-full rounded border px-3 py-2');qty.type='number';qty.min='0.001';qty.step='0.001';qty.value='1';
 const labels=[['فاکتور خرید مرجع',purchase],['کالای قابل مرجوعی',line],['تعداد مرجوعی',qty]];
 labels.forEach(([t,x])=>{const l=el('label','flex flex-col gap-1');l.append(el('span','text-sm',t),x);grid.appendChild(l)});
 card.appendChild(grid);
 const status=el('p','text-sm');status.setAttribute('role','status');card.appendChild(status);
 const submit=el('button','self-start rounded bg-light-primary text-light-on-primary px-4 py-2','ثبت مرجوعی خرید');submit.type='button';card.appendChild(submit);
 const history=el('div','flex flex-col gap-2');card.appendChild(el('h3','font-title text-title-md','سوابق مرجوعی خرید'));card.appendChild(history);
 section.replaceChildren(card);
 let api,lines=[];
 const init=async()=>{try{
  api=await apiReady();const [docs,returns]=await Promise.all([api.get_purchase_history(),api.get_purchase_return_history()]);
  if(!docs.ok)throw Error(docs.error);purchase.replaceChildren();purchase.appendChild(el('option','','انتخاب فاکتور خرید'));docs.items.forEach(d=>{const o=el('option','',d.document_number+' — '+d.supplier_name+' — '+money(d.total_minor));o.value=d.id;purchase.appendChild(o)});
  const renderHistory=items=>{history.replaceChildren();if(!items.length){history.appendChild(el('p','text-sm text-light-on-surface-variant','هنوز مرجوعی خریدی ثبت نشده است.'));return}items.forEach(x=>history.appendChild(el('div','rounded border p-2 text-sm',x.document_number+' | فاکتور '+x.purchase_number+' | '+x.supplier_name+' | اعتبار '+money(x.total_credit_minor))))};
  renderHistory(returns.ok?returns.items:[]);
  purchase.onchange=async()=>{line.replaceChildren();lines=[];if(!purchase.value)return;const r=await api.get_purchase_returnable_lines(Number(purchase.value));if(!r.ok){status.textContent=r.error;return}lines=r.items;line.appendChild(el('option','','انتخاب کالا'));lines.forEach(x=>{const o=el('option','',x.product_name+' — '+x.variant_title+' | مانده قابل مرجوعی '+(x.available_quantity_micros/1000000));o.value=x.purchase_line_id;line.appendChild(o)});};
  submit.onclick=async()=>{const selected=lines.find(x=>x.purchase_line_id===Number(line.value)),count=Number(qty.value);if(!purchase.value||!selected||count<=0||Math.round(count*1000000)>selected.available_quantity_micros){status.textContent='فاکتور، کالا یا تعداد مرجوعی معتبر نیست.';return}
   const d=new Date(),localDate=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');const payload={purchase_id:Number(purchase.value),document_number:'PR-'+d.getFullYear()+'-'+String(d.getTime()),document_date:localDate,lines:[{purchase_line_id:selected.purchase_line_id,quantity_micros:Math.round(count*1000000)}]};
   submit.disabled=true;try{const r=await api.post_purchase_return(payload);if(!r.ok)throw Error(r.error);status.textContent='مرجوعی خرید ثبت شد؛ شناسه: '+r.return_id;status.className='text-sm text-success';const refreshed=await api.get_purchase_return_history();renderHistory(refreshed.items||[]);await purchase.onchange()}catch(e){status.textContent=e.message||'ثبت مرجوعی ناموفق بود';status.className='text-sm text-light-error'}finally{submit.disabled=false}
  };
 }catch(e){status.textContent='اتصال به هسته نرم‌افزار برقرار نشد: '+(e.message||e)}};
 init();
})();
