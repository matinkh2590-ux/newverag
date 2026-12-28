(()=> {
 const finish=document.getElementById('finish-setup-btn');
 const name=document.getElementById('business-name-input');
 const unit=document.getElementById('display-unit-select');
 const status=document.getElementById('setup-status');
 if(!finish||!name||!status)return;
 const apiReady=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 finish.addEventListener('click',async event=>{
  event.preventDefault();
  if(!name.value.trim()){status.textContent='نام کسب‌وکار را وارد کنید.';status.className='text-sm text-light-error';name.focus();return}
  const selected=document.querySelector('.occ-item[aria-pressed="true"]:not([hidden])');
  if(!selected){status.textContent='ابتدا خانواده و شغل کسب‌وکار را انتخاب کنید.';status.className='text-sm text-light-error';return}
  finish.setAttribute('aria-disabled','true');finish.style.pointerEvents='none';
  try{
   const api=await apiReady();
   const saved=await api.save_business_profile({business_name:name.value.trim(),currency_code:'IRR'});
   if(!saved.ok)throw Error(saved.error);
   await api.save_app_setting('display_unit',unit?.value||'toman');
   await api.save_app_setting('business_occupation',(selected.textContent||'').trim());
   status.textContent='اطلاعات کسب‌وکار ذخیره شد؛ در حال ورود به داشبورد…';status.className='text-sm text-success';
   window.location.href='../dashboard/Dashboard.html';
  }catch(error){status.textContent=error.message||'ذخیره تنظیمات اولیه ناموفق بود';status.className='text-sm text-light-error';finish.removeAttribute('aria-disabled');finish.style.pointerEvents='auto'}
 });
})();
