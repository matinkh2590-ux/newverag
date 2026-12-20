(()=> {
 const main=document.querySelector('main');if(!main)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const money=n=>new Intl.NumberFormat('fa-IR').format(Math.round((n||0)/10))+' تومان';
 const now=new Date(),today=now.toISOString().slice(0,10),month=today.slice(0,8)+'01';
 const overview=document.getElementById('tab-overview'),income=document.getElementById('tab-income-expense'),debts=document.getElementById('tab-debts-receivables');
 const overviewPanel=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 overviewPanel.appendChild(el('h2','font-headline text-headline-sm','خلاصه مالی ثبت‌شده'));
 const metrics=el('div','grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3');overviewPanel.appendChild(metrics);
 const metric=(label)=>{const card=el('div','rounded border p-3 flex flex-col gap-1');card.append(el('span','text-sm text-light-on-surface-variant',label));const value=el('strong','text-xl tabular-nums','—');card.appendChild(value);metrics.appendChild(card);return value};
 const revenue=metric('درآمد خالص'),profit=metric('سود خالص'),expenses=metric('هزینه‌های جاری'),inventory=metric('ارزش موجودی');
 const period=el('p','text-xs text-light-on-surface-variant','بازه محاسبه: '+month+' تا '+today);overviewPanel.appendChild(period);
 if(overview){const old=overview.querySelector('div.grid.grid-cols-1.sm\\:grid-cols-2.xl\\:grid-cols-4');if(old)old.hidden=true;overview.insertBefore(overviewPanel,overview.firstChild)}
 const expensePanel=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 expensePanel.appendChild(el('h2','font-headline text-headline-sm','ثبت هزینه جاری'));
 const form=el('div','grid grid-cols-1 md:grid-cols-3 gap-3');
 const description=el('input','w-full rounded border px-3 py-2');description.placeholder='شرح هزینه، مانند اجاره یا برق';
 const amount=el('input','w-full rounded border px-3 py-2');amount.type='number';amount.min='1';amount.placeholder='مبلغ (تومان)';
 const date=el('input','w-full rounded border px-3 py-2');date.type='date';date.value=today;
 [[description,'شرح هزینه'],[amount,'مبلغ (تومان)'],[date,'تاریخ']].forEach(([x,t])=>{const l=el('label','flex flex-col gap-1');l.append(el('span','text-sm',t),x);form.appendChild(l)});
 expensePanel.appendChild(form);
 const status=el('p','text-sm');status.setAttribute('role','status');expensePanel.appendChild(status);
 const submit=el('button','self-start rounded bg-light-primary text-light-on-primary px-4 py-2','ثبت هزینه');submit.type='button';expensePanel.appendChild(submit);
 const history=el('div','flex flex-col gap-2');expensePanel.appendChild(el('h3','font-title text-title-md','سوابق هزینه‌های جاری'));expensePanel.appendChild(history);
 if(income)income.replaceChildren(expensePanel);
 const debtPanel=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');
 debtPanel.appendChild(el('h2','font-headline text-headline-sm','مانده حساب اشخاص'));
 const debtList=el('div','flex flex-col gap-2');debtPanel.appendChild(debtList);if(debts)debts.replaceChildren(debtPanel);
 const voucher=document.getElementById('open-voucher-modal-btn');if(voucher){voucher.disabled=true;voucher.title='ثبت دستی دریافت و پرداخت در حال تکمیل است.';voucher.textContent='ثبت دریافت / پرداخت — در حال تکمیل'}
 const expenseButton=document.getElementById('open-expense-modal-btn');if(expenseButton)expenseButton.onclick=()=>{document.querySelector('[data-tab-target="tab-income-expense"]')?.click();description.focus()};
 const renderHistory=items=>{history.replaceChildren();if(!items.length){history.appendChild(el('p','text-sm text-light-on-surface-variant','هزینه‌ای ثبت نشده است.'));return}items.forEach(x=>history.appendChild(el('div','rounded border p-2 text-sm flex justify-between gap-3',x.description+' | '+x.occurred_at.slice(0,10)+' | '+money(x.amount_minor))))};
 const init=async()=>{try{const api=await apiReady();
  const refresh=async()=>{const [s,e,p]=await Promise.all([api.get_financial_summary(month,today,'IRR'),api.get_expense_history(),api.get_party_balances()]);if(!s.ok)throw Error(s.error);const x=s.summary;revenue.textContent=money(x.net_revenue_minor);profit.textContent=money(x.net_profit_minor);expenses.textContent=money(x.expenses_minor);inventory.textContent=money(x.inventory_value_minor);renderHistory(e.ok?e.items:[]);debtList.replaceChildren();if(p.ok){p.items.forEach(q=>{const supplier=Number(q.supplier_balance_minor||0),customer=Number(q.customer_balance_minor||0);if(!supplier&&!customer)return;const text=(supplier?'بدهی به تأمین‌کننده: '+money(supplier):'')+(supplier&&customer?' | ':'')+(customer?'مطالبات از مشتری: '+money(customer):'');debtList.appendChild(el('div','rounded border p-2 text-sm',q.display_name+' — '+text))});if(!debtList.children.length)debtList.appendChild(el('p','text-sm text-light-on-surface-variant','مانده بازی برای اشخاص ثبت نشده است.'))}};
  await refresh();
  submit.onclick=async()=>{const n=Number(amount.value);if(!description.value.trim()||!Number.isFinite(n)||n<=0){status.textContent='شرح و مبلغ هزینه را به‌درستی وارد کنید.';return}submit.disabled=true;try{const r=await api.post_expense({amount_minor:Math.round(n*10),currency_code:'IRR',occurred_on:date.value,description:description.value.trim()});if(!r.ok)throw Error(r.error);status.textContent='هزینه ثبت شد. شناسه: '+r.expense_id;status.className='text-sm text-success';description.value='';amount.value='';await refresh()}catch(e){status.textContent=e.message||'ثبت هزینه ناموفق بود';status.className='text-sm text-light-error'}finally{submit.disabled=false}};
 }catch(e){status.textContent='اتصال به هسته مالی برقرار نشد: '+(e.message||e)}};
 init();
})();
