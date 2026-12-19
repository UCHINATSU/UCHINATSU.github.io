(() => {
  const one = sel => document.querySelector(sel);
  const all = sel => Array.from(document.querySelectorAll(sel));
  const stops = all('.fieldnotes article');
  const links = all('#adventure a[href^="#stop-"]');
  function select(id) {
    stops.forEach(el => el.hidden = el.id !== id);
    links.forEach(a => a.setAttribute('aria-current',String(a.hash === '#' + id)));
  }
  function navigate() {
    const target = document.getElementById(location.hash.slice(1));
    if (stops.includes(target)) select(target.id);
  }
  select(stops[0].id);
  navigate();
  addEventListener('hashchange',navigate);
  links.forEach(a => a.addEventListener('click', e => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    select(a.hash.slice(1));
    history.replaceState(null,'',a.hash);
    if (one('.fieldnotes').getBoundingClientRect().bottom > innerHeight)
      one('.fieldnotes').scrollIntoView({block:'nearest'});
  }));
  const regions=all('[data-field]');
  regions.forEach(button=>button.addEventListener('click',()=>{
    const key=button.getAttribute('aria-pressed')==='true'?'':button.dataset.field;
    regions.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.field===key)));
    all('[data-shape]').forEach(p=>p.classList.toggle('picked',p.dataset.shape===key));
  }));
})();
