// Bind only to the visits section. The existing counter remains usable without the breakdown.
(() => {
  const root = document.getElementById('visit-geo');
  if (!root) return;
  const el = key => document.getElementById('vg-' + key);
  const jp = document.documentElement.lang === 'ja';
  const tr = (a,b) => jp ? a : b;
  const loc = tr('ja-JP','en-US');
  const number = n => n.toLocaleString(loc);
  const names = typeof Intl.DisplayNames === 'function' && new Intl.DisplayNames(loc,{type:'region'});
  const name = code => names ? names.of(code) : code;
  const node = (tag, value) => {
    const n = document.createElement(tag);
    if (value !== undefined) n.textContent = value;
    return n;
  };
  const swatches = ['#d6e1e8','#9bddce','#49b59f','#147e7d','#173e66'];
  const shade = n => n >= 100 ? 4 : n >= 20 ? 3 : n >= 5 ? 2 : n ? 1 : 0;
  const byMonth = el('period');
  const svgNode = (tag,attrs) => {
    const n = document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
    return n;
  };
  const sum = obj => Object.values(obj).reduce((a,b) => a+b,0);
  let shapes;
  function show({since, months}) {
    if (!/^\d{4}-\d\d-\d\d$/.test(since) || !months) return;
    const dates = Object.keys(months).sort();
    if (!dates.length || !dates.every(m => /^\d{4}-(0[1-9]|1[0-2])$/.test(m) &&
        Object.entries(months[m]).every(([c,n]) => /^[A-Z]{2}$/.test(c) && Number.isSafeInteger(n) && n >= 0))) return;
    const all = {};
    for (const m of dates) for (const [cc,n] of Object.entries(months[m])) all[cc] = (all[cc]||0)+n;
    if (!sum(all)) return;
    el('since').textContent = tr(since + ' 集計開始','Tracking since ' + since);
    for (const m of [...dates].reverse()) byMonth.add(new Option(m,m));
    const monthBars = [];
    const chart = el('bars');
    const peak = Math.max(...dates.map(m=>sum(months[m])));
    const label = n => number(n) + tr(' 回', n === 1 ? ' visit' : ' visits');
    el('unit').textContent = tr('日本時間','JST');
    for (const m of dates) {
      const n = sum(months[m]), b = node('button'), bar = node('i');
      b.type='button';
      b.setAttribute('aria-label', m + ' · ' + label(n));
      bar.style.height = (n ? Math.max(2, 74*n/peak) : 0) + 'px';
      b.append(node('b',number(n)),bar,node('span',m.slice(2).replace('-','/')));
      b.addEventListener('click',()=>{byMonth.value=byMonth.value===m?'all':m; render();});
      chart.append(b);
      monthBars.push(b);
    }
    const legend = el('key');
    for (const [i,k] of ['0','1–4','5–19','20–99','100+'].entries()) {
      const sw = node('i'); sw.style.background=swatches[i]; legend.append(sw,node('span',k));
    }
    let current, selected;
    function pick(code) {
      selected = code;
      for (const item of root.querySelectorAll('[data-cc]')) {
        const match = code===item.dataset.cc;
        item.classList.toggle('highlight',match);
        if (item.tagName==='BUTTON') item.setAttribute('aria-pressed',String(match));
      }
      el('place').textContent = code ? name(code) + ' · ' + label(current[code]||0) : '';
    }
    function draw() {
      if (!shapes) return;
      const svg = svgNode('svg',{viewBox:'0 0 2000 895','aria-hidden':'true'});
      function add(cc, shape) {
        const n = current[cc] || 0;
        shape.setAttribute('fill',swatches[shade(n)]);
        shape.setAttribute('stroke','#fff');
        shape.setAttribute('stroke-width','1.6');
        if(n) {
          shape.dataset.cc=cc;
          shape.onclick = () => pick(cc);
          shape.onpointerenter = () => pick(cc);
        }
        svg.append(shape);
      }
      for (const [cc,d] of Object.entries(shapes.paths)) add(cc,svgNode('path',{d,'fill-rule':'evenodd'}));
      for (const [cc,[cx,cy]] of Object.entries(shapes.points))
        if(current[cc]) add(cc,svgNode('circle',{cx,cy,r:8}));
      el('map').replaceChildren(svg);
    }
    function render() {
      const period = byMonth.value;
      current = period==='all' ? all : months[period];
      const total = sum(current), unknown = current.ZZ || 0, located = total-unknown;
      const ranked = Object.entries(current).filter(([c,n]) => c!=='ZZ' && n>0)
        .sort(([a,x],[b,y])=>y-x || name(a).localeCompare(name(b),loc));
      el('unknown').textContent = unknown ? tr('判定不可 ', 'Unknown ') + label(unknown) : '';
      el('total').textContent=number(total);
      el('count').textContent=number(ranked.length);
      el('share').textContent=located ? ((located-(current.JP||0))*100/located).toFixed(1)+'%' : '—';
      const list = el('list');
      list.replaceChildren();
      if (!ranked.length) list.append(node('p',tr('判定できた訪問はありません。','No visits with a known location.')));
      for (const [i,[cc,n]] of ranked.entries()) {
        const b=node('button'), bar=node('i'), fill=node('span');
        b.type='button'; b.dataset.cc=cc;
        fill.style.width=(100*n/ranked[0][1])+'%';
        bar.append(fill);
        b.append(node('small',i+1),node('span',name(cc)),node('b',number(n)),bar);
        b.onclick=()=>pick(cc);
        b.onpointerenter=()=>pick(cc);
        list.append(b);
      }
      monthBars.forEach((b,i)=>b.setAttribute('aria-pressed',String(period===dates[i])));
      draw();
      pick(current[selected] ? selected : ranked[0]?.[0]);
    }
    byMonth.onchange=render;
    render();
    root.hidden=false;
    chart.scrollLeft=chart.scrollWidth;
    fetch('/portal/visit-world.json?v=1').then(r=>r.json()).then(data=>{
      shapes=data; draw(); pick(selected);
    }).catch(()=>{el('map').textContent=tr('地図を読み込めませんでした。','Map unavailable.');});
  }
  window.addEventListener('visit-summary', e=>show(e.detail), {once:true});
})();
