(()=> {
 const main=document.querySelector('main');if(!main)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>new Intl.NumberFormat('fa-IR').format(Math.round((n||0)/10))+' تومان';
 const qty=n=>new Intl.NumberFormat('fa-IR',{maximumFractionDigits:3}).format((n||0)/1000000);
 const now=new Date(),today=[now.getFullYear(),String(now.getMonth()+1).padStart(2,'0'),String(now.getDate()).padStart(2,'0')].join('-'),month=today.slice(0,8)+'01';
 const filter=main.querySelector('div.rounded-md.bg-light-surface-container-lowest');
 const dates=filter?filter.querySelectorAll('input'):[];const start=dates[0],end=dates[1];
 if(start){start.type='date';start.id='vr-report-start';start.value=month}
 if(end){end.type='date';end.id='vr-report-end';end.value=today}
 const apply=filter?Array.from(filter.querySelectorAll('button')).find(x=>(x.textContent||'').includes('اعمال فیلتر')):null;
 const branchSelect=filter?.querySelector('select');if(branchSelect)branchSelect.hidden=true;
 const exportButtons=filter?Array.from(filter.querySelectorAll('button')).filter(x=>x!==apply):[];
 const excelButton=exportButtons.find(x=>(x.textContent||'').includes('اکسل'));
 const printButton=exportButtons.find(x=>(x.textContent||'').includes('پی‌دی‌اف'));
 if(excelButton){excelButton.hidden=true;excelButton.title='خروجی اکسل هنوز آماده نیست و برای جلوگیری از نمایش کنترل غیرعملیاتی پنهان شده است.'}
 if(filter)filter.classList.add('verag-no-print');
 if(printButton){printButton.disabled=false;printButton.title='چاپ گزارش یا ذخیره به‌صورت PDF';printButton.addEventListener('click',()=>window.print())}
 const badge=main.querySelector('span.bg-info-container');if(badge)badge.textContent='گزارش‌ها بر اساس اسناد واقعی ثبت‌شده';
 const panels=['rep-sales','rep-pnl','rep-expenses','rep-inventory','rep-products','rep-parties'].map(id=>document.getElementById(id));
 panels.forEach(panel=>{if(panel)panel.replaceChildren(el('p','text-sm text-light-on-surface-variant','در حال دریافت اطلاعات ثبت‌شده…'))});
 const card=(label,value)=>{const x=el('div','rounded-md border bg-light-surface-container-lowest dark:bg-dark-surface-container p-gutter-lg flex flex-col gap-1');x.append(el('span','text-sm text-light-on-surface-variant',label),el('strong','text-xl tabular-nums',value));return x};
 const metrics=(items)=>{const g=el('div','grid grid-cols-1 md:grid-cols-3 gap-gutter-md');items.forEach(([l,v])=>g.appendChild(card(l,v)));return g};
 const table=(headers,rows)=>{const wrap=el('div','w-full overflow-x-auto rounded border');const t=el('table','w-full text-right border-collapse');const h=el('thead','bg-light-surface-container-low dark:bg-dark-surface-container-high');const hr=el('tr','');headers.forEach(x=>hr.appendChild(el('th','px-3 py-2 text-xs',x)));h.appendChild(hr);t.appendChild(h);const b=el('tbody','');rows.forEach(row=>{const tr=el('tr','border-t');row.forEach(x=>tr.appendChild(el('td','px-3 py-2 text-sm',String(x??'—'))));b.appendChild(tr)});t.appendChild(b);wrap.appendChild(t);return wrap};
 const replace=(section,title,content)=>{if(!section)return;const h=section.querySelector('h2')||section.querySelector('h3');section.replaceChildren();if(title)section.appendChild(el('h2','font-headline text-headline-sm',title));section.appendChild(content)};
 let api;
 const refresh=async()=>{if(!start?.value||!end?.value||start.value>end.value)throw Error('بازه تاریخ معتبر نیست.');const [r,i,e,p]=await Promise.all([api.get_reports(start.value,end.value,'IRR'),api.get_inventory_report(),api.get_expense_history(),api.get_party_balances()]);if(!r.ok||!i.ok||!e.ok||!p.ok)throw Error(r.error||i.error||e.error||p.error);
  const s=r.sales,f=r.financial,b=r.purchases;
  replace(panels[0],'گزارش فروش',metrics([['فروش ثبت‌شده',money(s.gross_sales_minor)],['مرجوعی فروش',money(s.refund_minor)],['فروش خالص',money(s.net_sales_minor)],['تعداد فاکتور',String(s.document_count)],['تعداد فروش',qty(s.units_sold_micros)],['تعداد مرجوعی',qty(s.units_returned_micros)]]));
  replace(panels[1],'سود و زیان',metrics([['درآمد خالص',money(f.net_revenue_minor)],['بهای تمام‌شده خالص',money(f.cogs_minor)],['هزینه جاری',money(f.expenses_minor)],['اختلاف مرجوعی خرید',money(f.purchase_return_variance_minor)],['کسری موجودی',money(f.inventory_loss_minor)],['افزایش اصلاحی موجودی',money(f.inventory_gain_minor)],['سود خالص',money(f.net_profit_minor)],['ارزش فعلی موجودی',money(f.inventory_value_minor)]]));
  const expenseRows=e.items.filter(x=>x.occurred_at.slice(0,10)>=start.value&&x.occurred_at.slice(0,10)<=end.value).map(x=>[x.occurred_at.slice(0,10),x.description,money(x.amount_minor)]);replace(panels[2],'هزینه‌های ثبت‌شده',table(['تاریخ','شرح','مبلغ'],expenseRows));
  const invRows=i.items.map(x=>[x.product_name+' — '+x.variant_title,qty(x.quantity_micros),money(x.average_cost_minor),money(x.inventory_value_minor)]);replace(panels[3],'وضعیت فعلی موجودی',metrics([['تعداد تنوع',String(i.summary.variant_count)],['مقدار موجودی',qty(i.summary.quantity_micros)],['ارزش موجودی',money(i.summary.inventory_value_minor)]]));panels[3].appendChild(table(['کالا و تنوع','موجودی','میانگین بهای واحد','ارزش موجودی'],invRows));
  const topRows=r.top_products.map(x=>[x.product_name+' — '+x.variant_title,qty(x.quantity_sold_micros),money(x.sales_minor),money(x.cogs_minor)]);replace(panels[4],'عملکرد کالاها در بازه',table(['کالا و تنوع','تعداد فروخته‌شده','فروش','بهای تمام‌شده'],topRows));
  const partyRows=p.items.map(x=>[x.display_name,x.party_type,money(x.customer_balance_minor),money(x.supplier_balance_minor)]).filter(row=>row[2]!=='۰ تومان'||row[3]!=='۰ تومان');replace(panels[5],'مانده اشخاص',table(['شخص','نوع','طلب از مشتری','بدهی به تأمین‌کننده'],partyRows));
 };
 const init=async()=>{try{api=await apiReady();if(apply)apply.onclick=async()=>{apply.disabled=true;try{await refresh()}catch(e){const n=el('p','text-sm text-light-error',e.message);panels[0]?.prepend(n)}finally{apply.disabled=false}};await refresh()}catch(e){panels[0]?.prepend(el('p','text-sm text-light-error','گزارش‌ها بارگذاری نشدند: '+(e.message||e)))}};
 init();
})();
