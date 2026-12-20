'use strict';
const $=s=>document.querySelector(s), num=n=>String(n).padStart(2,'0'),nameOf=m=>METHODS[m][0];
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const money=n=>n.toLocaleString('en-US',{maximumFractionDigits:1,minimumFractionDigits:1});
const key='minelab:selection:v1', modal=$('#modal');
const blank=()=>({stage:0,first:'',choice:'',facts:[],risk:null,note:''});
const fresh=()=>({at:0,work:CASES.map(blank)});
let state=fresh(), stress=0;
try{const saved=JSON.parse(localStorage.getItem(key));if(saved?.work?.length===CASES.length&&CASES[saved.at])state=saved}catch{}
const current=()=>state.work[state.at], project=()=>CASES[state.at], done=()=>state.work.filter(w=>w.stage===2).length;
function save(){
 try{localStorage.setItem(key,JSON.stringify(state));$('#save').textContent='このブラウザに自動保存'}
 catch{$('#save').textContent='端末保存が使えません。画面を閉じる前に成績を印刷してください。'}
}
function props(c,revised){
 return c.opts.map(o=>{let a=o.slice();if(revised&&c.change?.[0]===o[0])a[c.change[1]]=c.change[2];return a});
}
function estimate(c,o,pct=0){
 let [mt,value,process]=c.econ,[,rec,dil,unit,capital,strip,waste]=o;
 let ore=mt*rec/100, feed=ore*(1+dil/100),revenue=ore*value*(1+pct/100),cost=feed*(unit+process)+ore*strip*waste;
 return {ore,feed,revenue,cost,net:revenue-cost-capital};
}
const best=c=>c.stop?'hold':c.opts.find(o=>o[7]===50)[0];
function grade(c,w){
 const tech=w.choice==='hold'?(c.stop?50:10):c.opts.find(o=>o[0]===w.choice)[7];
 const facts=w.facts.filter(n=>c.keys.includes(n)).length*15, risk=w.risk===c.key?20:0;
 const score=tech+facts+risk;
 return {tech,facts,risk,score,pass:tech===50&&score>=80&&risk===20};
}
function choice(id,v,label){return '<button class="select" data-act="'+id+'" data-v="'+v+'">'+label+'</button>'}
function economy(c,w){
 let rows=props(c,w.stage);
 return '<div class="flex"><h2>工法別の概算収支</h2><small>百万 USD</small></div>'+
 '<div class="market"><label for="market">鉱石単価の変動</label><input id="market" type="range" min="-20" max="20" step="5" value="'+stress+'"><output id="pct" for="market"></output><button class="plain" data-act="base">基準に戻す</button></div>'+
 '<div class="scroll"><table><thead><tr><th>候補</th><th>実収率</th><th>混入率</th><th>初期投資</th><th>差引収支</th></tr></thead><tbody>'+rows.map((o,i)=>'<tr><th>'+nameOf(o[0])+'</th><td>'+o[1]+'%</td><td>'+o[2]+'%</td><td>'+o[4].toLocaleString('en-US')+'</td><td id="net'+i+'"></td></tr>').join('')+'</tbody></table></div>'+
 '<p class="fine">全期間の単純合計です。単価の変更は感度分析用で、採点は基準単価で行います。</p>'+
 '<details><summary>費用の内訳と計算式</summary>'+
 '<p>基準単価は回収した鉱石 1 t あたり '+c.econ[1]+' USD、処理・現場共通費は処理原鉱 1 t あたり '+c.econ[2]+' USD。単価には品位・選鉱実収・販売条件を織り込み済みです。</p>'+
 '<div class="scroll"><table><tr><th>候補</th><th>採掘費<br>$/t 原鉱</th><th>剝土比<br>t/t 鉱石</th><th>土岩費<br>$/t 土岩</th><th>原鉱<br>百万 t</th><th>操業費<br>百万 $</th><th>損益分岐<br>$/t 鉱石</th></tr>'+
 rows.map(o=>{let e=estimate(c,o);return '<tr><th>'+nameOf(o[0])+'</th><td>'+o[3]+'</td><td>'+(o[5]||'—')+'</td><td>'+(o[6]||'—')+'</td><td>'+money(e.feed)+'</td><td>'+money(e.cost)+'</td><td>'+money((e.cost+o[4])/e.ore)+'</td></tr>'}).join('')+'</table></div>'+
 '<p>回収鉱石量 ＝ 原位置鉱量 × 採鉱実収率<br>処理原鉱量 ＝ 回収鉱石量 ×（1 ＋ 混入率）<br>操業費 ＝ 処理原鉱量 ×（採掘費 ＋ 共通費）＋ 回収鉱石量 × 剝土比 × 土岩費<br>差引収支 ＝ 回収鉱石量 × 変動後の単価 − 操業費 − 初期投資</p><p>損益分岐単価 ＝（操業費 ＋ 初期投資）÷ 回収鉱石量。混入率は回収鉱石に対する無価値な混入物の質量比です。剝土は混入に含めません。坑内の開発費は初期投資・採掘費に含めます。税、割引、工期、閉山費は除外し、設備能力の制約は別途検討します。表示のみ四捨五入しています。</p></details>';
}
function recalc(){
 $('#pct').textContent=(stress>0?'+':'')+stress+'%';
 props(project(),current().stage).forEach((o,i)=>{
 let n=estimate(project(),o,stress).net, el=$('#net'+i);
 el.textContent=(n>0?'+':'')+money(n);el.className=n<0?'neg':'pos';
 });
}
function factsheet(c,w){
 const [,depth,span,width,dip]=c.geom;
 return '<section class="card sheet"><div class="flex pad"><h2>鉱床断面図 <small>A — A′</small></h2><label class="toggle"><input type="checkbox" checked id="bh">試錐孔を表示</label></div>'+
 section(c,state.at)+'<div class="legend"><span>対象鉱体</span><span>試錐孔（想定）</span><small>模式図・横縮尺と層厚は強調</small></div>'+
 '<dl>'+[['上端深度',depth+' m'],['傾斜',dip+'°'],['断面上の幅',width+' m'],[c.geom[0]==='bed'?'鉛直層厚':'上下の広がり',span+' m'],['原位置鉱量',c.econ[0]+' 百万 t'],['平均品位・品質',c.grade]].map(a=>'<div><dt>'+a[0]+'</dt><dd>'+a[1]+'</dd></div>').join('')+'</dl>'+
 '<div class="notes"><h3>岩盤・地質</h3><p>'+c.field+'</p><h3>開発条件</h3><p>'+c.note+'</p></div></section>';
}
function reportUpdate(c) {
 let change='';
 if(c.change){
 const o=c.opts.find(a=>a[0]===c.change[0]),diff=estimate(c,props(c,true).find(a=>a[0]===o[0])).net-estimate(c,o).net;
 change='<div>基準収支の変化　'+nameOf(o[0])+'　<b>'+(diff>0?'+':'')+money(diff)+' 百万 USD</b></div>';
 }
 return '<aside><b>追加調査報告</b><p>'+c.update+'</p>'+change+'</aside>';
}
function decision(c,w){
 return '<section class="card decide"><div class="step">STEP 0'+(w.stage+1)+' / 03　'+(w.stage?'再評価':'初期検討')+'</div><h2>'+(w.stage?'次の審査に進める案は？':'どの採掘法を提案しますか？')+'</h2>'+
 '<p class="hint">'+(w.stage?'仮案は「'+nameOf(w.first)+'」。追加調査と改訂収支を踏まえ、案を維持または変更してください。':'断面・開発条件・収支を比較して仮案を選びます。追加調査後に変更できます。')+'</p>'+
 c.opts.map(o=>o[0]).concat('hold').map((id,i)=>'<button class="option" data-act="pick" aria-pressed="'+(w.choice===id)+'" data-v="'+id+'"><span class="letter">'+('ABC–'[i])+'</span><span><b>'+nameOf(id)+'</b><small>'+METHODS[id][2]+'</small></span><i></i></button>').join('')+
 (w.stage?'<fieldset><legend>重視した根拠 <span id="count"></span></legend>'+c.why.map((v,i)=>'<label><input type="checkbox" name="facts" value="'+i+'" '+(w.facts.includes(i)?'checked':'')+'>'+v+'</label>').join('')+'</fieldset><fieldset><legend>安全・環境上、最優先の対応は？</legend>'+c.risk.map((v,i)=>'<label><input type="radio" name="risk" value="'+i+'" '+(w.risk===i?'checked':'')+'>'+v+'</label>').join('')+'</fieldset><label for="memo">審査メモ（任意・この端末に保存）</label><textarea id="memo" rows="3" maxlength="500" placeholder="見直した点や、他案を退けた理由など">'+esc(w.note)+'</textarea>':'')+
 '<button class="primary" id="next" data-act="next">'+(w.stage?'最終案を提出して講評を見る':'仮案を決めて追加調査へ')+'　→</button><small id="status" role="status"></small></section>';
}
function refresh(){
 const w=current();
 document.querySelectorAll('.option').forEach(btn=>btn.setAttribute('aria-pressed',String(w.choice===btn.dataset.v)));
 if(w.stage===1){
 $('#count').textContent=w.facts.length+' / 2';
 document.querySelectorAll('[name=facts]').forEach(el=>{el.disabled=!el.checked&&w.facts.length===2});
 }
 const msg=!w.choice?'仮案を1つ選択してください':w.stage&&w.facts.length!==2?'根拠を2つ選択してください':w.stage&&w.risk===null?'対応を1つ選択してください':'';
 $('#next').disabled=!!msg;$('#status').textContent=msg;
}
function feedback(c,w){
 const g=grade(c,w);
 return '<section class="card verdict"><div class="step">STEP 03 / 03　技術審査</div><div class="flex"><h2>'+(g.pass?'到達基準をクリア':!g.tech?'必須条件を満たしていません':'再検討しましょう')+'</h2><strong>'+g.score+'<small> / 100</small></strong></div>'+
 '<p>工法 '+g.tech+'/50　 根拠 '+g.facts+'/30　 対応 '+g.risk+'/20</p>'+
 '<p>仮案　'+nameOf(w.first)+'<br>最終　'+nameOf(w.choice)+'</p><h3>推奨判断と他案の評価</h3>'+
 props(c,true).concat([['hold',0,0,0,0,0,0,c.stop?50:10,c.stop?'必要な水理評価が終わるまで、すべての案を保留します。':'追加検証は必要ですが、現段階では比較を進められる案があります。']]).sort((a,b)=>b[7]-a[7]).map(o=>'<div class="review '+(o[7]===50?'recommended':'')+'"><b>'+(o[7]===50?'推奨　':'')+nameOf(o[0])+'　'+o[7]+'点</b>'+(w.choice===o[0]?'〈提出案〉':'')+'<p>'+o[8]+'</p></div>').join('')+
 '<h3>判断を支える根拠</h3>'+c.keys.map(i=>'<p>'+(w.facts.includes(i)?'✓ 選択済み':'△ 見落とし')+'　'+c.why[i]+'</p>').join('')+w.facts.filter(i=>!c.keys.includes(i)).map(i=>'<p class="neg">根拠不十分　'+c.why[i]+'</p>').join('')+
 '<h3>優先する対応</h3><p>'+(g.risk?'✓ ':'')+c.risk[c.key]+'</p>'+(g.risk?'':'<p class="neg">提出した対応　'+c.risk[w.risk]+'</p>')+
 '<p>'+REVIEW[CASES.indexOf(c)]+'</p>'+(w.note?'<h3>審査メモ</h3><p class="memo">'+esc(w.note)+'</p>':'')+'<aside><b>グループ討議</b><p>'+c.discuss+'</p></aside>'+
 '<button data-act="advance" class="primary">'+(done()===CASES.length?'総合成績を見る':'次の未提出案件へ　→')+'</button><button class="plain retry" data-act="retry">この案件をやり直す</button></section>';
}
function render(move=true){
 const c=project(),w=current();
 $('#lab').innerHTML='<div class="progress"><button class="plain" data-act="list">案件一覧 ▾</button><div class="nums">'+CASES.map((item,i)=>'<button data-act="jump" data-v="'+i+'" title="'+item.title+'" aria-label="'+num(i+1)+' '+item.title+(state.work[i].stage===2?' 提出済み':'')+'" aria-current="'+(i===state.at)+'" class="'+(state.work[i].stage===2?'finished':'')+'">'+num(i+1)+'</button>').join('')+'</div><span>提出済み　<b>'+done()+' / '+CASES.length+'</b></span></div>'+
 '<div class="title"><span class="case">CASE '+num(state.at+1)+'</span><h1 tabindex="-1">'+c.title+'</h1><span class="tag">'+c.level+'</span><span>'+c.region+'　／　'+c.shape+'</span></div>'+
 (w.stage?reportUpdate(c):'')+'<div class="grid"><div class="left">'+factsheet(c,w)+'<section class="card budget">'+economy(c,w)+'</section></div>'+(w.stage===2?feedback(c,w):decision(c,w))+'</div>';
 recalc();if(w.stage!==2)refresh();save();
 if(move){$('h1').focus({preventScroll:true});window.scrollTo(0,0)}
}
function show(title,html){
 $('#dialogtitle').textContent=title;$('#body').innerHTML=html;
 if(!modal.open)modal.showModal();modal.scrollTop=0;
}
function guide(){
 show('研修ガイド','<h3>目的と進め方</h3><p>あなたは開発計画の担当者です。次の調査段階へ進める工法を提案してください。全9件を通しても、案件一覧から1件だけを選んでも演習できます。</p>'+
 '<ol><li>断面と収支から仮案を選びます。最初の判断は採点しません。</li><li>追加報告で前提が変わります。最終案・根拠2つ・優先対応を選び、再評価の理由をメモします。</li><li>講評で他案と比較します。討議では条件を1つ変え、どの判断が変わるか説明してください。</li></ol>'+
 '<h3>採点基準</h3><p>推奨判断50点、重要な根拠各15点、優先対応20点。推奨判断と優先対応が一致し合計80点以上で到達です。代替案には部分点があります。必須条件を欠く案は工法0点で、収益性にかかわらず未到達です。自由記述は講師との討議用です。</p>'+
 '<h3>講師向けの使い方</h3><p>例として、案件01で収支の読み方を確認し、03で地域協定、08で岩盤条件、09で審査の前提を扱います。個人検討5分、追加資料の検討5分、班別討議5分が1件の目安です。成績表から提出内容を印刷できます。</p>'+
 '<p>架空の断面と仮定値を使う入門演習です。寸法は数値欄を参照してください。BH は試錐孔の例で、実測データではありません。採点は教材独自のもので、資格判定や実鉱山の安全評価には使えません。社内での正式採用前に鉱山技術者と自社基準への適合を確認してください。</p>'+
 '<h3>工法メモ</h3>'+Object.values(METHODS).slice(0,-1).map(a=>'<p><b>'+a[1]+'　'+a[0]+'</b><br>'+a[2]+'</p>').join('')+
 '<h3>学習資料</h3><p>ペンシルベニア州立大学 MNG 230（英語）<br>'+[[811,'工法の選択'],[826,'露天採掘'],[827,'坑内採掘'],[910,'崩落を伴う工法'],[912,'サブレベルケービング']].map(a=>'<a target="_blank" rel="noopener" href="https://courses.ems.psu.edu/mng230/node/'+a[0]+'">'+a[1]+' ↗</a>').join('　')+'</p><p><a href="https://www.nsw.gov.au/departments-and-agencies/subsidence-advisory/mine-subsidence" target="_blank" rel="noopener">NSW州政府　採掘に伴う地盤沈下 ↗</a></p>');
}
function report(){
 let total=0,success=0;
 let entries=state.work.map((w,i)=>{
 if(w.stage!==2)return '';
 let c=CASES[i],g=grade(c,w);total+=g.score;success+=Number(g.pass);
 return '<article><h3>'+num(i+1)+'　'+c.title+'　'+g.score+'点 ・ '+(g.pass?'到達':'要検討')+'</h3><p>仮案　'+nameOf(w.first)+'　→　'+nameOf(w.choice)+'<br>推奨　'+nameOf(best(c))+'<br>工法 '+g.tech+'/50　 根拠 '+g.facts+'/30　 対応 '+g.risk+'/20</p><p>'+w.facts.map(k=>(c.keys.includes(k)?'○ ':'× ')+c.why[k]).join('<br>')+'<br>'+(g.risk?'○ ':'× ')+c.risk[w.risk]+'</p><p class="memo">'+esc(w.note)+'</p><p>討議　'+c.discuss+'</p></article>';
 }).join('');
 show('採掘法選定演習　成績表','<p class="printonly">受講者名　　　　　　　　　　　　　　　研修日　　　　　年　　　月　　　日</p><h3>提出 '+done()+' / 9 件　 到達 '+success+' 件　 平均 '+(done()?(total/done()).toFixed(1)+' 点':'—')+'</h3><p>提出済みの最新結果を集計します。到達には推奨判断と優先対応の一致、80点以上が必要です。</p>'+
 (done()?'<button class="primary" data-act="print">印刷 / PDF に保存</button>':'')+entries+'<p class="fine">回答とメモはこのブラウザにのみ保存されます。共用端末では研修後に記録を消去してください。</p><button class="plain neg" data-act="clear">全案件の記録を消去</button>');
}
function go(i){if(modal.open)modal.close();state.at=i;stress=0;render()}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');if(!b||b.disabled)return;
 const act=b.dataset.act,v=b.dataset.v,w=current();
 switch(act){
 case 'guide':guide();break;
 case 'close':modal.close();break;
 case 'jump':go(Number(v));break;
 case 'list':show('案件一覧',CASES.map((c,i)=>choice('jump',i,'<b>'+num(i+1)+'　'+c.title+'</b><small>'+c.level+' ・ '+['仮案','再評価','提出済み'][state.work[i].stage]+'</small>')).join(''));break;
 case 'report':report();break;
 case 'print':{
 const paper=document.createElement('div');paper.id='paper';
 paper.innerHTML='<h2>採掘法選定演習　成績表</h2>'+$('#body').innerHTML;
 document.body.append(paper);modal.close();window.print();paper.remove();report();break;
 }
 case 'clear':show('全案件の記録を消去しますか？','<p>すべての提出結果、途中の回答とメモが消えます。元に戻せません。</p>'+choice('close','','キャンセル')+choice('wipe','','すべて消去する'));break;
 case 'wipe':state=fresh();go(0);break;
 case 'retry':show('この案件をやり直しますか？','<p>この案件の回答とメモを消去します。</p>'+choice('close','','キャンセル')+choice('reset','','回答を消してやり直す'));break;
 case 'reset':state.work[state.at]=blank();go(state.at);break;
 case 'base':stress=0;$('#market').value=0;recalc();break;
 case 'pick':w.choice=v;refresh();save();break;
 case 'next':
 if(!w.stage){w.first=w.choice;stress=0}
 w.stage++;render();break;
 case 'advance':
 if(done()===CASES.length){report();break}
 for(let j=1;j<=CASES.length;j++){let i=(state.at+j)%CASES.length;if(state.work[i].stage!==2){go(i);break}}break;
 }
});
document.addEventListener('input',e=>{
 const el=e.target,w=current();
 if(el.id==='market'){stress=Number(el.value);recalc();return}
 if(el.id==='bh'){$('.drill').style.display=el.checked?'':'none';return}
 if(el.id==='memo')w.note=el.value;
 else if(el.name==='facts')w.facts=Array.from(document.querySelectorAll('[name=facts]:checked'),x=>Number(x.value));
 else if(el.name==='risk')w.risk=Number(el.value);
 else return;
 refresh();save();
});
render(false);
