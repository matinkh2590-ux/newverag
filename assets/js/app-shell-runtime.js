(()=> {
 const ready=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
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
    const replacements=new Set(['فروشگاه پوشاک سپهر','فروشگاه سپهر']);
    const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;
    while((node=walker.nextNode())){const value=(node.nodeValue||'').trim();if(replacements.has(value))node.nodeValue=node.nodeValue.replace(value,profileResult.profile.business_name)}
   }
   if(settingsResult?.ok){
    const settings=settingsResult.settings||{};
    if(settings.theme_mode)applyTheme(settings.theme_mode);
    applyFontScale(settings.font_scale||'medium');
   }
   const toggle=document.getElementById('theme-toggle-btn');
   if(toggle)toggle.addEventListener('click',()=>{const mode=document.documentElement.classList.contains('dark')?'dark':'light';api.save_app_setting('theme_mode',mode).catch(()=>{})});
  }catch(_){}
 }).catch(()=>{});
})();