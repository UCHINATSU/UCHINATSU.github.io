(() => {
  const all = sel => Array.from(document.querySelectorAll(sel));
  const regions=all('[data-field]');
  regions.forEach(button=>button.addEventListener('click',()=>{
    const key=button.getAttribute('aria-pressed')==='true'?'':button.dataset.field;
    regions.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.field===key)));
    all('[data-shape]').forEach(p=>p.classList.toggle('picked',p.dataset.shape===key));
  }));
})();
