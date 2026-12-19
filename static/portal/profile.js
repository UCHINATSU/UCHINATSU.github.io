'use strict';
const ja = document.documentElement.lang === 'ja';
const mobile = matchMedia('(max-width: 800px)');
const resize = () => {
  for (const d of document.querySelectorAll('#index,#categories,#coauthors')) d.open = !mobile.matches;
};
resize();
mobile.addEventListener('change', resize);
// Only the home page collapses long lists. All entries are present without JS.
for (const button of document.querySelectorAll('.more[aria-controls]')) {
  const list = document.getElementById(button.getAttribute('aria-controls'));
  const extra = Array.from(list.children).slice(20);
  if (!extra.length) continue;
  const section = list.closest('section');
  function setExpanded(open) {
    for (const item of extra) item.hidden = !open;
    button.textContent = open ? (ja ? '閉じる' : 'Show less') :
      (ja ? 'もっと見る（残り' + extra.length + '件）' : 'Show ' + extra.length + ' more');
    button.setAttribute('aria-expanded', String(open));
  }
  button.hidden = false;
  setExpanded(false);
  button.addEventListener('click', () => {
    const open = button.getAttribute('aria-expanded') !== 'true';
    setExpanded(open);
    if (!open) section.scrollIntoView();
  });
}
(function(){
  // 訪問者カウンター(自前のCloudflare Workerに接続。同一訪問中は1カウント)
  var el = document.getElementById("vcount");
  if (!el || !window.fetch) return;
  var base = "https://visit-counter.natsuookada01.workers.dev";
  var counted = false;
  try { counted = !!sessionStorage.getItem("vc"); } catch(e) {}
  fetch(counted ? base + "/" : base + "/up").then(function(r){ return r.json(); }).then(function(d){
    try { sessionStorage.setItem("vc", "1"); } catch(e) {}
    if (d && typeof d.count === "number") {
      el.textContent = "Visitors: " + d.count.toLocaleString();
      el.hidden = false;
    }
  }).catch(function(){});
})();

