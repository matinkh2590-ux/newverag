(()=> {
 const route=(path,hash='')=>'../../screens/'+path+hash;
 const menus={
  'داشبورد':[['نمای کلی','dashboard/Dashboard.html'],['هشدارها','dashboard/Dashboard.html#alerts'],['فعالیت‌های اخیر','dashboard/Dashboard.html#activity']],
  'فروش':[['ثبت فروش جدید','new-sale/NewSaleAndBarcode.html'],['فاکتورها و مرجوعی‌ها','sales-history/SalesInvoicesAndReturns.html']],
  'کالا و موجودی':[['فهرست کالاها','products-inventory/ProductsAndInventory.html#tab-products'],['دسته‌بندی‌ها','products-inventory/ProductsAndInventory.html#tab-categories'],['تنوع کالاها','products-inventory/ProductsAndInventory.html#tab-variants'],['مدیریت بارکد','products-inventory/ProductsAndInventory.html#tab-barcodes'],['انبارها','products-inventory/ProductsAndInventory.html#tab-warehouses'],['گردش موجودی','products-inventory/ProductsAndInventory.html#tab-movements']],
  'خرید و تأمین':[['ثبت خرید','purchasing/PurchasingAndSuppliers.html#tab-new-purchase'],['تاریخچه خرید','purchasing/PurchasingAndSuppliers.html#tab-purchase-list'],['مرجوعی خرید','purchasing/PurchasingAndSuppliers.html#tab-purchase-return']],
  'اشخاص':[['مشتریان','parties/PartiesAndLedger.html#tab-customers'],['تأمین‌کنندگان','parties/PartiesAndLedger.html#tab-suppliers'],['دفتر حساب اشخاص','parties/PartiesAndLedger.html#tab-ledger']],
  'مالی و حسابداری':[['نمای کلی مالی','finance/FinanceAndAccounting.html#tab-overview'],['حساب‌ها','finance/FinanceAndAccounting.html#tab-accounts'],['دریافت و پرداخت','finance/FinanceAndAccounting.html#tab-receipts-payments'],['درآمد و هزینه','finance/FinanceAndAccounting.html#tab-income-expense'],['بدهی و مطالبات','finance/FinanceAndAccounting.html#tab-debts-receivables']],
  'گزارش‌ها':[['فروش','reports/ReportsAndAnalytics.html#rep-sales'],['سود و زیان','reports/ReportsAndAnalytics.html#rep-pnl'],['هزینه‌ها','reports/ReportsAndAnalytics.html#rep-expenses'],['موجودی','reports/ReportsAndAnalytics.html#rep-inventory'],['عملکرد کالا','reports/ReportsAndAnalytics.html#rep-products'],['اشخاص','reports/ReportsAndAnalytics.html#rep-parties']],
  'تنظیمات':[['نام کسب‌وکار و اطلاعات نمایش','settings-backup/SettingsAndBackup.html#profile-settings'],['ظاهر و اندازه قلم','settings-backup/SettingsAndBackup.html#appearance'],['واحد پول','settings-backup/SettingsAndBackup.html#currency'],['پشتیبان‌گیری و بازیابی','settings-backup/SettingsAndBackup.html#backup'],['اشتراک و فعال‌سازی','settings-advanced/SettingsAndActivation.html#set-subscription']]
 };
 const labelOf=group=>{const node=group.querySelector(':scope > a, :scope > button');const span=node?.querySelector('span.flex.items-center > span:not(.material-symbols-outlined), span:first-child > span:not(.material-symbols-outlined)');return (span?.textContent||node?.textContent||'').trim().replace(/\s+/g,' ')};
 const initSidebar=()=>{
  document.querySelectorAll('.nav-group').forEach(group=>{
   const original=group.querySelector(':scope > a, :scope > button');if(!original)return;
   const label=labelOf(group);const items=menus[label];if(!items)return;
   let trigger=original;
   if(original.tagName==='A'){
    trigger=document.createElement('button');trigger.type='button';trigger.className=original.className;trigger.innerHTML=original.innerHTML;original.replaceWith(trigger);
   }
   trigger.type='button';trigger.setAttribute('aria-haspopup','true');
   let children=group.querySelector(':scope > .nav-children, :scope > div.mt-gutter-xs');
   if(!children){children=document.createElement('div');children.className='nav-children';group.appendChild(children)}
   children.replaceChildren();
   items.forEach(([text,path])=>{const a=document.createElement('a');a.href=route(path.split('#')[0],path.includes('#')?'#'+path.split('#')[1]:'');a.textContent=text;a.className='text-on-sidebar-muted hover:text-on-sidebar hover:bg-sidebar-hover';if(a.href===window.location.href||window.location.href.endsWith(path.split('#')[1]||'__none__'))a.setAttribute('aria-current','page');children.appendChild(a)});
   children.hidden=true;trigger.setAttribute('aria-expanded','false');
   const icon=trigger.querySelector('.material-symbols-outlined:last-child');if(icon)icon.textContent='expand_more';
   trigger.addEventListener('click',()=>{
    const open=children.hidden;children.hidden=!open;trigger.setAttribute('aria-expanded',String(open));
    const i=trigger.querySelector('.material-symbols-outlined:last-child');if(i)i.textContent=open?'expand_less':'expand_more';
   });
  });
  const sidebar=document.getElementById('app-sidebar');
  const collapse=sidebar?.querySelector('button[aria-label*="منو"]');
  if(sidebar&&collapse)collapse.addEventListener('click',()=>{
   const collapsed=sidebar.classList.toggle('verag-sidebar-collapsed');
   sidebar.style.width=collapsed?'72px':'256px';sidebar.style.minWidth=collapsed?'72px':'256px';sidebar.style.flexBasis=collapsed?'72px':'256px';
   sidebar.querySelectorAll('.sidebar-label, .sidebar-brand-label, .nav-group > button > span:first-child > span:not(.material-symbols-outlined)').forEach(label=>label.hidden=collapsed);
   sidebar.querySelectorAll('.nav-group > .nav-children, .nav-group > div.mt-gutter-xs').forEach(children=>{children.hidden=true});
   sidebar.querySelectorAll('.nav-group > button').forEach(button=>button.setAttribute('aria-expanded','false'));
   collapse.setAttribute('aria-expanded',String(!collapsed));
  });
 };
 initSidebar();
 const applyTheme=mode=>{
  const dark=mode==='dark'||(mode==='system'&&window.matchMedia?.('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark',!!dark);document.documentElement.classList.toggle('light',!dark);
  document.documentElement.dataset.themeMode=mode;
  const icon=document.getElementById('theme-icon');if(icon)icon.textContent=dark?'light_mode':'dark_mode';
 };
 const applyFontScale=scale=>{document.documentElement.dataset.fontScale=['small','medium','large'].includes(scale)?scale:'medium'};
 const currencyUnit=()=>document.documentElement.dataset.currencyUnit==='rial'?'rial':'toman';
 window.VeragMoney={
  setUnit(unit){document.documentElement.dataset.currencyUnit=unit==='rial'?'rial':'toman';this.refreshLabels()},
  suffix(){return currencyUnit()==='rial'?'ریال':'تومان'},
  fromMinor(value){return Math.round((Number(value)||0)/(currencyUnit()==='toman'?10:1))},
  toMinor(value){return Math.round((Number(value)||0)*(currencyUnit()==='toman'?10:1))},
  formatMinor(value){return new Intl.NumberFormat('fa-IR').format(this.fromMinor(value))+' '+this.suffix()},
  formatDisplay(value){return new Intl.NumberFormat('fa-IR').format(Math.round(Number(value)||0))+' '+this.suffix()},
  refreshLabels(root=document.body){const suffix=this.suffix();if(root?.nodeType===3){const current=root.nodeValue||'';const next=current.replace(/تومان|ریال/g,suffix);if(next!==current)root.nodeValue=next;return}const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;while((n=walker.nextNode())){const current=n.nodeValue||'';if(/تومان|ریال/.test(current)){const next=current.replace(/تومان|ریال/g,suffix);if(next!==current)n.nodeValue=next}}root.querySelectorAll?.('input[placeholder],textarea[placeholder],input[aria-label]').forEach(x=>{if(/تومان|ریال/.test(x.placeholder)){const next=x.placeholder.replace(/تومان|ریال/g,suffix);if(next!==x.placeholder)x.placeholder=next}const label=x.getAttribute('aria-label')||'';if(/تومان|ریال/.test(label)){const next=label.replace(/تومان|ریال/g,suffix);if(next!==label)x.setAttribute('aria-label',next)}})}
 };
 const applyHashTab=()=>{const id=decodeURIComponent(location.hash.slice(1));if(!id)return;const targets=[...document.querySelectorAll('[data-tab-target="'+CSS.escape(id)+'"]')];const target=targets.find(x=>!x.closest('#app-sidebar'))||targets[0];if(target)target.click()};
 if(location.hash)window.addEventListener('DOMContentLoaded',()=>setTimeout(applyHashTab,0),{once:true});
 if(document.body&&window.MutationObserver)new MutationObserver(records=>records.forEach(record=>record.addedNodes.forEach(node=>{if(node.nodeType===1||node.nodeType===3)window.VeragMoney?.refreshLabels(node)}))).observe(document.body,{subtree:true,childList:true});
 const ready=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true})});
 ready().then(async api=>{
  try{
   const [profileResult,settingsResult]=await Promise.all([api.get_business_profile(),api.get_app_settings()]);
   if(profileResult?.ok&&profileResult.profile?.business_name){
    const businessName=profileResult.profile.business_name;
    document.querySelectorAll('[data-business-name]').forEach(node=>node.textContent=businessName);
    const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;
    while((node=walker.nextNode()))if(!node.parentElement?.closest('script,style,input,textarea') )node.nodeValue=(node.nodeValue||'').replace(/فروشگاه پوشاک سپهر|فروشگاه سپهر/g,businessName);
   }
   if(settingsResult?.ok){const settings=settingsResult.settings||{};applyTheme(settings.theme_mode||'light');applyFontScale(settings.font_scale||'medium');window.VeragMoney.setUnit(settings.display_unit||'toman')}
   const toggle=document.getElementById('theme-toggle-btn');
   if(toggle)toggle.addEventListener('click',async()=>{const mode=document.documentElement.classList.contains('dark')?'light':'dark';applyTheme(mode);try{const saved=await api.save_app_setting('theme_mode',mode);if(!saved?.ok)throw Error(saved?.error||'ذخیره پوسته ناموفق بود')}catch(_){applyTheme(mode==='dark'?'light':'dark')}});
  }catch(_){}
 }).catch(()=>{});
})();