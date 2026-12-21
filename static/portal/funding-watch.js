(()=>{
'use strict';
const $=id=>document.getElementById(id),board=$('grants'),ja=board.lang==='ja',L=(a,b)=>ja?a:b;
const element=(tag,txt,cls)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e};
const button=(txt,fn)=>{const b=element('button',txt);b.type='button';b.onclick=fn;return b};
function link(t,u,cls){const el=element('a',t,cls);if(/^https?:\/\//i.test(u)){el.href=u;el.target='_blank';el.rel='noopener noreferrer'}return el}
const setOptions=(id,pairs)=>{$(id).replaceChildren(...pairs.map(([key,label])=>new Option(label,key)))};
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[―‐–—]/g,'-');
const today=new Date(Date.now()+32400000).toISOString().slice(0,10),diff=(a,b)=>Math.round((Date.parse(a)-Date.parse(b))/86400000);
const fmt=x=>x.toLocaleString(ja?'ja-JP':'en-US');
const group={jp:L('国内公的機関','Japan · Public'),exchange:L('国際交流・協力','International programs'),hub:L('公募情報サイト','Funding portals'),uni:L('大学・共同利用','University & facilities'),foundation:L('民間財団','Foundations'),industry:L('企業','Industry'),world:L('海外・国際機関','Global')};
const state={ok:L('抽出あり','Extracted'),empty:L('抽出0件','No entries'),partial:L('一部取得','Partial'),error:L('取得失敗','Failed')};
const labels={open:L('募集中','Open'),forecast:L('予告','Forecast'),check:L('要確認','Check'),watch:L('次回・要確認','Watch'),closed:L('期限経過','Past deadline'),old:L('前回分','Earlier')};
const modes={all:L('全件','All'),new:L('新着7日','New · 7d'),forecast:labels.forecast,soon:L('締切30日','Due · 30d'),check:labels.check,old:L('過去分','Archive')};
let pool=[],visible=[],sources=[],byName,mode='all',page=1;
const per=25;
function sourceList(){
 const v=$('source').value,g=$('region').value;
 const valid=sources.filter(s=>!g||s.group===g).sort((a,b)=>a.name.localeCompare(b.name,'ja'));
 setOptions('source',[['',L('すべての情報源','All sources')],...valid.map(s=>[s.name,s.name])]);
 if(valid.some(s=>s.name===v))$('source').value=v;
}
function reset(){
 mode='all';page=1;$('q').value='';$('region').value='';$('order').value='recent';$('source').value='';sourceList()
}
function selectSource(name){
 reset();$('source').value=name;search();board.scrollIntoView();
 if(location.hash)history.replaceState(null,'',location.pathname+location.search)
}
function coverage(){
 const phrase=norm($('sq').value),filter=$('state').value;
 const box=$('coverage');box.replaceChildren();
 for(const s of sources){
  if((filter&&filter!==s.state)||!norm(s.name+' '+group[s.group]+' '+s.url).includes(phrase))continue;
  const wrap=element('div',null,'gr-source'),info=element('div'),stat=element('div');
  info.append(link(s.name+' ↗',s.url),element('small',group[s.group]+' · '+new URL(s.url).hostname));
  stat.append(element('span',state[s.state],'gr-mark '+s.state));
  if(s.success)stat.append(element('small',s.success.slice(0,10)+' '+s.success.slice(11,16)));
  const show=button(fmt(s.count)+L('件 · 一覧',' · Browse'),()=>selectSource(s.name));
  show.disabled=!s.hasRows;
  wrap.append(info,stat,show);box.append(wrap)
 }
 if(!box.childElementCount)box.textContent=L('該当する情報源はありません','No matching sources')
}
function row(x){
 const wrap=element('div',null,'gr-item'),col=element('div'),by=element('div',null,'gr-byline'),side=element('div',null,'gr-side');
 by.append(element('span',labels[x.status],'gr-mark '+x.status));
 if(x.changed&&diff(today,x.changed)<=6)by.append(element('span',L('更新','Updated'),'gr-mark changed'));
 x.via.forEach(n=>by.append(button(n,()=>selectSource(n))));
 if(x.a&&!x.via.includes(x.a))by.append(element('span',x.a));
 col.append(by,link(!ja&&x.alt?x.alt:x.t,x.u,'gr-link'));
 if(x.d){
  side.append(element('span',L('締切','Due')),element('strong',x.d+(x.clock?' '+x.clock+' JST':''),x.soon?'soon':''));
 }else if(x.period)side.append(element('strong',x.period));
 if(x.budget&&ja)side.append(element('small',x.budget));
 const note=x.verified?L('要項確認 ','Reviewed ')+x.verified:x.stale?L('最終検出 ','Last seen ')+x.seen:x.p?L('発表・開始 ','Announced / starts ')+x.p:L('初回検出 ','First seen ')+x.first;
 side.append(element('div',note));wrap.append(col,side);return wrap
}
function display(){
 const start=(page-1)*per,end=Math.min(visible.length,start+per),pages=Math.ceil(visible.length/per);
 $('total').textContent=visible.length?fmt(start+1)+'–'+fmt(end)+' / '+fmt(visible.length)+L(' 件',' results'):L('該当なし','No results');
 $('csv').disabled=!visible.length;
 $('gr-list').replaceChildren(...visible.slice(start,end).map(row));
 if(!visible.length)$('gr-list').append(element('div',L('該当する情報がありません。条件を変更してください。','No matches. Adjust your filters.'),'gr-empty'));
 const nav=$('pages');nav.replaceChildren();
 if(pages<=1)return;
 function add(n,label){
  const b=button(label,()=>{page=n;display();$('modes').scrollIntoView({block:'start'})});
  if(page===n)b.setAttribute('aria-current','page');
  b.disabled=n<1||n>pages;nav.append(b)
 }
 add(page-1,'‹');let prev=0;
 for(const i of new Set([1,page-1,page,page+1,pages])){
  if(i<1||i>pages||i<=prev)continue;
  if(prev+1<i)nav.append(element('span','…'));
  add(i,String(i));prev=i
 }
 add(page+1,'›')
}
function search(){
 const tokens=norm($('q').value.trim()).split(/\s+/),s=$('source').value,g=$('region').value;
 const matches=pool.filter(x=>(!s||x.via.includes(s))&&(!g||x.groups.includes(g))&&tokens.every(t=>x.index.includes(t)));
 const valid=(x,m)=>({all:true,new:x.fresh,forecast:x.status==='forecast',soon:x.soon,check:['check','watch'].includes(x.status),old:x.archive})[m];
 $('modes').replaceChildren(...Object.entries(modes).map(([m,label])=>{
  const b=button(label,()=>{mode=m;search()});
  b.setAttribute('aria-pressed',String(m===mode));b.append(element('b',fmt(matches.filter(x=>valid(x,m)).length)));return b
 }));
 visible=matches.filter(x=>valid(x,mode));
 const order=$('order').value;
 visible.sort((a,b)=>{
  if(order==='source')return a.via[0].localeCompare(b.via[0],'ja');
  if(order==='title')return a.t.localeCompare(b.t,'ja');
  if(a.archive!==b.archive)return a.archive?1:-1;
  if(order==='due'||(mode==='soon'&&order==='recent'))return (a.d||'9999').localeCompare(b.d||'9999');
  if(order==='posted')return (b.p||'').localeCompare(a.p||'');
  return (b.changed||b.first).localeCompare(a.changed||a.first)||a.rank-b.rank||(b.p<=today?b.p:'').localeCompare(a.p<=today?a.p:'')
 });
 page=1;display()
}
function csv(){
 const safe=v=>{v=String(v||'');if(/^[\s]*[=+@-]/.test(v))v="'"+v;return '"'+v.replaceAll('"','""')+'"'};
 const rows=[[L('公募名','Title'),L('情報源','Source'),L('募集元・番号','Agency / ID'),L('状態','Status'),L('締切','Due'),L('発表・開始','Posted / starts'),L('初回検出','First seen'),L('最終検出','Last seen'),'URL'],...visible.map(x=>[x.t,x.via.join(' / '),x.a,labels[x.status],(x.d||'')+(x.clock?' '+x.clock+' JST':''),x.p,x.first,x.seen,x.u])];
 const blob=new Blob(['\uFEFF'+rows.map(r=>r.map(safe).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
 const a=element('a');a.href=URL.createObjectURL(blob);a.download='funding-'+today+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function go(){if(location.hash==='#sources'){$('sources').open=true;$('sources').scrollIntoView()}}
async function start(){
 const r=await fetch('/portal/funding-index.json?v='+encodeURIComponent(board.dataset.run),{cache:'no-cache'});
 if(!r.ok)throw Error('index unavailable');
 const data=await r.json();
 sources=data.sources;byName=new Map(sources.map(s=>[s.name,s]));
 const counts=new Map();
 pool=data.items.map(x=>{
  x.status=x.stale?'old':x.d&&(x.d<today||(x.clock&&Date.parse(x.d+'T'+x.clock+':00+09:00')<Date.now()))?'closed':x.s||'check';
  x.archive=['closed','old'].includes(x.status);
  x.fresh=!x.archive&&x.first!==data.baseline&&diff(today,x.first)<=6;
  x.soon=!x.archive&&!!x.d&&diff(x.d,today)<=30;
  x.groups=x.via.map(n=>{const src=byName.get(n);if(src)src.hasRows=true;return src?.group});
  x.index=norm([x.t,x.a,...x.via,x.u,x.d,x.alt].join(' '));
  const pos=counts.get(x.via[0])||0;counts.set(x.via[0],pos+1);x.rank=pos+(x.p||x.d||x.verified?0:100000);
  return x
 });
 const num=sources.filter(s=>s.count>0).length;
 $('stamp').textContent=L('収集 ','Collected ')+data.at.slice(0,10)+' '+data.at.slice(11,16)+' JST';
 $('sources').querySelector('summary').textContent=L('情報源と取得状況','Source coverage')+' · '+L(sources.length+'件中'+num+'件で抽出',num+' / '+sources.length+' with entries');
 if(diff(today,data.at.slice(0,10))>=2)$('health').textContent=L('最終収集から2日以上経過しています。掲載元でもご確認ください。','Collection is overdue. Please check the source.');
 setOptions('region',[['',L('すべての区分','All types')],...Object.entries(group)]);
 setOptions('order',[['recent',L('新規収集順','Recently indexed')],['due',L('締切順','Deadline')],['posted',L('発表・開始日順','Posted / start')],['source',L('情報源順','Source')],['title',L('公募名順','Title')]]);
 setOptions('state',[['',L('すべての取得結果','All states')],...Object.entries(state)]);
 $('q').oninput=search;$('region').onchange=()=>{$('source').value='';sourceList();search()};
 $('order').onchange=$('source').onchange=search;$('clear').onclick=()=>{reset();search()};$('csv').onclick=csv;
 $('state').onchange=$('sq').oninput=coverage;
 sourceList();search();coverage();window.addEventListener('hashchange',go);go()
}
start().catch(()=>{$('total').textContent=L('一覧を読み込めませんでした。再読み込みしてください。','Could not load the listing. Please reload.');$('health').append(link('JSON ↗',location.origin+'/portal/funding-index.json'))})
})();