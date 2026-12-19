(() => {
  const ja = document.documentElement.lang === 'ja';
  const base = 'https://counterapi.com/api/uchinatsu.github.io/research-topic/';
  const privacy = navigator.doNotTrack === '1' || navigator.globalPrivacyControl;
  async function count(key,readOnly) {
    const controller = new AbortController();
    const timeout = setTimeout(()=>controller.abort(),7000);
    try {
      const res = await fetch(base + encodeURIComponent(key) + (readOnly ? '?readOnly=true' : ''), {
        credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:controller.signal
      });
      if (!res.ok) throw Error();
      const {value} = await res.json();
      if (!Number.isSafeInteger(value) || value < 0) throw Error();
      return value;
    } finally { clearTimeout(timeout); }
  }
  const counted = new Set();
  document.querySelectorAll('#themes a').forEach(a=>a.addEventListener('click',()=>{
    if (privacy) return;
    const key = a.hash.slice(1);
    const id = 'topic-v1-'+key;
    if (!key || counted.has(key)) return;
    try { if (sessionStorage.getItem(id)) return; } catch {}
    counted.add(key);
    count(key,false).then(()=>{try { sessionStorage.setItem(id,'1'); } catch {}}).catch(()=>counted.delete(key));
  }));
  const list = document.querySelector('#rankings');
  if (!list) return;
  const note = document.querySelector('#rank-state');
  async function show() {
    try {
      const rows = await Promise.all(Array.from(list.children,async el=>({el,n:await count(el.dataset.topic,true)})));
      rows.sort((a,b)=>b.n-a.n);
      const max = rows[0].n;
      if (!max) {
        note.textContent = ja?'最初の選択を集計するとランキングが表示されます。':'Rankings will appear after the first selection.';
        return;
      }
      for (const {el,n} of rows) {
        const meter = el.querySelector('meter');
        meter.max = max; meter.value = n;
        el.querySelector('b').textContent = n.toLocaleString() + (ja?'回':'');
        list.append(el);
      }
      list.hidden=false; note.hidden=true;
    } catch {
      note.textContent = ja?'現在、テーマ別の集計を取得できません。':'Theme counts are currently unavailable.';
    }
  }
  if (!window.IntersectionObserver) return void show();
  const io = new IntersectionObserver(entries=>{
    if (entries.some(e=>e.isIntersecting)) { io.disconnect(); show(); }
  },{rootMargin:'350px'});
  io.observe(note);
})();
