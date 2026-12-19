'use strict';
const ja = document.documentElement.lang === 'ja';
const menu = document.querySelector('#index');
const mobile = matchMedia('(max-width: 800px)');
const links = [...menu.querySelectorAll('[data-id]')];
const sections = links.map(a => document.getElementById(a.dataset.id)).filter(Boolean);
const resize = () => menu.open = !mobile.matches;
resize();
mobile.addEventListener('change', resize);
menu.addEventListener('click', e => {
  if (mobile.matches && e.target.closest('a')) menu.open = false;
});
for (const bar of document.querySelectorAll('.filter')) {
  const section = bar.parentElement;
  const list = [...section.querySelectorAll('.records > li')];
  const input = bar.querySelector('input');
  const button = section.querySelector('.more');
  const counter = bar.querySelector('output');
  const normalize = s => s.normalize('NFKC').toLowerCase().replace(/\s+/g, ' ').trim();
  const text = list.map(row => normalize(row.textContent));
  let expanded = false;
  function show() {
    const q = normalize(input.value);
    let count = 0;
    list.forEach((li, i) => {
      const ok = text[i].includes(q);
      if (ok) count++;
      li.hidden = !ok || (!expanded && count > 5);
    });
    counter.textContent = q ? (ja ? count + '件' : count + ' results') : '';
    button.hidden = count <= 5;
    button.textContent = expanded ? (ja ? '閉じる' : 'Show less') :
      (ja ? 'もっと見る（残り' + (count-5) + '件）' : 'Show ' + (count-5) + ' more');
    button.setAttribute('aria-expanded', String(expanded));
  }
  bar.hidden = false;
  button.onclick = () => {
    expanded = !expanded;
    show();
    if (!expanded) section.scrollIntoView();
  };
  input.oninput = () => { expanded = false; show(); };
  show();
}
if (sections.length) {
  const update = () => {
    let current = sections[0];
    for (const s of sections) if (s.getBoundingClientRect().top <= 100) current = s;
    if (innerHeight + scrollY >= document.documentElement.scrollHeight - 2) current = sections.at(-1);
    for (const a of links) {
      if (a.dataset.id === current.id) a.setAttribute('aria-current','location');
      else a.removeAttribute('aria-current');
    }
    const group = ['papers','presentations','misc'].includes(current.id) ? '#papers' :
      (current.id === 'projects' ? '#projects' : '');
    for (const a of document.querySelectorAll('.tabs a')) {
      if (a.hash === group && (group || a.pathname === location.pathname)) a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
  };
  addEventListener('scroll', update, {passive:true});
  addEventListener('load', update);
  update();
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

