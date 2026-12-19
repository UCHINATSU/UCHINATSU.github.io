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
    if (target?.matches('details.pair')) target.open = true;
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
  all('.veins a').forEach(a=>a.addEventListener('click',()=>{
    document.getElementById(a.hash.slice(1)).open = true;
  }));
  const decks = all('[data-ore]').filter(node=>node.children.length);
  const sample = one('#sample');
  const answer = one('#discovery');
  const pick = items => items[Math.floor(Math.random()*items.length)];
  let last;
  one('.dig').addEventListener('click',event=>{
    const deck = pick(decks);
    if (!deck) return;
    const links = Array.from(deck.children);
    last = pick(links.length > 1 ? links.filter(a => a !== last) : links);
    sample.style.color = ['#546981','#f79763','#ffce4c','#b99cf8','#a3f4fa'][deck.dataset.ore];
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches && sample.animate)
      sample.animate([{transform:'translateY(5px) rotate(-8deg)'},{transform:'translateY(-8px) rotate(6deg)'},{transform:'none'}],{duration:430});
    const label = document.createElement('strong');
    label.textContent = deck.dataset.label;
    answer.replaceChildren(label,last.cloneNode(true));
    event.currentTarget.textContent = document.documentElement.lang === 'ja' ? 'もう一度掘る' : 'Dig again';
  });
  const options = all('[data-match]');
  const cards = all('#recommendations article');
  function update() {
    const chosen = options.filter(el=>el.getAttribute('aria-pressed')==='true');
    const scores = cards.map(el=>({el,score:chosen.filter(b=>b.dataset.match.split(' ').includes(el.dataset.key)).length}));
    cards.forEach(el=>el.hidden=true);
    scores.sort((a,b)=>b.score-a.score).filter(x=>x.score).slice(0,3).forEach(({el})=>{
      one('#recommendations').append(el);
      el.hidden=false;
    });
  }
  options.forEach(b=>b.addEventListener('click',()=>{
    b.setAttribute('aria-pressed',String(b.getAttribute('aria-pressed')!=='true'));
    update();
  }));
  one('.reset').addEventListener('click',()=>{
    options.forEach(b=>b.setAttribute('aria-pressed','false'));
    update();
  });
})();
