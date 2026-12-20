// Illustrative geological sections. Only the depth scale is quantitative.
function section(c,idx) {
 const [type,z,span,width,dip]=c.geom, bed=type==='bed', vein=type==='vein';
 const fall=bed?width*Math.tan(dip*Math.PI/180):0;
 const scale=199/(z+span+fall), top=87+z*scale, bottom=top+span*scale;
 const half=vein?Math.max(6,Math.min(38,width*0.32)):0;
 const start=vein?279:104, end=vein?start+Math.cos(Math.PI*dip/180)*440:657;
 const y=top+fall*scale, h=Math.max(9,span*scale), mid=(top+bottom)/2;
 const ore=bed?'M89 '+top+' L660 '+y+' v'+h+' L89 '+(top+h)+'Z':
 vein?'M'+(start-half)+' '+top+'h'+(2*half)+' L'+(end+half)+' '+bottom+'h-'+(2*half)+'Z':
 'M138 '+(mid+7)+' Q155 '+(top+34)+' 241 '+(top+21)+' L302 '+(top+5)+' Q338 '+(top-5)+' 381 '+(top+5)+' L435 '+(top+15)+' 478 '+(top+13)+' Q540 '+(top+18)+' 569 '+mid+' L531 '+(bottom-28)+' 454 '+(bottom-10)+' 387 '+bottom+' 289 '+(bottom-3)+' 198 '+(bottom-24)+'Z';
 let seed=idx*37+21;
 function rand(){seed=seed*16807%2147483647;return seed/2147483647}
 const repeat=(n,draw)=>Array.from({length:n},(_,i)=>draw(i)).join('');
 const mountain=(base,amplitude,col)=>'<polygon fill="'+col+'" points="0,100 '+repeat(51,i=>i*15+','+(base-amplitude*(Math.sin(i*.33)+rand()*.8+Math.sin(i*.75)*.52))+' ')+'750,100"/>';
 const unit=[10,20,25,50,100,150,200,250,300,400].find(n=>n*scale>=35);
 const holes=[192,337,495];
 const blue=['#c6ad88','#9a8775','#86867e','#697b7c','#586971','#495e66','#3a505c'];
 const ox=bed?380:vein?(start+end)/2:355, oy=bed?(top+y+h)/2:mid;
 const tagY=Math.min(274,Math.max(129,oy-15));
 return '<svg class="section" viewBox="0 0 740 312" role="img" aria-label="'+c.title+'の模式断面。上端深度 '+z+' m、傾斜 '+dip+' 度。">'+
 '<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#abcdde"/><stop offset="1" stop-color="#e7eee7"/></linearGradient>'+
 '<linearGradient id="metal" x2=".35" y2="1"><stop stop-color="#ffba59"/><stop offset=".53" stop-color="#e77a38"/><stop offset="1" stop-color="#ae4928"/></linearGradient>'+
 '<pattern id="veins" width="163" height="82" patternUnits="userSpaceOnUse" patternTransform="rotate(-13)"><path fill="none" stroke="#152a32" opacity=".29" d="M-3 4L34 7 78 5 122 12 168 4M0 52L28 53 55 50 97 56 137 51 165 52M16 6l-5 18 7 28m13-24 8-12-2-9M112 10l7 19-6 25 4 29M73 54l5 11-10 14M0 65l49 5 32-2"/>'+
 repeat(120,()=>'<path stroke="#fff" stroke-opacity=".17" stroke-width="1.3" d="M'+rand()*163+' '+rand()*82+'l'+rand()*8+' '+(rand()*2-1)+'"/>')+'</pattern>'+
 '<pattern id="ore" width="72" height="40" patternUnits="userSpaceOnUse">'+repeat(50,i=>'<path fill="'+['#7e351e','#ffd481','#ffce76'][i%3]+'" opacity=".55" d="M'+rand()*72+' '+rand()*40+'l'+(2+rand()*6)+' -3 -2 5z"/>')+'</pattern></defs>'+
 '<rect width="740" height="110" fill="url(#sky)"/>'+mountain(57,21,'#95b6bf')+mountain(69,16,'#70939c')+mountain(80,10,'#527778')+
 repeat(165,()=>{let x=rand()*740,r=4+rand()*18;return Math.abs(x-410)<45?'':'<path fill="#254d4e" opacity=".87" d="M'+x+' 87l'+r*.28+' -'+r+' '+r*.28+' '+r+'z"/>'})+
 '<path fill="#ece1c4" d="M389 88V68h43v20z"/><path fill="#384c55" d="M384 69l10-9h33l10 9zM396 88V74h10v14M411 74h15v6h-15z"/>'+
 '<rect y="87" width="740" height="225" fill="#344853"/>'+
 blue.map((color,i)=>'<path fill="'+color+'" d="M0 87H740V'+(105+i*32)+'q-116 -17 -248 8t-258 -4T0 '+(103+i*32)+'Z"/>').reverse().join('')+
 '<path fill="#3f5b4a" d="M0 85h740v6L520 93 389 91 144 94 0 90Z"/><rect y="92" width="740" height="220" fill="url(#veins)"/>'+
 '<path fill="url(#metal)" stroke="#ffe0a7" stroke-width="2" d="'+ore+'"/><path fill="url(#ore)" d="'+ore+'"/>'+
 '<g class="drill">'+holes.map((x,i)=>'<path d="M'+x+' 81v214" stroke="#26373c" stroke-width="4" opacity=".8"/><path d="M'+x+' 81v214" stroke="#fff" stroke-width="2" stroke-dasharray="7 4"/><path d="M'+(x-6)+' 82h12l-6 8z" fill="#192d36"/><rect x="'+(x-27)+'" y="57" width="54" height="22" fill="#192f3b" rx="3"/><text x="'+x+'" y="73" fill="white" font-size="14" text-anchor="middle">BH-0'+(i+1)+'</text>').join('')+'</g>'+
 '<path fill="#132e3d" opacity=".82" d="M0 74h68v238H0z"/>'+
 repeat(Math.floor(216/(unit*scale))+1,i=>'<g transform="translate(0 '+(87+i*unit*scale)+')"><path d="M59 0h9" stroke="white"/><path d="M68 0h672" stroke="white" stroke-opacity=".22" stroke-dasharray="3 6"/><text fill="#fff" font-size="15" text-anchor="end" x="52" y="5">'+i*unit+'</text></g>')+
 '<g fill="#163344" font-weight="700" font-size="16"><text x="14" y="25">深度 m</text><text x="681" y="25">W → E</text></g>'+
 '<path stroke="#fff" fill="none" stroke-width="1.7" d="M'+ox+' '+oy+'L539 '+tagY+'h29"/><circle cx="'+ox+'" cy="'+oy+'" r="5" fill="#fff"/>'+
 '<rect x="562" y="'+(tagY-17)+'" width="156" height="34" rx="4" fill="#152e3d"/><text x="640" y="'+(tagY+6)+'" text-anchor="middle" font-size="17" font-weight="bold" fill="white">'+c.mineral+'・対象層</text></svg>';
}
