(()=> {
 const ready=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 const initSidebar=()=>{
  document.querySelectorAll('.nav-group').forEach(group=>{
   const trigger=group.querySelector(':scope > button');
   const children=group.querySelector(':scope > .nav-children, :scope > div.mt-gutter-xs');
   if(!trigger||!children)return;
   children.hidden=true;
   trigger.setAttribute('aria-expanded','false');
   const initialIcon=trigger.querySelector('.material-symbols-outlined:last-child');
   if(initialIcon)initialIcon.textContent='expand_more';
   trigger.addEventListener('click',()=>{
    const open=children.hidden;
    children.hidden=!open;
    trigger.setAttribute('aria-expanded',String(open));
    const icon=trigger.querySelector('.material-symbols-outlined:last-child');
    if(icon)icon.textContent=open?'expand_less':'expand_more';
   });
  });
  const sidebar=document.getElementById('app-sidebar');
  const collapse=sidebar?.querySelector('button[aria-label*="منو"]');
  if(sidebar&&collapse)collapse.addEventListener('click',()=>{
   const collapsed=sidebar.classList.toggle('verag-sidebar-collapsed');
   sidebar.style.width=collapsed?'72px':'256px';
   sidebar.style.minWidth=collapsed?'72px':'256px';
   sidebar.style.flexBasis=collapsed?'72px':'256px';
   sidebar.querySelectorAll('.sidebar-label, .sidebar-brand-label, .nav-group > button > span:first-child > span:not(.material-symbols-outlined)').forEach(label=>label.hidden=collapsed);
   sidebar.querySelectorAll('.nav-group > .nav-children, .nav-group > div.mt-gutter-xs').forEach(children=>{children.hidden=true});
   collapse.setAttribute('aria-expanded',String(!collapsed));
  });
 };
 initSidebar();
 const applyTheme=mode=>{
  const dark=mode==='dark'||(mode==='system'&&window.matchMedia?.('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark',!!dark);
  document.documentElement.classList.toggle('light',!dark);
  const icon=document.getElementById('theme-icon');if(icon)icon.textContent=dark?'light_mode':'dark_mode';
 };
 const applyFontScale=scale=>{
  const valid=['small','medium','large'].includes(scale)?scale:'medium';
  document.documentElement.dataset.fontScale=valid;
 };
 ready().then(async api=>{
  try{
   const [profileResult,settingsResult]=await Promise.all([api.get_business_profile(),api.get_app_settings()]);
   if(profileResult?.ok&&profileResult.profile?.business_name){
    const businessName=profileResult.profile.business_name;
    const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;
    while((node=walker.nextNode())){
     if(node.parentElement?.closest('script,style'))continue;
     node.nodeValue=(node.nodeValue||'').replace(/فروشگاه پوشاک سپهر|فروشگاه سپهر/g,businessName);
    }
    document.querySelectorAll('input').forEach(input=>{
     if(['فروشگاه پوشاک سپهر','فروشگاه سپهر'].includes(input.value))input.value=businessName;
    });
    document.querySelectorAll('[data-business-name]').forEach(node=>{node.textContent=businessName});
   }
   if(settingsResult?.ok){
    const settings=settingsResult.settings||{};
    if(settings.theme_mode)applyTheme(settings.theme_mode);
    applyFontScale(settings.font_scale||'medium');
   }
   const toggle=document.getElementById('theme-toggle-btn');
   if(toggle)toggle.addEventListener('click',async()=>{
    const mode=document.documentElement.classList.contains('dark')?'light':'dark';
    applyTheme(mode);
    try{
     const saved=await api.save_app_setting('theme_mode',mode);
     if(!saved?.ok)throw Error(saved?.error||'ذخیره پوسته ناموفق بود');
    }catch(error){applyTheme(mode==='dark'?'light':'dark');}
   });
  }catch(_){}
 }).catch(()=>{});
})();