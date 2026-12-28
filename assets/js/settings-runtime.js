(()=> {
 const business=document.getElementById('set-business'),security=document.getElementById('set-security'),subscription=document.getElementById('set-subscription'),about=document.getElementById('set-about');
 if(!business&&!security&&!subscription&&!about)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
 const panel=title=>{const p=el('div','rounded-md bg-light-surface-container-lowest dark:bg-dark-surface-container border border-light-outline-variant/50 p-gutter-lg shadow-sm flex flex-col gap-3');p.appendChild(el('h2','font-headline text-headline-sm',title));return p};
 const field=(label,control)=>{const l=el('label','flex flex-col gap-1');l.append(el('span','text-sm',label),control);return l};
 const input=()=>{const x=el('input','w-full rounded border px-3 py-2');x.type='text';return x};
 const status=()=>el('p','text-sm');
 let api;
 const init=async()=>{try{api=await apiReady();
  if(business){const p=panel('اطلاعات کسب‌وکار');const name=input();const currency=el('select','w-full rounded border px-3 py-2');const option=el('option','','ریال ایران (نمایش تومان)');option.value='IRR';currency.appendChild(option);const save=el('button','self-start rounded bg-light-primary text-light-on-primary px-4 py-2','ذخیره اطلاعات');save.type='button';const message=status();p.append(field('نام کسب‌وکار',name),field('واحد پول حسابداری',currency),save,message);business.replaceChildren(p);const [profile,settings]=await Promise.all([api.get_business_profile(),api.get_app_settings()]);if(profile.ok){name.value=profile.profile.business_name||'';currency.value=profile.profile.currency_code||'IRR'}if(settings.ok&&settings.settings.business_occupation)p.appendChild(el('p','text-sm text-light-on-surface-variant','حوزه فعالیت انتخاب‌شده: '+settings.settings.business_occupation));save.onclick=async()=>{if(!name.value.trim()){message.textContent='نام کسب‌وکار الزامی است.';return}save.disabled=true;try{const r=await api.save_business_profile({business_name:name.value.trim(),currency_code:currency.value});if(!r.ok)throw Error(r.error);message.textContent='اطلاعات ذخیره شد.';message.className='text-sm text-success'}catch(e){message.textContent=e.message||'ذخیره ناموفق بود';message.className='text-sm text-light-error'}finally{save.disabled=false}}}
  if(business){
   const p=panel('قیمت‌گذاری و سود هدف');
   const percent=input();percent.type='number';percent.min='0';percent.max='500';percent.step='0.1';percent.inputMode='decimal';
   const message=status();const save=el('button','self-start rounded bg-light-primary text-light-on-primary px-4 py-2','ذخیره درصد سود هدف');save.type='button';
   p.append(field('درصد سود هدف روی بهای میانگین موجودی (Markup)',percent),el('p','text-xs text-light-on-surface-variant','این درصد روی بهای میانگین موزون هر تنوع اعمال می‌شود. مقدار صفر یعنی قیمت‌گذاری خودکار غیرفعال است. قیمت پیشنهادی در فروش قابل ویرایش است و قیمت پایه کالا را تغییر نمی‌دهد.'),save,message);
   business.appendChild(p);
   const result=await api.get_app_settings();if(!result.ok)throw Error(result.error||'بارگذاری تنظیمات قیمت‌گذاری ناموفق بود');
   percent.value=result.settings.target_profit_markup_percent??'0';
   save.onclick=async()=>{const value=Number(percent.value);if(!Number.isFinite(value)||value<0||value>500){message.textContent='درصد باید بین صفر تا ۵۰۰ باشد.';return}
    save.disabled=true;try{const r=await api.save_app_setting('target_profit_markup_percent',String(value));if(!r.ok)throw Error(r.error);message.textContent='درصد سود هدف ذخیره شد.';message.className='text-sm text-success'}catch(e){message.textContent=e.message||'ذخیره ناموفق بود';message.className='text-sm text-light-error'}finally{save.disabled=false}}
  }
  if(security){const p=panel('امنیت و محل نگهداری اطلاعات');const info=await api.get_database_info();if(info.ok){p.append(el('p','text-sm','محل دیتابیس: '+info.path),el('p','text-sm','حجم فعلی: '+(info.size_bytes/1048576).toFixed(2)+' MB'),el('p','text-sm','نسخه ساختار دیتابیس: '+info.schema_version),el('p','text-sm', 'بررسی سلامت SQLite: '+info.integrity))}p.append(el('p','text-sm text-light-on-surface-variant','اطلاعات روزمره روی همین رایانه ذخیره می‌شود. برای انتقال یا بازیابی، از بخش پشتیبان‌گیری استفاده کنید.'));security.replaceChildren(p)}
  if(subscription){const p=panel('وضعیت اشتراک و فعال‌سازی');p.append(el('p','text-sm text-light-on-surface-variant','اتصال به سامانه خرید و فعال‌سازی اشتراک در مرحله انتشار تجاری پیاده‌سازی می‌شود. این بخش در نسخه توسعه، مجوزی را فعال یا غیرفعال نمی‌کند.'));subscription.replaceChildren(p)}
  if(about){const p=panel('درباره وراگ بیزینس');p.append(el('p','text-sm','نسخه توسعه: 0.1.0'),el('p','text-sm text-light-on-surface-variant','نسخه دسکتاپ محلی؛ عملیات روزمره بدون وابستگی به اینترنت.'));about.replaceChildren(p)}
 }catch(e){business?.prepend(el('p','text-sm text-light-error','بارگذاری تنظیمات ناموفق بود: '+(e.message||e)))}};
 init();
})();
