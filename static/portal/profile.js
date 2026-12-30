'use strict';
const ja = document.documentElement.lang === 'ja';
const mobile = matchMedia('(max-width: 800px)');
const resize = () => {
  for (const d of document.querySelectorAll('#categories,#coauthors')) d.open = !mobile.matches;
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
  // One visit per tab session, shared by the header, footer and statistics.
  const labels = document.querySelectorAll('[data-visits]');
  const footer = document.getElementById('vcount');
  const base = "https://visit-counter.natsuookada01.workers.dev";
  let counted = false;
  try { counted = !!sessionStorage.getItem("vc"); } catch {}
  function display(n) {
    const label = n.toLocaleString();
    for (const el of labels) el.textContent = label;
    if (footer) {
      footer.textContent = (ja ? '訪問回数 ' : 'Visits ') + label;
      footer.hidden = false;
    }
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  fetch(base + (counted ? "/" : "/up"), {cache:'no-store',signal:controller.signal})
    .then(r => r.json()).then(d => {
      if (!Number.isSafeInteger(d.count) || d.count < 0) throw Error();
      try { sessionStorage.setItem("vc","1"); } catch {}
      display(d.count);
      if (document.getElementById('visit-geo') && d.geo) {
        const publish = detail => window.dispatchEvent(new CustomEvent('visit-summary',{detail}));
        if (d.geo === true) {
          fetch(base + '/geo', {cache:'no-store',referrerPolicy:'no-referrer'})
            .then(r=>r.ok ? r.json() : null).then(info=>{if (info) publish(info);}).catch(()=>{});
        } else if (d.geo.months) publish(d.geo);
      }
    }).catch(() => {
      for (const el of labels) el.textContent = ja ? "取得できません" : "Unavailable";
    }).finally(() => clearTimeout(timer));
})();
