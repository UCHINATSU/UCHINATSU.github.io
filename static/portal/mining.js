(() => {
  const get = id => document.getElementById(id);
  const selectors = get('selectors');
  const buttons = [...selectors.querySelectorAll('button')];
  const plates = [...get('plates').children];
  function show(key) {
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.show === key)));
    plates.forEach(el => el.hidden = key !== 'all' && !el.dataset.groups.split(' ').includes(key));
  }
  selectors.hidden = false;
  buttons.forEach(b => b.addEventListener('click', () => show(b.dataset.show)));
  window.addEventListener('hashchange', () => {
    const el = get(location.hash.slice(1));
    if (plates.includes(el) && el.hidden) { show('all'); el.scrollIntoView(); }
  });
  const inputs = ['grade','recovery','quality'].map(get);
  const fmt = x => x.toLocaleString('en-US',{maximumFractionDigits:3});
  function calculate() {
    const [g,r,q] = inputs.map(el => el.valueAsNumber);
    inputs.forEach(el => {
      const value = el.value+'%';
      get(el.id+'-value').textContent = value;
      el.setAttribute('aria-valuetext',value);
    });
    const feed = 10*g, recovered = feed*r/100, mass = recovered*100/q;
    function line(id,base,op,pct,result) {
      const sign = Math.abs(Math.round(result*1000)/1000-result) < 1e-9 ? ' = ' : ' ≈ ';
      get(id).textContent = fmt(base)+' t '+op+' '+pct+'%'+sign+fmt(result)+' t';
    }
    line('contained',1000,'×',g,feed);
    line('recovered',feed,'×',r,recovered);
    line('product',recovered,'÷',q,mass);
    get('tail').textContent = fmt(1000-mass);
    get('loss').textContent = fmt(feed-recovered);
  }
  inputs.forEach(el => el.addEventListener('input',calculate));
  get('reset-example').addEventListener('click',() => {
    inputs.forEach(el => el.value = el.defaultValue);
    calculate();
  });
  calculate();
  get('adjust').hidden = get('reset-example').hidden = false;
})();
