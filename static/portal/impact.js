document.querySelectorAll(".impact-alt .altmetric-embed").forEach(badge=>{
  const panel=badge.closest(".impact-alt");
  badge.addEventListener("altmetric:show",()=>panel.dataset.badgeShown="true");
  badge.addEventListener("altmetric:hide",()=>delete panel.dataset.badgeShown);
  new MutationObserver(()=>{
    if(badge.querySelector("img")) panel.dataset.badgeShown="true";
  }).observe(badge,{childList:true,subtree:true});
});
