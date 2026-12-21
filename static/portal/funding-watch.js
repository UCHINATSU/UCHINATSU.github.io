(()=>{
'use strict';
const now=Date.now(),day=86400000,iso=t=>new Date(t+9*3600000).toISOString().slice(0,10),today=iso(now);
function expired(d){return d && (d.length===10 ? d<today : Date.parse(d)<=now)}
document.querySelectorAll('.rf-pick').forEach(a=>{a.hidden=!!expired(a.dataset.date)});
const root=document.getElementById('rf-board');
if(!root)return;
const ja=root.lang==='ja',get=s=>root.querySelector(s),all=s=>Array.from(root.querySelectorAll(s)),loc=(a,b)=>ja?a:b;
const rows=all('.rf-call'),tabs=all('[data-mode]'),search=get('input'),group=get('#rf-group'),route=get('#rf-route'),order=get('#rf-order'),list=get('#rf-list');
let mode='active';
const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/[‐‑–—]/g,'-');
const fields=new Map(rows.map(r=>[r,normalize(r.textContent+' '+r.id)]));
function updateDates(){
 rows.forEach(r=>{
  const x=r.dataset,d=x.date;
  if(!d)return;
  const n=Math.round((Date.parse(d.slice(0,10))-Date.parse(today))/day);
  const label=r.querySelector('.rf-date small');
  if(expired(d)||x.status==='closed'){
   x.status='closed';let badge=r.querySelector('.rf-state');badge.className='rf-state closed';badge.textContent=loc('終了','Closed');
  }else{
   label.textContent=n===0?loc('本日締切','Due today'):loc('あと'+n+'日',n+' days left');
   if(n<=14)label.classList.add('rf-soon');
  }
 });
 if(Date.parse(today)-Date.parse(root.dataset.review)>2*day){
  const alert=get('.rf-alert');alert.hidden=false;alert.textContent=loc('前回の要項確認から3日以上経っています。最新情報は募集元でご確認ください。','Review is over two days old. Check with the funder.');
 }
}
function render(){
 const tokens=normalize(search.value.trim()).split(/\s+/);
 const matches=rows.filter(r=>(!group.value||r.dataset.group===group.value)&&(!route.value||r.dataset.route===route.value)&&tokens.every(w=>fields.get(r).includes(w)));
 const match=(r,m)=>m==='all'?true:m==='active'?['open','forecast'].includes(r.dataset.status):m===r.dataset.status;
 tabs.forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.mode===mode));b.querySelector('b').textContent=matches.filter(r=>match(r,b.dataset.mode)).length});
 const shown=matches.filter(r=>match(r,mode));
 const time=r=>r.dataset.date?(r.dataset.date.length===10?Date.parse(r.dataset.date+'T23:59:59+09:00'):Date.parse(r.dataset.date)):Infinity;
 shown.sort((a,b)=>{
  if(mode==='all'&&order.value==='priority'){const rank={open:0,forecast:0,watch:1,closed:2};const diff=rank[a.dataset.status]-rank[b.dataset.status];if(diff)return diff}
  if(order.value==='posted')return b.dataset.posted.localeCompare(a.dataset.posted);
  if(order.value==='priority'){
   const n=Number(b.dataset.priority==='1')-Number(a.dataset.priority==='1');
   if(n)return n;
   if(a.dataset.priority==='1')return 0;
  }
  return (time(a)-time(b))*(mode==='closed'?-1:1);
 });
 rows.forEach(r=>{r.hidden=!shown.includes(r)});
 shown.forEach(r=>list.append(r));
 get('.rf-empty').hidden=!!shown.length;get('.rf-thead').hidden=!shown.length;
 get('.rf-meta span').textContent=loc(shown.length+'件  ·  行を開くと応募条件と公式資料を表示',shown.length+' results · Open a row for eligibility and sources');
}
function reset(){mode='active';search.value=group.value=route.value='';order.value='priority'}
function link(){
 const r=rows.find(r=>'#'+r.id===location.hash);
 if(r){reset();mode=['watch','closed'].includes(r.dataset.status)?r.dataset.status:'active';render();r.open=true;r.scrollIntoView({block:'start'})}
 if(location.hash==='#sources')get('#sources').scrollIntoView();
}
tabs.forEach(b=>b.onclick=()=>{mode=b.dataset.mode;render()});
[route,group,order].forEach(s=>s.onchange=render);search.oninput=()=>{mode=search.value.trim()?'all':'active';render()};
get('#rf-reset').onclick=()=>{reset();render()};
get('.rf-tools').hidden=false;updateDates();render();link();
window.addEventListener('hashchange',link);
})();