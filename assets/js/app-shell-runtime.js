(()=> {
 const ready=()=>new Promise(resolve=>{if(window.pywebview&&window.pywebview.api)return resolve(window.pywebview.api);window.addEventListener('pywebviewready',()=>resolve(window.pywebview.api),{once:true});});
 ready().then(async api=>{
  const result=await api.get_business_profile();
  if(!result?.ok||!result.profile?.business_name)return;
  const replacements=new Set(['فروشگاه پوشاک سپهر','فروشگاه سپهر']);
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  let node;
  while((node=walker.nextNode())){
   const value=(node.nodeValue||'').trim();
   if(replacements.has(value))node.nodeValue=node.nodeValue.replace(value,result.profile.business_name);
  }
 }).catch(()=>{});
})();
