(() => {
  const atlas = document.querySelector('.atlas');
  if (!atlas) return;
  const rows = Array.from(atlas.querySelectorAll('[data-region]'));
  if (!rows.length) return;
  function choose(code) {
    const selected = rows.find(row => row.dataset.region === code) || rows[0];
    for (const row of rows) row.hidden = row !== selected;
    for (const item of atlas.querySelectorAll('[data-country]')) {
      if (item.dataset.country === selected.dataset.region) item.setAttribute('aria-current','true');
      else item.removeAttribute('aria-current');
    }
    for (const line of atlas.querySelectorAll('[data-line]')) {
      line.classList.toggle('active', line.dataset.line === selected.dataset.region);
    }
  }
  function fromHash() { choose(location.hash.replace(/^#region-/, '')); }
  fromHash();
  window.addEventListener('hashchange',fromHash);
  atlas.addEventListener('click',event => {
    const trigger = event.target.closest('[data-country]');
    if (!trigger || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    choose(trigger.dataset.country);
    history.replaceState(null,'',trigger.getAttribute('href'));
    const controls = atlas.querySelector('.country-list');
    if (controls.getBoundingClientRect().bottom > innerHeight - 105) {
      controls.scrollIntoView({block:'center'});
    }
  });
})();
