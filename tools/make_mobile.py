"""Turn a recorded war (tools/record_war.py: <name>.rlr + <name>.json) into ONE small self-contained page that plays on a phone:
plain 2D canvas, half-day steps, territory colours, unit dots per province, battles, depots, tap for details.

  python tools/make_mobile.py runs/replays/war out.html [--title "..."] [--step 12]
"""
import base64, json, os, re, sys, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlr_tools as R

PAGE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>__TITLE__</title><style>
html,body{margin:0;height:100%;background:#0d1117;color:#e6edf3;font:14px/1.35 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans KR",sans-serif;overflow:hidden;overscroll-behavior:none}
#wrap{display:flex;flex-direction:column;height:100%}
#top{padding:8px 12px 4px;display:flex;justify-content:space-between;align-items:baseline;gap:8px}
#top b{font-size:15px}#day{font-variant-numeric:tabular-nums;color:#9da7b3;white-space:nowrap}
#mapbox{position:relative;flex:0 0 62%;min-height:150px;touch-action:none;background:#0a1622;overflow:hidden}
#zb{position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:6px}#zb button{width:40px;min-width:40px;height:40px;padding:0;font-size:20px;background:rgba(33,38,45,.9)}
body.wide #mapbox{flex:1 1 0}body.wide #list,body.wide #legend,body.wide #stats{display:none}
@media(min-width:900px){#wrap{display:grid;grid-template-columns:minmax(0,1fr) 380px;grid-template-rows:auto auto minmax(0,1fr) auto auto;height:100%}#top{grid-column:1/3}#mapbox{grid-column:1;grid-row:3;min-height:0}#ctl{grid-column:1;grid-row:4}#legend{grid-column:1;grid-row:5;padding-bottom:8px}#stats{grid-column:2;grid-row:4/6;padding-top:8px}#list{grid-column:2;grid-row:3;border-top:0;border-left:1px solid #21262d;font-size:14px}body.wide #wrap{grid-template-columns:minmax(0,1fr) 0}}
canvas{position:absolute;left:0;top:0;width:100%;height:100%}
#tip{position:absolute;left:8px;top:8px;max-width:75%;background:rgba(13,17,23,.88);border:1px solid #30363d;border-radius:8px;padding:6px 9px;font-size:13px;display:none}
#ev{position:absolute;left:8px;bottom:6px;right:8px;font-size:12px;color:#fff;text-shadow:0 1px 2px #000;pointer-events:none}
#ctl{padding:6px 12px;display:flex;align-items:center;gap:10px}
button{background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:8px;font-size:15px;padding:8px 12px;min-width:44px}
button.on{background:#1f6feb;border-color:#1f6feb}
input[type=range]{flex:1;height:32px;accent-color:#58a6ff}
#stats{padding:0 12px 4px;color:#9da7b3;font-size:12.5px;font-variant-numeric:tabular-nums}
#list{flex:1 1 0;overflow-y:auto;padding:2px 12px 10px;font-size:13px;border-top:1px solid #21262d;-webkit-overflow-scrolling:touch}
.row{display:flex;align-items:center;gap:2px 8px;padding:4px 0;flex-wrap:wrap}.sw{width:12px;height:12px;border-radius:3px;flex:none}
.row span.n{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.row span.v{color:#9da7b3;font-variant-numeric:tabular-nums;flex:1 1 100%;padding-left:20px;font-size:12.5px}
.dead{opacity:.45;text-decoration:line-through}.sel{background:#161b22;border-radius:6px}
#log{position:relative;padding:2px 12px 6px;display:flex;gap:8px;align-items:flex-start;font-size:12.5px;color:#e6edf3}#logn{flex:1;min-height:34px;max-height:52px;overflow:hidden}#logn div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#logn div:first-child{color:#ffd33d}#logn small{color:#9da7b3}#logb{font-size:12px;padding:5px 8px;white-space:nowrap}#logall{display:none;position:absolute;z-index:9;left:12px;right:12px;top:100%;max-height:60vh;overflow-y:auto;background:#161b22;border:1px solid #30363d;border-radius:8px;padding:6px 10px}#logall.on{display:block}#logall div{padding:3px 0;cursor:pointer;border-bottom:1px solid #21262d}#logall div.fut{color:#6e7681}
@media(min-width:900px){#log{grid-column:1/3;grid-row:2}}
#legend{font-size:11.5px;color:#9da7b3;padding:0 12px 4px}
#stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(86px,1fr));gap:4px}#stats .tile{background:#161b22;border:1px solid #21262d;border-radius:6px;padding:4px 7px}#stats .tile b{display:block;color:#e6edf3;font-size:14px}#stats .tile span{font-size:11px}#stats .mk{grid-column:1/-1;font-size:11.5px}
#tabs{display:flex;gap:6px;padding:6px 0 4px;position:sticky;top:0;background:#0d1117;z-index:2;flex-wrap:wrap}#tabs button{font-size:12.5px;padding:5px 10px;min-width:0}#tabs .gap{flex:1}
table.t{width:100%;border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}table.t th{text-align:right;color:#9da7b3;font-weight:500;padding:4px 4px;border-bottom:1px solid #30363d;cursor:pointer;white-space:nowrap}table.t th:first-child,table.t td:first-child{text-align:left}table.t th.on{color:#e6edf3}
table.t td{text-align:right;padding:4px 4px;border-bottom:1px solid #161b22;white-space:nowrap}table.t td.nm{max-width:130px;overflow:hidden;text-overflow:ellipsis}table.t td.nm .sw{display:inline-block;vertical-align:-1px;margin-right:6px}table.t td.nm small{color:#6e7681;margin-left:4px}
table.t td.bar{background:linear-gradient(90deg,rgba(88,166,255,.30) var(--w),transparent 0)}table.t tr.row{cursor:pointer;display:table-row}
table.kv{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}table.kv caption{text-align:left;font-weight:600;padding:4px 0}table.kv td{padding:3px 4px;border-bottom:1px solid #161b22;vertical-align:top}table.kv td:first-child{color:#9da7b3;white-space:nowrap;width:1%}
#gbox{position:relative}#gc{position:static;display:block;width:100%;height:240px;touch-action:none}#gt{position:absolute;top:4px;left:48px;background:rgba(13,17,23,.92);border:1px solid #30363d;border-radius:6px;padding:4px 7px;font-size:12px;pointer-events:none;display:none;font-variant-numeric:tabular-nums}
.hb{display:grid;grid-template-columns:96px 1fr auto;gap:6px;align-items:center;font-size:12.5px;padding:2px 0;cursor:pointer}.hb .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hb .nm .sw{display:inline-block;vertical-align:-1px;margin-right:6px}.hb .tr{height:10px;background:#161b22;border-radius:4px;overflow:hidden}.hb .tr i{display:block;height:100%;border-radius:0 4px 4px 0}.hb .vv{color:#9da7b3;font-variant-numeric:tabular-nums}
#gcap{font-size:11.5px;color:#9da7b3;padding:2px 0 6px}
@media(max-width:899px){#mapbox{flex-basis:44%}#stats{display:flex;overflow-x:auto;scrollbar-width:none}#stats .tile{flex:none;display:flex;gap:5px;align-items:baseline;padding:3px 7px}#stats .tile b{display:inline;font-size:13px}#stats .mk{flex:none;white-space:nowrap;align-self:center}#gc{height:200px}}
</style></head><body><div id="wrap">
<div id="top"><b>__TITLE__</b><span id="day"></span></div>
<div id="log"><div id="logn"></div><button id="logb">기록 전체</button><div id="logall"></div></div>
<div id="mapbox"><canvas id="c"></canvas><div id="tip"></div><div id="ev"></div><div id="zb"><button id="zi">+</button><button id="zo">−</button><button id="fit">⤢</button><button id="wide">☰</button></div></div>
<div id="ctl"><button id="play">▶</button><input id="sl" type="range" min="0" value="0"><button id="spd">1x</button></div>
<div id="stats"></div>
<details id="legend"><summary>지도 보는 법</summary>점 = 그 지역의 유닛 수, 빨간 고리 = 돌격 중, 흰 네모 = 보급 거점, 주황 마름모 = 도시(클수록 산출이 큼, 확대하면 이름), ★ = 수도, 연한 갈색 선 = 도로, 검고 흰 점선 = 철도. 지도는 끌어서 옮기고 두 손가락, 휠, + − 단추로 확대합니다. ⤢ = 화면에 꽉 채움과 세계 전체 보기 전환, ☰ = 목록 숨기고 지도만 크게. 지역이나 진영을 누르면 자세히 나옵니다.</details>
<div id="list"><div id="tabs"><button data-tab="t" class="on">표</button><button data-tab="g">그래프</button><span class="gap"></span><span id="mets"></span></div><div id="tbl"></div><div id="gpane" style="display:none"><div id="gbox"><canvas id="gc"></canvas><div id="gt"></div></div><div id="gcap"></div><div id="gbars"></div></div></div></div>
<script>
function YR(i){return DATA.years?(DATA.yr?DATA.yr[i]:Math.round(DATA.t[i]*DATA.years/DATA.t[DATA.t.length-1]))+'년':Math.floor(DATA.t[i]/24+1)+'일차'}
function MEN(v){return v>=1e4?(v/1e4).toFixed(v>=1e5?0:1)+'만':Math.round(v).toLocaleString()}
const GOOD={steel:'철강',oil:'석유',rare:'희귀 금속',coal:'석탄',rubber:'고무'};
function PF(v){v=v*1000;return v>=1e8?(v/1e8).toFixed(1)+'억':v>=1e4?Math.round(v/1e4).toLocaleString()+'만':Math.round(v)+''}
const POLW={natalist:'다산 장려',equality:'남녀평등',planning:'가족계획',light:'가벼운 병역',mass:'대규모 징집',total:'총동원',urban:'도시 집중',rural:'농촌 유지',open:'국경 개방',public:'공공 보건',autonomy:'자치 허용',assimilate:'동화 정책'};
function POLK(s){return s.split('/').map(x=>POLW[x]).filter(Boolean).join(', ')}

const DATA=__DATA__;
const b64=s=>{const b=atob(s),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return a};
const RES=DATA.res||1,GW=DATA.gw,GH=DATA.gh,P=DATA.px.length,NF=DATA.factions.length,F=DATA.t.length;
const cellsB=b64(DATA.cells),cells=new Int16Array(cellsB.buffer);
const cnt=b64(DATA.counts);                       // F x P unit counts (0-255, x COUNT_DIV)
const COL=DATA.colors;const land=DATA.land;
// ownership per frame, rebuilt from changes
const own=[];{let cur=Int8Array.from(DATA.owner0);own.push(cur);for(let f=1;f<F;f++){cur=cur.slice();const ch=DATA.changes[f]||[];for(let i=0;i<ch.length;i+=2)cur[ch[i]]=ch[i+1];own.push(cur)}}
const off=document.createElement('canvas');off.width=GW;off.height=GH;const octx=off.getContext('2d');const img=octx.createImageData(GW,GH);
const c=document.getElementById('c'),ctx=c.getContext('2d'),box=document.getElementById('mapbox');
let fr=0,playing=false,speed=1,sel=-1,selP=-1,cam={x:GW/2,y:GH/2,s:1},lastPaint=-1,lastSel=-2;
function paintMap(){const o=own[fr],d=img.data;for(let i=0;i<GW*GH;i++){const p=cells[i];let r=10,g=22,b=34;if(p>=0&&land[p]){const w=o[p];if(w<0){r=58;g=62;b=66}else{const k=COL[w];r=k[0];g=k[1];b=k[2];if(sel>=0&&w!==sel){r=r*.3+30;g=g*.3+32;b=b*.3+34}}
 const x=i%GW;if((x+1<GW&&cells[i+1]!==p&&cells[i+1]>=0&&o[cells[i+1]]!==w)||(i+GW<GW*GH&&cells[i+GW]!==p&&cells[i+GW]>=0&&o[cells[i+GW]]!==w)){r*=.45;g*=.45;b*=.45}}
 d[i*4]=r;d[i*4+1]=g;d[i*4+2]=b;d[i*4+3]=255}octx.putImageData(img,0,0);lastPaint=fr;lastSel=sel}
let cover=true;function fit(){const w=box.clientWidth,h=box.clientHeight;cam.s=cover?Math.max(w/GW,h/GH):Math.min(w/GW,h/GH);cam.x=GW/2;cam.y=GH/2}
function resize(){const r=devicePixelRatio||1;c.width=box.clientWidth*r;c.height=box.clientHeight*r;draw()}
function sx(x){return (x-cam.x)*cam.s+box.clientWidth/2}function sy(y){return (y-cam.y)*cam.s+box.clientHeight/2}
function draw(){const cs=cam.s*2/RES;if(lastPaint!==fr||lastSel!==sel)paintMap();const r=devicePixelRatio||1,w=box.clientWidth,h=box.clientHeight;ctx.setTransform(r,0,0,r,0,0);ctx.fillStyle='#0a1622';ctx.fillRect(0,0,w,h);
 ctx.imageSmoothingEnabled=cam.s<1;ctx.drawImage(off,sx(0),sy(0),GW*cam.s,GH*cam.s);
 ctx.strokeStyle='rgba(70,150,235,.9)';ctx.lineWidth=Math.max(1,cs*.35);ctx.lineJoin='round';for(const rv of DATA.rivers||[]){ctx.beginPath();for(let i=0;i<rv.length;i+=2){const x=sx(rv[i]),y=sy(rv[i+1]);i?ctx.lineTo(x,y):ctx.moveTo(x,y)}ctx.stroke()}
 const base=fr*P,o=own[fr],k=Math.max(.6,Math.min(3,cs*.9));
 {const LK=DATA.links||[];if(LK.length){const tt=DATA.t[fr];let j=-1;while(j+1<LK.length&&LK[j+1][0]<=tt)j++;if(j>=0){const r=LK[j];for(const lv of [1,2]){ctx.beginPath();for(let i=1;i<r.length;i+=3){if(r[i+2]!==lv)continue;ctx.moveTo(sx(DATA.px[r[i]]),sy(DATA.py[r[i]]));ctx.lineTo(sx(DATA.px[r[i+1]]),sy(DATA.py[r[i+1]]))}
   if(lv===1){ctx.setLineDash([]);ctx.strokeStyle='rgba(235,205,150,.9)';ctx.lineWidth=Math.max(.8,cs*.25);ctx.stroke()}else{ctx.setLineDash([]);ctx.strokeStyle='#111';ctx.lineWidth=Math.max(1.6,cs*.5);ctx.stroke();ctx.setLineDash([Math.max(2,cs),Math.max(2,cs)]);ctx.strokeStyle='#f2f2f2';ctx.lineWidth=Math.max(.8,cs*.25);ctx.stroke();ctx.setLineDash([])}}}}}
 for(let p=0;p<P;p++){const n=cnt[base+p];if(!n||!land[p])continue;const x=sx(DATA.px[p]),y=sy(DATA.py[p]);if(x<-9||y<-9||x>w+9||y>h+9)continue;const rad=k*(0.35+Math.sqrt(n*DATA.div)*.2);
  ctx.beginPath();ctx.arc(x,y,rad,0,7);ctx.fillStyle=(sel>=0&&o[p]!==sel)?'rgba(255,255,255,.2)':'rgba(255,255,255,.75)';ctx.fill();ctx.lineWidth=.5;ctx.strokeStyle='rgba(0,0,0,.5)';ctx.stroke()}
 const bt=DATA.battles[fr]||[];ctx.strokeStyle='#ff3b30';ctx.lineWidth=Math.max(1.5,k);for(const p of bt){ctx.beginPath();ctx.arc(sx(DATA.px[p]),sy(DATA.py[p]),4+3*k,0,7);ctx.stroke()}
 const dp=DATA.depots[Math.min(DATA.depots.length-1,fr)]||[];for(let f=0;f<NF;f++){const m=dp[f]||{};for(const d in m){const x=sx(DATA.px[d]),y=sy(DATA.py[d]),q=5+2.5*k;ctx.fillStyle='#fff';ctx.strokeStyle='#000';ctx.lineWidth=1;ctx.fillRect(x-q/2,y-q/2,q,q);ctx.strokeRect(x-q/2,y-q/2,q,q)}}
 {const q0=1.5+1.0*k;let q=q0;ctx.lineWidth=1;ctx.strokeStyle='#1a1205';ctx.fillStyle='#ff9f0a';const CY=DATA.city||[];let row=null;if(CY.length){const tt=DATA.t[fr];let j=0;while(j+1<CY.length&&CY[j+1][0]<=tt)j++;row=CY[j]}
  for(let ci=0;ci<(DATA.cities||[]).length;ci++){const c=DATA.cities[ci];const x=sx(DATA.px[c]),y=sy(DATA.py[c]);if(x<-9||y<-9||x>w+9||y>h+9)continue;if(row)q=q0*(0.55+0.5*Math.sqrt(Math.max(0,row[ci+1])/DATA.cityRef));ctx.beginPath();ctx.moveTo(x,y-q);ctx.lineTo(x+q,y);ctx.lineTo(x,y+q);ctx.lineTo(x-q,y);ctx.closePath();ctx.fill();ctx.stroke()}
  q=q0;if(cs>=5){ctx.font='10px sans-serif';ctx.textAlign='center';ctx.textBaseline='top';ctx.lineWidth=3;ctx.strokeStyle='rgba(0,0,0,.75)';ctx.fillStyle='#ffd9a0';for(const c of DATA.cities||[]){const nm=DATA.names[c];if(!nm)continue;const x=sx(DATA.px[c]),y=sy(DATA.py[c]);if(x<-40||y<-9||x>w+40||y>h+9)continue;ctx.strokeText(nm,x,y+q+1);ctx.fillText(nm,x,y+q+1)}}}
 ctx.fillStyle='#ffd60a';ctx.fillStyle='#b8860b';ctx.font=(5+2.5*k)+'px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';for(let f=0;f<NF;f++){const cp=DATA.capitals[f];if(o[cp]===f)ctx.fillText('★',sx(DATA.px[cp]),sy(DATA.py[cp]))}
 {const st=DATA.side[Math.min(DATA.side.length-1,fr)]||{};for(const z of st.sea||[]){const x=sx(DATA.px[z[0]]),y=sy(DATA.py[z[0]]),q=(z[2]===1?3:2)+1.2*k+Math.sqrt(z[3])*.5,cl=COL[z[1]];ctx.fillStyle='rgb('+cl.join(',')+')';ctx.strokeStyle=z[2]===1?'#fff':'#000';ctx.lineWidth=1;ctx.beginPath();if(z[2]===1){ctx.moveTo(x,y-q);ctx.lineTo(x+q,y);ctx.lineTo(x,y+q);ctx.lineTo(x-q,y)}else if(z[2]===2){ctx.moveTo(x,y-q);ctx.lineTo(x+q,y+q);ctx.lineTo(x-q,y+q)}else ctx.rect(x-q*.7,y-q*.7,q*1.4,q*1.4);ctx.closePath();ctx.fill();ctx.stroke()}}
 {const n=new Float64Array(NF),ax=new Float64Array(NF),ay=new Float64Array(NF);for(let p=0;p<P;p++){const f=o[p];if(f>=0&&land[p]){n[f]++;ax[f]+=DATA.px[p];ay[f]+=DATA.py[p]}}
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineJoin='round';for(let f=0;f<NF;f++){if(n[f]<6)continue;const cx=ax[f]/n[f],cy=ay[f]/n[f];let bp=-1,bd=1e18;for(let p=0;p<P;p++){if(o[p]!==f||!land[p])continue;const d=(DATA.px[p]-cx)**2+(DATA.py[p]-cy)**2;if(d<bd){bd=d;bp=p}}
   const fs=Math.max(10,Math.min(30,Math.sqrt(n[f])*cs*.55));const x=sx(DATA.px[bp]),y=sy(DATA.py[bp]);if(x<-60||y<-20||x>w+60||y>h+20)continue;ctx.font='600 '+fs+'px sans-serif';ctx.lineWidth=Math.max(2.5,fs/5);ctx.strokeStyle='rgba(0,0,0,.7)';ctx.fillStyle=(sel>=0&&sel!==f)?'rgba(255,255,255,.35)':'#fff';ctx.strokeText(DATA.factions[f],x,y);ctx.fillText(DATA.factions[f],x,y)}}
 if(selP>=0){ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();ctx.arc(sx(DATA.px[selP]),sy(DATA.py[selP]),9,0,7);ctx.stroke()}
 ui()}
const ERA=['고대','중세','화약','산업','세계대전','현대','우주'];
let tab='t',met='land',sortK='land',hov=-1;
const PCS=new Uint16Array(F*NF);for(let i=0;i<F;i++){const o=own[i];for(let p=0;p<P;p++){const w=o[p];if(w>=0)PCS[i*NF+w]++}}
const SD=i=>DATA.side[Math.min(DATA.side.length-1,i)]||{};
const MET={land:['땅',(i,f)=>PCS[i*NF+f],v=>Math.round(v)+''],pop:['인구',(i,f)=>{const a=SD(i).pop;return a&&PCS[i*NF+f]?a[f]||0:0},PF],inc:['경제력',(i,f)=>{const a=SD(i).inc;return a&&PCS[i*NF+f]?a[f]||0:0},v=>Math.round(v).toLocaleString()],men:['병력',(i,f)=>{const a=SD(i).men;return a&&PCS[i*NF+f]?a[f]||0:0},MEN]};
function tops(n){const V=MET[met][1];const a=[...Array(NF).keys()].filter(f=>V(fr,f)>0).sort((x,y)=>V(fr,y)-V(fr,x)).slice(0,n);if(sel>=0&&!a.includes(sel)&&V(fr,sel)>0)a.push(sel);return a}
function chart(){const cv=document.getElementById('gc'),W=cv.clientWidth,H=cv.clientHeight;if(!W)return;const dpr=Math.min(2,devicePixelRatio||1);if(cv.width!==Math.round(W*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}
 const g=cv.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);const V=MET[met][1],fmt=MET[met][2],ts=tops(6),ml=46,mr=78,mt=10,mb=22,pw=W-ml-mr,ph=H-mt-mb,st=Math.max(1,Math.floor(F/pw));
 let mx=0;for(const f of ts)for(let i=0;i<F;i+=st)mx=Math.max(mx,V(i,f));for(const f of ts)mx=Math.max(mx,V(fr,f));if(!mx)mx=1;const X=i=>ml+pw*i/(F-1),Y=v=>mt+ph*(1-v/mx);
 g.font='11px -apple-system,"Segoe UI",Roboto,"Noto Sans KR",sans-serif';g.lineWidth=1;g.strokeStyle='#21262d';g.fillStyle='#9da7b3';g.textBaseline='middle';g.textAlign='right';
 for(let k=0;k<=4;k++){const v=mx*k/4,y=Math.round(Y(v))+.5;g.beginPath();g.moveTo(ml,y);g.lineTo(ml+pw,y);g.stroke();g.fillText(fmt(v),ml-5,y)}
 g.textBaseline='top';for(const q of [0,.5,1]){const i=Math.round((F-1)*q);g.textAlign=q===0?'left':q===1?'right':'center';g.fillText(YR(i),X(i),mt+ph+6)}
 for(const f of ts){g.strokeStyle='rgb('+COL[f].join(',')+')';g.lineWidth=sel===f?3:2;g.lineJoin='round';g.beginPath();for(let i=0;i<F;i+=st){const x=X(i),y=Y(V(i,f));i?g.lineTo(x,y):g.moveTo(x,y)}g.lineTo(X(F-1),Y(V(F-1,f)));g.stroke()}
 const at=hov>=0?hov:fr,cx=Math.round(X(at))+.5;g.strokeStyle='#6e7681';g.lineWidth=1;g.beginPath();g.moveTo(cx,mt);g.lineTo(cx,mt+ph);g.stroke();
 for(const f of ts){const y=Y(V(at,f));g.beginPath();g.arc(cx,y,4,0,7);g.fillStyle='rgb('+COL[f].join(',')+')';g.fill();g.lineWidth=2;g.strokeStyle='#0d1117';g.stroke()}
 const lab=ts.map(f=>[Y(V(F-1,f)),f]).sort((a,b)=>a[0]-b[0]);for(let k=1;k<lab.length;k++)if(lab[k][0]<lab[k-1][0]+13)lab[k][0]=lab[k-1][0]+13;for(let k=lab.length-1;k>=0;k--){if(lab[k][0]>mt+ph)lab[k][0]=mt+ph;if(k<lab.length-1&&lab[k][0]>lab[k+1][0]-13)lab[k][0]=lab[k+1][0]-13}
 g.textAlign='left';g.textBaseline='middle';for(const [y,f] of lab){g.fillStyle='rgb('+COL[f].join(',')+')';g.fillRect(ml+pw+6,y-4,8,8);g.fillStyle='#e6edf3';g.fillText(DATA.factions[f].slice(0,9),ml+pw+18,y)}
 const tip=document.getElementById('gt');if(hov>=0){tip.style.display='block';tip.innerHTML='<b>'+YR(hov)+'</b>'+ts.slice().sort((a,b)=>V(hov,b)-V(hov,a)).map(f=>'<br><span class="sw" style="display:inline-block;width:8px;height:8px;margin-right:5px;background:rgb('+COL[f].join(',')+')"></span>'+DATA.factions[f]+' '+fmt(V(hov,f))).join('');tip.style.left=(X(hov)>ml+pw/2?ml+4:ml+pw-150)+'px'}else tip.style.display='none';
 document.getElementById('gcap').textContent=MET[met][0]+' · 지금 상위 '+ts.length+'개 세력의 전체 기간 추이. 세로선은 '+YR(fr)+'. 그래프 위에 올리면 그 해의 값이 나오고, 누르면 그 해로 갑니다.';
 const b8=tops(10);let tot=0;for(let f=0;f<NF;f++)tot+=V(fr,f);document.getElementById('gbars').innerHTML=b8.map(f=>{const v=V(fr,f);return '<div class="hb row'+(sel===f?' sel':'')+'" data-f="'+f+'"><span class="nm"><span class="sw" style="background:rgb('+COL[f].join(',')+')"></span>'+DATA.factions[f]+'</span><span class="tr"><i style="width:'+(tot?v*100/V(fr,b8[0]):0)+'%;background:rgb('+COL[f].join(',')+')"></i></span><span class="vv">'+fmt(v)+(tot?' · '+Math.round(v*100/tot)+'%':'')+'</span></div>'}).join('')}
function setTab(){document.querySelectorAll('#tabs button[data-tab]').forEach(b=>b.classList.toggle('on',b.dataset.tab===tab));document.getElementById('tbl').style.display=tab==='t'?'':'none';document.getElementById('gpane').style.display=tab==='g'?'':'none';
 document.getElementById('mets').innerHTML=tab==='g'?Object.keys(MET).filter(k=>k==='land'||SD(0)[k]).map(k=>'<button data-met="'+k+'"'+(met===k?' class="on"':'')+'>'+MET[k][0]+'</button>').join(' '):''}
function ui(){const t=DATA.t[fr];document.getElementById('day').textContent=Math.min(Math.floor(t/24)+1,Math.ceil(DATA.t[F-1]/24))+'일차 / '+Math.ceil(DATA.t[F-1]/24)+'일'+(DATA.years?' · 서기 '+(DATA.yr?DATA.yr[fr]:Math.round(t*DATA.years/DATA.t[F-1]))+'년':'');
 const o=own[fr],pc=new Array(NF).fill(0),uc=new Array(NF).fill(0);for(let p=0;p<P;p++){const w=o[p];if(w>=0){pc[w]++;uc[w]+=cnt[fr*P+p]*DATA.div}}
 const alive=pc.filter(v=>v>0).length,dp=DATA.depots[Math.min(DATA.depots.length-1,fr)]||[];const st=DATA.side[Math.min(DATA.side.length-1,fr)]||{};
 {const T=[['남은 진영',alive],['불가침 협정',st.pacts||0]];if(DATA.years)T.push(['전쟁 중인 관계',st.wars||0]);if(st.att)T.push(['실제 공격',st.att+'회 (성공 '+(st.won||0)+')']);if(st.popw)T.push(['세계 인구',PF(st.popw)]);if(st.deals!==undefined&&st.deals!==null)T.push(['진행 중인 거래',st.deals+'건']);if(st.free!==undefined&&st.free!==null)T.push(['토착 세력의 땅',st.free]);
  let x=T.map(r=>'<div class="tile"><b>'+r[1]+'</b><span>'+r[0]+'</span></div>').join('');if(st.mkt){const m=Object.keys(st.mkt).filter(k=>st.mkt[k][0]>0).map(k=>(GOOD[k]||k)+' '+st.mkt[k][0].toLocaleString()+'개(개당 '+st.mkt[k][1]+')').join(', ');x+='<div class="mk">공개 시장: '+(m||'비어 있음')+'</div>'}document.getElementById('stats').innerHTML=x}
 let incw=0;if(st.inc)for(let f=0;f<NF;f++)if(pc[f])incw+=st.inc[f];
 if(tab==='t'){const V=MET[sortK][1],ord=[...Array(NF).keys()].sort((a,b)=>(V(fr,b)-V(fr,a))||(pc[b]-pc[a]));const cols=['land','pop','inc','men'].filter(k=>k==='land'||st[k]);
  let h='<table class="t"><thead><tr><th>세력</th>'+cols.map(k=>'<th data-k="'+k+'"'+(sortK===k?' class="on"':'')+'>'+MET[k][0]+(sortK===k?' ▾':'')+'</th>').join('')+'</tr></thead><tbody>';
  for(const f of ord){h+='<tr class="row'+(pc[f]?'':' dead')+(sel===f?' sel':'')+'" data-f="'+f+'"><td class="nm"><span class="sw" style="background:rgb('+COL[f].join(',')+')"></span>'+DATA.factions[f]+(st.era&&pc[f]?'<small>'+ERA[st.era[f]]+'</small>':'')+'</td>';
   for(const k of cols){const v=MET[k][1](fr,f);h+=k==='inc'?'<td class="bar" style="--w:'+(incw?Math.round(v*100/incw):0)+'%">'+(pc[f]?MET[k][2](v)+(incw?' <small>'+Math.round(v*100/incw)+'%</small>':''):'')+'</td>':'<td>'+(v?MET[k][2](v):'')+'</td>'}h+='</tr>'}
  h+='</tbody></table>';
  if(sel>=0){const f=sel,R=[['모델',DATA.models[f]]];if(st.pol&&st.pol[f]&&POLK(st.pol[f]))R.push(['정책',POLK(st.pol[f])]);R.push(['유닛',uc[f].toLocaleString()]);if(st.rsp&&pc[f])R.push(['연구 속도',st.rsp[f]]);
   if(st.kill&&st.kill.length&&(st.kill[f]||st.lost[f]))R.push(['교환비',(st.lost[f]?(st.kill[f]/st.lost[f]).toFixed(2):'∞')+' (격파 '+st.kill[f].toLocaleString()+' / 손실 '+st.lost[f].toLocaleString()+' 유닛)']);
   if(st.sup&&st.sup[f][0])R.push(['국경 보급',st.sup[f][0]+'개 지역에 유닛 '+st.sup[f][1].toLocaleString()+' / 버틸 수 있는 수 '+st.sup[f][2].toLocaleString()+(st.sup[f][3]?' · 초과 지역 '+st.sup[f][3]:'')]);
   if(st.over&&st.over[f]>0)R.push(['과잉 확장',Math.round(st.over[f]*100)+'%']);if(st.seatr&&st.seatr[f])R.push(['해상 무역',st.seatr[f].toLocaleString()+'/일']);if(st.ships&&st.ships[f])R.push(['함선',st.ships[f]]);if(st.air&&st.air[f])R.push(['항공기',st.air[f]]);
   if(st.trade&&(st.trade[f][0]||st.trade[f][1]))R.push(['시장',' 번 돈 '+st.trade[f][0].toLocaleString()+', 쓴 돈 '+st.trade[f][1].toLocaleString()]);
   h+='<table class="kv"><caption><span class="sw" style="display:inline-block;vertical-align:-1px;margin-right:6px;background:rgb('+COL[f].join(',')+')"></span>'+DATA.factions[f]+'</caption>'+R.map(r=>'<tr><td>'+r[0]+'</td><td>'+r[1]+'</td></tr>').join('')+'</table>'}
  else h+='<div id="gcap">머리글을 누르면 그 값으로 정렬하고, 세력을 누르면 자세한 표가 나옵니다.</div>';
  document.getElementById('tbl').innerHTML=h}else chart();
 {const L=DATA.log||[];let k=-1;for(let i=0;i<L.length&&L[i][0]<=fr;i++)k=i;let x='';for(let i=k;i>=0&&i>k-3;i--)x+='<div><small>'+YR(L[i][0])+'</small> '+L[i][1]+'</div>';document.getElementById('logn').innerHTML=x||'<div><small>주요 사건이 여기에 나옵니다</small></div>';if(document.getElementById('logall').classList.contains('on'))document.querySelectorAll('#logall div').forEach((d,i)=>d.classList.toggle('fut',L[i][0]>fr))}
 let e='';for(let i=Math.max(0,fr-5);i<=fr;i++)for(const x of (DATA.events[i]||[]))e=x;document.getElementById('ev').textContent=e;
 if(selP>=0){const w=o[selP],tip=document.getElementById('tip');let d='';if(w>=0&&dp[w]&&dp[w][selP]!==undefined)d='<br>보급 거점 (재산의 '+Math.round(dp[w][selP]*100)+'% 보관)';tip.style.display='block';tip.innerHTML='<b>P'+selP+'</b> '+(DATA.names[selP]||'')+'<br>'+(w>=0?DATA.factions[w]:'주인 없음')+' · 유닛 약 '+cnt[fr*P+selP]*DATA.div+d}else document.getElementById('tip').style.display='none'}
document.getElementById('logb').onclick=()=>{const a=document.getElementById('logall');if(!a.innerHTML)a.innerHTML=(DATA.log||[]).map((x,i)=>'<div data-i="'+i+'"><small>'+YR(x[0])+'</small> '+x[1]+'</div>').join('')||'<div>기록 없음</div>';a.classList.toggle('on');ui()};document.getElementById('logall').onclick=e=>{const d=e.target.closest('div[data-i]');if(d){fr=DATA.log[+d.dataset.i][0];document.getElementById('sl').value=fr;document.getElementById('logall').classList.remove('on');draw()}};
const sl=document.getElementById('sl');sl.max=F-1;sl.oninput=()=>{fr=+sl.value;draw()};
const pb=document.getElementById('play');pb.onclick=()=>{playing=!playing;if(playing&&fr>=F-1)fr=0;pb.textContent=playing?'❚❚':'▶';pb.classList.toggle('on',playing)};
const sb=document.getElementById('spd');sb.onclick=()=>{speed=speed===1?2:speed===2?4:speed===4?.5:1;sb.textContent=speed+'x'};
document.getElementById('fit').onclick=()=>{cover=!cover;fit();draw()};const zc=k=>{const r=box.getBoundingClientRect();zoom(k,r.left+r.width/2,r.top+r.height/2);draw()};document.getElementById('zi').onclick=()=>zc(1.5);document.getElementById('zo').onclick=()=>zc(1/1.5);document.getElementById('wide').onclick=()=>{document.body.classList.toggle('wide');resize()};
document.getElementById('zb').addEventListener('pointerdown',e=>e.stopPropagation());
addEventListener('keydown',e=>{if(e.key===' '){e.preventDefault();pb.click()}else if(e.key==='ArrowRight'&&fr<F-1){fr++;sl.value=fr;draw()}else if(e.key==='ArrowLeft'&&fr>0){fr--;sl.value=fr;draw()}else if(e.key==='+'||e.key==='=')zc(1.5);else if(e.key==='-')zc(1/1.5)});
document.getElementById('list').onclick=e=>{const tb=e.target.closest('button[data-tab]');if(tb){tab=tb.dataset.tab;setTab();ui();return}const mb=e.target.closest('button[data-met]');if(mb){met=mb.dataset.met;setTab();ui();return}const th=e.target.closest('th[data-k]');if(th){sortK=th.dataset.k;ui();return}
 if(e.target.id==='gc'){if(hov>=0){fr=hov;document.getElementById('sl').value=fr;draw()}return}const r=e.target.closest('.row');if(!r)return;const f=+r.dataset.f;sel=sel===f?-1:f;draw()};
{const cv=document.getElementById('gc');cv.addEventListener('pointermove',e=>{const r=cv.getBoundingClientRect(),pw=r.width-46-78;hov=Math.max(0,Math.min(F-1,Math.round((e.clientX-r.left-46)/pw*(F-1))));chart()});cv.addEventListener('pointerleave',()=>{hov=-1;chart()})}
setTab();
let acc=0,last=0;function loop(ts){if(playing){acc+=(ts-last)*speed;const step=250;while(acc>step){acc-=step;if(fr<F-1){fr++;sl.value=fr}else{playing=false;pb.textContent='▶';pb.classList.remove('on')}}draw()}last=ts;requestAnimationFrame(loop)}
// touch / mouse: drag to pan, pinch or wheel to zoom, tap to inspect
const pts=new Map();let moved=0,pd=0;
box.addEventListener('pointerdown',e=>{box.setPointerCapture(e.pointerId);pts.set(e.pointerId,[e.clientX,e.clientY]);moved=0;if(pts.size===2){const v=[...pts.values()];pd=Math.hypot(v[0][0]-v[1][0],v[0][1]-v[1][1])}});
box.addEventListener('pointermove',e=>{if(!pts.has(e.pointerId))return;const o=pts.get(e.pointerId),dx=e.clientX-o[0],dy=e.clientY-o[1];pts.set(e.pointerId,[e.clientX,e.clientY]);moved+=Math.abs(dx)+Math.abs(dy);
 if(pts.size===1){cam.x-=dx/cam.s;cam.y-=dy/cam.s}else if(pts.size===2){const v=[...pts.values()],d=Math.hypot(v[0][0]-v[1][0],v[0][1]-v[1][1]);if(pd>0)zoom(d/pd,(v[0][0]+v[1][0])/2,(v[0][1]+v[1][1])/2);pd=d}draw()});
function up(e){if(pts.has(e.pointerId)&&pts.size===1&&moved<8){const r=box.getBoundingClientRect(),x=Math.floor((e.clientX-r.left-box.clientWidth/2)/cam.s+cam.x),y=Math.floor((e.clientY-r.top-box.clientHeight/2)/cam.s+cam.y);
 const p=(x>=0&&y>=0&&x<GW&&y<GH)?cells[y*GW+x]:-1;selP=(p>=0&&land[p]&&p!==selP)?p:-1;draw()}pts.delete(e.pointerId);pd=0}
box.addEventListener('pointerup',up);box.addEventListener('pointercancel',up);
function zoom(k,px,py){const r=box.getBoundingClientRect(),mx=px-r.left-box.clientWidth/2,my=py-r.top-box.clientHeight/2,wx=mx/cam.s+cam.x,wy=my/cam.s+cam.y;cam.s=Math.max(.2,Math.min(48,cam.s*k));cam.x=wx-mx/cam.s;cam.y=wy-my/cam.s}
box.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?1.2:1/1.2,e.clientX,e.clientY);draw()},{passive:false});
addEventListener('resize',()=>{resize()});fit();resize();requestAnimationFrame(loop);
</script></body></html>"""


def colors(n):
    import colorsys
    out = []
    for i in range(n):
        h = (i * 0.61803398875) % 1.0; s = 0.55 + 0.25 * ((i * 7) % 3) / 2; v = 0.62 + 0.3 * ((i * 5) % 4) / 3
        out.append([int(255 * c) for c in colorsys.hsv_to_rgb(h, s, v)])
    return out


def _years(curve, T, cal=None):
    """The year of each frame when the war was played on an uneven calendar (None otherwise)."""
    if not curve: return None
    tot = 0.0; y0 = 0.0
    for y1, w in curve: tot += (y1 - y0) * w; y0 = y1
    k = (cal or T[-1]) / tot; out = []         # cal: the whole calendar in hours, so a war stopped early keeps its true years
    for t in T:
        h = 0.0; y0 = 0.0; y = curve[-1][0]
        for y1, w in curve:
            h1 = h + (y1 - y0) * w * k
            if t < h1: y = y0 + (t - h) / (w * k); break
            h = h1; y0 = y1
        out.append(int(y))
    return out


def main():
    a = sys.argv[1:]; src, out = a[0], a[1]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    step = int(opt("--step", 12)); title = opt("--title", "Ridgeline"); models = opt("--models", None)
    h = R.read_header(src + ".rlr"); side = json.load(open(src + ".json")); sc = h["scene"]; gw, gh = sc["gw"], sc["gh"]; nf = len(h["factions"]); P = len(sc["provs"])
    with open(src + ".rlr", "rb") as f:
        f.seek(h["cells"][0]); cells = np.frombuffer(zlib.decompress(f.read(h["cells"][1])), np.int16).reshape(gh, gw)
    k = int(opt("--shrink", 1)); small = cells[::k, ::k]             # 1 = the map at the engine's full resolution; 2 = half (smaller file)
    pcell = np.full(P, -1)
    T = []; counts = []; changes = []; battles = []; events = []; prev = None; owner0 = None; evbuf = []; names = {}
    fn = h["factions"]; nf = len(fn); major = []; wseen = set(); pids = None; pown = None; lost = np.zeros(nf, np.int64); men = []; lostl = []; killl = []
    for t, ids, cols, prov, vis, shots, meta, G in R.frames(src + ".rlr"):
        m = json.loads(meta.tobytes() if hasattr(meta, "tobytes") else meta)
        for i, kind, text in m["ev"]:
            if kind == "fall":
                evbuf.append("%d일차: %s" % (t // 24 + 1, text)); mm = re.findall(r"\((\w+)\) capitulated to P(\d+)", text)
                if mm and ("fall", mm[0][0]) not in wseen: wseen.add(("fall", mm[0][0])); major.append((int(t), "%s 멸망 (%s에 항복)" % (mm[0][0], fn[int(mm[0][1])] if int(mm[0][1]) < nf else "?")))
            elif kind == "news" and "now at war with" in text:
                mm = re.findall(r"\((\w+)\)", text)
                if mm and 0 <= i < nf and (min(fn[i], mm[0]), max(fn[i], mm[0]), t // 240) not in wseen:
                    wseen.add((min(fn[i], mm[0]), max(fn[i], mm[0]), t // 240)); major.append((int(t), "%s 와 %s 전쟁 시작" % (fn[i], mm[0])))
        o_ = cols[4]
        if pids is not None and len(pids):
            gone = ~np.isin(pids, ids); lost += np.bincount(pown[gone], minlength=nf + 1)[:nf]
        pids = ids; pown = o_
        if t % step: continue
        men.append([int(v) for v in np.bincount(o_, weights=cols[6], minlength=nf + 1)[:nf]]); lostl.append([int(v) for v in lost]); killl.append([int(p_.get("kills", 0)) for p_ in m.get("players", [])][:nf])
        own = prov[0].astype(np.int64) - 1
        x = (cols[0] + cols[1] * 256) // 20; y = (cols[2] + cols[3] * 256) // 20
        pid = cells[np.clip(y, 0, gh - 1), np.clip(x, 0, gw - 1)]; c = np.bincount(pid[pid >= 0], minlength=P)[:P]
        counts.append(np.minimum(255, (c + 3) // 4).astype(np.uint8))      # units / 4
        if prev is None: owner0 = own.tolist(); changes.append([])
        else:
            d = np.nonzero(own != prev)[0]; changes.append([int(v) for i in d for v in (i, own[i])])
        prev = own; T.append(int(t)); battles.append(sorted(set(int(b[0]) for b in m["battles"]))); events.append(sorted(set(evbuf))); evbuf = []
    sd = {s["t"]: s for s in side["side"]}; dep = []; st = []; att = won = 0; j = 0; ss = side["side"]
    for t in T:
        while j < len(ss) and ss[j]["t"] <= t: att += ss[j]["attacks"]; won += ss[j]["won"]; j += 1
        s = sd.get(t) or ss[min(len(ss) - 1, j - 1)]
        dep.append(s["depots"]); st.append(dict(pacts=s["pacts"], att=att, won=won, era=s.get("era"), inc=s.get("income"), pop=s.get("pop"), popw=s.get("popw"), pol=s.get("pol"), over=s.get("over"), free=s.get("free"), ships=s.get("ships"), air=s.get("air"), wars=s.get("wars", 0), deals=s.get("deals"), men=men[len(st)], lost=s.get("losses") or lostl[len(st)], kill=s.get("kills") or killl[len(st)], mkt=s.get("mkt"), trade=s.get("trade"), rsp=s.get("rspeed"), sup=s.get("sup"), seatr=s.get("seatr"),
                                                  sea=[[int(v) for v in k_.split(":")] + [c_] for k_, c_ in (s.get("sea") or {}).items()]))
    EK = ("고대", "중세", "화약", "산업", "대전", "현대", "우주")
    for e in range(1, 7):
        for fi, x in enumerate(st):
            w = [f for f, v in enumerate(x.get("era") or []) if v >= e]
            if w: major.append((T[fi], "%s, 처음으로 %s 시대 진입" % (fn[w[0]], EK[e]))); break
    major.sort(); import bisect
    log = [[max(0, bisect.bisect_left(T, t)), x] for t, x in major]; log = [[min(len(T) - 1, a), b] for a, b in log]
    ml = models.split(",") if models else [""] * nf
    rivers = []
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        from ridgeline import worldgen as W
        if gw * 420 == gh * 1152:
            deg = 360.0 / gw
            rivers = [[round(v, 1) for lat, lon in line for v in ((lon + 180.0) / deg / k, (W.LAT_N - lat) / deg / k)] for line in W.RIVERS.values()]
    except Exception: pass
    data = dict(res=k, rivers=rivers, gw=gw // k, gh=gh // k, cells=base64.b64encode(small.astype("<i2").tobytes()).decode(), factions=h["factions"],
                models=[("Opus" if "opus" in x else "Haiku" if "haiku" in x else x) for x in ml], colors=colors(nf),
                px=[round(p["cx"] / k, 1) for p in sc["provs"]], py=[round(p["cy"] / k, 1) for p in sc["provs"]], land=[int(p["terrain"] != "water") for p in sc["provs"]],
                names={str(p["id"]): p["name"] for p in sc["provs"] if p.get("name")}, capitals=sc["capitals"], cities=side.get("cities") or [p["id"] for p in sc["provs"] if p.get("city")], city=side.get("city") or [], links=side.get("links") or [], cityRef=max(1.0, float(np.median([v for r in (side.get("city") or [[0, 1]])[:1] for v in r[1:]] or [1]))), t=T, owner0=owner0, changes=changes,
                years=2000 if any(x.get("era") for x in st) else 0, yr=_years(side.get("curve"), T, float(opt("--calendar", side.get("calendar") or max(T[-1], 57600)))) if side.get("curve") else None, counts=base64.b64encode(np.concatenate(counts).tobytes()).decode(), div=4, battles=battles, depots=dep, side=st, events=events, log=log)
    html = PAGE.replace("__TITLE__", title).replace("__DATA__", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    open(out, "w", encoding="utf-8").write(html); print("wrote", out, "%.2f MB" % (os.path.getsize(out) / 1e6), len(T), "frames")


if __name__ == "__main__":
    main()
