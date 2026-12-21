(() => {
  const root = document.getElementById('funding-watch');
  if (!root) return;
  const ja = root.dataset.lang === 'ja';
  const q = s => root.querySelector(s);
  const all = s => Array.from(root.querySelectorAll(s));
  const cards = all('.fw-item');
  const today = new Date(Date.now() + 9 * 3600000).toISOString().slice(0,10);
  const daysFromToday = date => Math.round((Date.parse(date.slice(0,10)+'T00:00:00Z')-Date.parse(today+'T00:00:00Z'))/86400000);
  if (root.dataset.checked && daysFromToday(root.dataset.checked) < -3) q('#fw-stale').hidden = false;
  for (const c of cards) {
    const d = c.dataset.deadline;
    if (!d || c.dataset.status !== 'open') continue;
    const expiry = d.length === 10 ? Date.parse(d+'T23:59:59+09:00') : Date.parse(d);
    if (!Number.isFinite(expiry)) continue;
    const left = daysFromToday(d), label = c.querySelector('.fw-left');
    if (Date.now() > expiry) {
      c.dataset.status = 'closed';
      c.querySelector('.fw-status').textContent = ja?'終了':'Closed';
    } else {
      label.textContent = left <= 0 ? (ja?'本日締切':'Due today') : (ja?'あと'+left+'日':left+' days left');
      label.classList.toggle('urgent',left<=7);
    }
  }
  const list = q('#fw-list'), tabs = all('.fw-tabs button');
  const search = q('#fw-search'), group = q('#fw-group'), sort = q('#fw-sort');
  let status = 'active';
  const refresh = () => {
    const keyword = search.value.toLowerCase().trim();
    const dateOrder = (a,b) => (a.dataset.deadline||'9999').localeCompare(b.dataset.deadline||'9999');
    const priorityOrder = (a,b) => Number(a.dataset.priority)-Number(b.dataset.priority);
    const ordering = sort.value==='deadline' ? (a,b)=>dateOrder(a,b)||priorityOrder(a,b) : sort.value==='recent' ? (a,b)=>(b.dataset.posted||b.dataset.verified).localeCompare(a.dataset.posted||a.dataset.verified)||priorityOrder(a,b) : (a,b)=>priorityOrder(a,b)||dateOrder(a,b);
    let visible=0;
    for(const c of cards.slice().sort(ordering)){
      list.appendChild(c);
      const s = c.dataset.status;
      const matchesStatus = status==='all'||(status==='active' ? s==='open'||s==='forecast' : s===status);
      const matchesGroup = group.value==='all'||c.dataset.group===group.value;
      c.hidden = !(matchesStatus&&matchesGroup&&(!keyword||c.textContent.toLowerCase().includes(keyword)));
      if(!c.hidden) visible++;
    }
    q('#fw-count').textContent = ja?visible+'件':visible+(visible===1?' opportunity':' opportunities');
    q('#fw-empty').hidden = visible!==0;
  };
  for(const tab of tabs)tab.addEventListener('click',()=>{status=tab.dataset.filter;tabs.forEach(t=>t.setAttribute('aria-pressed',String(t===tab)));refresh()});
  search.addEventListener('input',refresh);group.addEventListener('change',refresh);sort.addEventListener('change',refresh);
  q('.fw-controls').hidden=false;
  refresh();
})();
