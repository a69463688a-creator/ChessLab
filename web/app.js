"use strict";
const $=s=>document.querySelector(s), panel=$("#panel"), modal=$("#modal"), board=$("#board")
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icons={
 sound:'M3 9h4l5-4v14l-5-4H3zM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13',
 muted:'M3 9h4l5-4v14l-5-4H3zM16 9l6 6m0-6-6 6',
 play:'M7 4l13 8-13 8z', pause:'M8 5v14m8-14v14',
 review:'M4 20V10M10 20V4M16 20v-7M22 20H2M15 6l2 2 5-5',
 book:'M12 6C9 4 6 3 2 4v15q5-1 10 2 5-3 10-2V4q-5-1-10 2v15',
 library:'M3 4h4v16H3zM10 4h4v16h-4zM17 5l4 14M3 8h4m3 8h4',
 settings:'M9 4l1-2h4l1 2 2 1 2-.2 2 3.5-1 2v3.4l1 2-2 3.5-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2-3.5 1-2v-3.4l-1-2 2-3.5L7 5z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
 upload:'M12 16V3M6 9l6-6 6 6M3 14v6h18v-6',
 down:'M12 4v12m-5-5 5 5 5-5M3 15v6h18v-6',
 flip:'M3 8h17l-5-5M21 16H4l5 5', copy:'M8 8h12v13H8zM15 5V3H4v13h1',
 prev:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',first:'M5 5v14M18 5l-8 7 8 7',last:'M19 5v14M6 5l8 7-8 7',
 x:'M6 6l12 12M6 18 18 6', star:'M12 2l3 6 7 1-5 5 1.2 7-6.2-3.3L5.8 21 7 14 2 9l7-1z',
 check:'M4 12l5 5L20 6',retry:'M3 11A9 9 0 1 1 6 19M3 4v7h7',
 arrow:'M4 12h16m-6-6 6 6-6 6',zap:'M14 2 4 14h7l-1 8 10-12h-7z',
 medal:'M7 4a5 5 0 1 0 10 0M7 4h10M9 13l-2 8 5-3 5 3-2-8',
 info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.5',
 plus:'M4 12h16M12 4v16',trash:'M3 6h18m-16 0 1 15h12l1-15M9 6V3h6v3M10 10v7m4-7v7',
 engine:'M6 6h12v12H6zM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4M10 10h4v4h-4z',
 eye:'M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 save:'M4 3h13l4 4v14H4zM8 3v6h8V3m-8 18v-8h8v8',
 target:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 position:'M4 20V6m0 7h9a5 5 0 0 0 5-5V3m-4 4 4-4 4 4M1 8l3-4 3 4',
}
function icon(k,fill=false){
 return `<svg class="icon" viewBox="0 0 24 24" fill="${fill?'currentColor':'none'}" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`
}
function btn(act,label='',ico='',cl='',title='',disabled=false){
 return `<button data-act="${act}" class="${cl}" ${title?`title="${esc(title)}" aria-label="${esc(title)}"`:''} ${disabled?'disabled':''}>${ico?icon(ico):''}${label}</button>`
}
const ib=(act,ico,t,dis=false)=>btn(act,'',ico,'ico',t,dis)
const tags={
 brilliant:['绝妙','!!','#23b3aa','Brilliant','最佳或接近最佳的有效弃子'],
 great:['妙着','!','#569cea','Great','明显优于次选的关键好棋'],
 tricky:['刁钻','!?','#ac74e7','Tricky','好棋或不精准，但以不同于首选的战术制造应对难题'],
 best:['最佳','star','#81b64c','Best','引擎首选或将死'],
 excellent:['优秀','target','#80a365','Excellent','预期得分损失低于 2%'],
 good:['好棋','check','#729963','Good','损失 2% 至 5%'],
 book:['定式','book','#ba936d','Book','开局库中的常见线路'],
 inaccuracy:['不精准','?!','#e6b43f','Inaccuracy','损失 5% 至 10%'],
 mistake:['失误','?','#f08c36','Mistake','损失 10% 至 20%'],
 miss:['错失机会','x','#e87667','Miss','没能抓住对方失误后的胜机'],
 blunder:['严重失误','??','#e05252','Blunder','损失达到 20%']
}
function badge(kind){
 if(!kind)return ''
 const [name,s,c,en,desc]=tags[kind]
 return `<span class="badge" style="--c:${c}" title="${name} · ${en}　${desc}">${icons[s]?icon(s,s==='star'):s}</span>`
}
async function api(a,v={}){
 const r=await fetch('/api/'+a,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(v)})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'请求失败')
 return data
}
let toastTimer
function toast(s){
 if(modal.open && $('#err')){$('#err').textContent=s;return}
 clearTimeout(toastTimer);$('#toast').hidden=false;$('#toast').textContent=s
 toastTimer=setTimeout(()=>$('#toast').hidden=true,3200)
}
window.addEventListener('unhandledrejection',e=>{toast(e.reason.message||String(e.reason));console.error(e.reason)})
const opts={ms:300,threads:4,hash:256,elo:1500,marks:true,bestArrow:true,tactics:true,arrowGap:50,motion:180,pace:1250,sound:true,volume:55,markSound:true,accounts:'',perspectives:{}}
let home,g,pos=0,flipped=false,view='review',tab='moves',active,watch=false,selected='',drag=null
let branch=null,retry=null,training=null,hint=false,lesson=null,book=null,filter='featured',query='',lessonMode='list'
let live=null,liveKey='',liveTimer,livePending=false,submitting=false,requestId=0,wrong='',lastProgress=0
let liveRequest=null,liveError='',awaitingReport=false
const root='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
const base=()=>view==='study'?lesson.game:g
const path=()=>branch?.frames||base().frames
const cur=()=>path()[pos]
const lineArgs=()=>({root:base().root,chess960:!!base().chess960,moves:path().slice(1,pos+1).map(f=>f.uci)})
const report=()=>active?.id===g.id&&active.busy?active.report:g.report
const reviewing=()=>active?.id===g.id&&active.busy
const color=f=>f.fen.split(' ')[1]
const label=(frames,i)=>i?frames[i-1].fen.split(' ')[5]+(color(frames[i-1])==='w'?'. ':'... ')+frames[i].san:'起始局面'
const familyOf=name=>name.split(':')[0]
const variationOf=name=>name.slice(familyOf(name).length+1).trim()
const fold=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f'’]/g,'').replace(/[:,-]+/g,' ').trim()
function positionOpening(){
 const frames=path()
 for(let i=pos;i>=0;i--)if(frames[i].opening)return frames[i].opening
 return null
}
function openingLabel(name){
 const variation=variationOf(name)
 return esc(familyOf(name))+(variation?`<span class="variationName">: ${esc(variation)}</span>`:'')
}
function openingTitle(o,fallback){
 return `<div class="openingTitle">${o?.eco?`<span class="eco">${esc(o.eco)}</span>`:''}<h2>${o?openingLabel(o.name):esc(fallback)}</h2></div>`
}
const score=e=>!e?'—':e.mate===0?'将死':e.mate!=null?(e.cp<0?'−':'')+'M'+Math.abs(e.mate):(e.cp>0?'+':'')+(e.cp/100).toFixed(2)
const side=c=>`<span class="side ${c}"></span>`
const working=()=>training&&!training.done
function pieceMap(f){
 const map={}
 f.fen.split(' ')[0].split('/').forEach((row,y)=>{
  let x=0
  for (const p of row) if(+p)x+=+p;else map['abcdefgh'[x++]+(8-y)]=p
 })
 return map
}
function coord(i){
 if(flipped)i=63-i
 return 'abcdefgh'[i%8]+(8-Math.floor(i/8))
}
function center(s){
 let x=(s.charCodeAt(0)-97)*100+50,y=(8-Number(s[1]))*100+50
 return flipped?[800-x,800-y]:[x,y]
}
// The engine stores White's score. Rank by the mover's score without changing saved reports.
function candidates(f,e,limit=opts.arrowGap){
 if(!f||f.end||!e?.lines?.length)return []
 const sign=color(f)==='w'?1:-1
 const lines=[]
 for(const line of e.lines){
  const u=line.uci?.[0]
  if(!f.legal.includes(u)||!Number.isFinite(line.cp))continue
  const mate=sign*(line.mate||0)
  // Winning mate outranks every ordinary score. When losing, prefer a longer defence.
  const value=mate?Math.sign(mate)*(1e6-Math.abs(mate)):sign*line.cp
  lines.push({line,u,mate,value})
 }
 lines.sort((a,b)=>b.value-a.value)
 const top=lines[0],squares=new Set()
 return lines.slice(0,3).map((c,rank)=>{
  const sameScale=Math.sign(top.mate)===Math.sign(c.mate)
  const gap=sameScale?top.value-c.value:null
  const maxGap=top.mate===1?0:top.mate?2:limit
  const path=c.u.slice(0,4)
  // Underpromotions on the same two squares share one visible arrow.
  const shown=gap!==null&&gap<=maxGap&&!squares.has(path)
  squares.add(path)
  const delta=!rank?'首选':gap===0?'并列首选':gap===null?
   (top.mate>0?'未发现强制将杀':'对方可强制将杀'):
   top.mate?(top.mate>0?'慢 ':'少守 ')+gap+' 步':'差 '+(gap/100).toFixed(2)+' 兵'
  const strength=gap===0?0:.12+.88*Math.sqrt(Math.min(1,(gap??Infinity)/Math.max(1,maxGap)))
  const shade=`hsl(${157-13*strength} 68% ${22+54*strength}%)`
  const description=(sign===1?'白方':'黑方')+' '+c.line.first+' · '+delta+' · 白方视角 '+score(c.line)
  return {...c,rank,gap,shown,delta,shade,description}
 })
}
function previousBest(){
 return pos?candidates(g.frames[pos-1],report()?.evals[pos-1])[0]?.line:null
}
function arrow(u,description,choice,offset=0,sharedTarget=false){
 if(!u||cur().end||!cur().legal.includes(u))return ''
 const [x,y]=center(u.slice(0,2)),[a,b]=center(u.slice(2,4)),angle=Math.atan2(b-y,a-x)*180/Math.PI,len=Math.hypot(a-x,b-y)
 const rank=choice?.rank||0,tip=len-(sharedTarget?21:6),half=rank?7.5:9
 const edge=choice?.gap?'#174633':'#e3ffed'
 return `<svg class="arrow" data-uci="${u}" data-rank="${rank+1}" data-gap="${choice?.gap??0}" style="z-index:${3-rank}" viewBox="0 0 800 800" role="img" aria-label="${esc(description)}"><g transform="translate(${x} ${y}) rotate(${angle})" opacity=".94" fill="${choice?.shade||'#12854e'}" stroke="${edge}" stroke-opacity=".66" stroke-width="1.7" stroke-linejoin="round"><path transform="translate(0 ${offset})" d="M14 -${half} H${tip-35}V-21L${tip} 0l-35 21V${half}H14a${half} ${half} 0 0 1 0 -${half*2}Z"/></g></svg>`
}
function boardArrows(shown){
 const arrows=shown.map(c=>{
  const src=c.u.slice(0,2),dst=c.u.slice(2,4)
  const [x,y]=center(src),[a,b]=center(dst)
  return {c,dst,ray:src+':'+Math.atan2(b-y,a-x)}
 })
 return arrows.map(item=>{
  const {c,dst,ray}=item
  // Separate moves on the same ray symmetrically, including ...c5 and ...c6.
  const parallel=arrows.filter(a=>a.ray===ray)
  const offset=(parallel.indexOf(item)-(parallel.length-1)/2)*30
  const shared=arrows.some(a=>a!==item&&a.dst===dst)
  return arrow(c.u,c.description,c,offset,shared)
 }).join('')
}
function candidateButtons(shown){
 return '<div class="candidateMoves">'+shown.map(c=>{
  const dot=`<i class="choiceDot" style="background:${c.shade}"></i>`
  return btn(c.rank?'alternative:'+c.rank:'currentBest',dot+(c.rank?'':'首选 ')+esc(c.line.first),'',c.rank?'alternative small':'bestMove small',c.description+' · 点击试走')
 }).join('')+'</div>'
}
function markAt(i){
 if(!i||training||retry)return null
 if(branch){
  const mark=branch.results.get(i)?.mark
  if(mark||i>branch.shared)return mark
 }
 if(view!=='review')return null
 return report()?.marks[i]||(i===pos?live?.mark:null)
}
function evaluation(){
 if(training||retry)return null
 if(live&&liveKey===key())return live
 if(branch?.results.has(pos))return branch.results.get(pos)
 if(view==='review'&&(!branch||pos<=branch.shared))return report()?.evals[pos]
 return null
}
// Only the meter carries over. Arrows, move grades and lines need the current position.
let meterScore=null
function drawMeter(current){
 const keep=!current&&branch&&!training&&!retry&&(livePending||liveError)
 if(current)meterScore={cp:current.cp,mate:current.mate}
 else if(!keep)meterScore=null
 const e=meterScore,meter=$('#meter')
 let h=e?Math.min(97,Math.max(3,100/(1+Math.exp(-e.cp/300)))):50
 if(e?.mate!=null)h=e.cp>0?100:0
 const top=e&&(e.cp<0)!==flipped
 if(!meter.firstElementChild)meter.innerHTML='<div></div><b></b>'
 const [fill,value]=meter.children
 fill.style.transitionDuration=opts.motion?'240ms':'0ms'
 fill.style.height=h+'%'
 fill.style.top=flipped?'0':'auto';fill.style.bottom=flipped?'auto':'0'
 value.className=e?.cp<0?'black':'white'
 value.style.top=top?'6px':'auto';value.style.bottom=top?'auto':'6px'
 value.textContent=!e?'':e.mate===0?'#':e.mate!=null?'M'+Math.abs(e.mate):Math.abs(e.cp/100).toFixed(1)
 const note=keep&&e?(livePending?'计算中，暂示上次评分 · ':'评估失败，保留上次评分 · '):''
 meter.title=e?note+'白方视角 '+score(e):'暂无评估'
}
function drawBoard(){
 const f=cur(),map=pieceMap(f),last=f.uci,e=positionView?.analysis||evaluation()
 const destination=boardMotion.target(f,base().chess960)
 const kind=opts.marks&&markAt(pos)?.kind
 let markup=''
 for(let i=0;i<64;i++){
  const sq=coord(i),p=map[sq],legal=selected&&f.legal.some(u=>u.startsWith(selected+sq))
  const can=p&&f.legal.some(u=>u.startsWith(sq))
  let cl=[(i+(i>>3))%2?'dark':'',last.slice(0,2)===sq||destination===sq?'last':'',
   f.check===sq?'check':'',can?'can':'',selected===sq?'picked':'',legal?'legal':'',legal&&p?'capture':''].join(' ')
  markup+=`<div data-sq="${sq}" class="sq ${cl}">${p?`<img class="piece" src="/piece/${p}" draggable="false" alt="${p}">`:''}${i%8===0?`<span class="coord rank">${sq[1]}</span>`:''}${i>=56?`<span class="coord file">${sq[0]}</span>`:''}${kind&&destination===sq?badge(kind):''}</div>`
 }
 // The current position belongs to the side to move. The feedback card grades the previous ply.
 const shown=opts.bestArrow&&!training&&!retry&&!hideRecommendations()?candidates(f,e).filter(c=>c.shown):[]
 const arrows=hint?arrow(training?base().moves[pos]:retry?.best,'着法提示'):senseArrow()||positionOverlay()||boardArrows(shown)
 boardMotion.paint(markup,f,kind,arrows)
 drawMeter(e)
 for(let c of ['w','b']){
  const white=c==='w',name=white?base().white:base().black,rating=white?base().wr:base().br
  const codes=white?'qrrbbnnpppppppp':'QRRBBNNPPPPPPPP'
  let caps='',mat=0
  for(const [i,s] of Object.entries({p:1,n:3,b:3,r:5,q:9})){
   const num=ch=>Object.values(map).filter(p=>p===ch).length
   mat+=(num(i.toUpperCase())-num(i))*s*(white?1:-1)
   let piece=white?i:i.toUpperCase()
   if(base().root===root)for(let n=num(piece);n<codes.split(piece).length-1;n++)caps=`<img class="${white?'dark':''}" src="/piece/${piece}" alt="">`+caps
  }
  const turn=f.end||color(f)!==c?'':shown.length?candidateButtons(shown):'<i class="turn" title="轮到此方走棋"></i>'
  $(white!==flipped?'#botPlayer':'#topPlayer').innerHTML=`<div class="avatar ${white?'':'black'}"><img src="/piece/${white?'K':'k'}" alt=""></div><b class="ellip">${esc(name)}</b>${rating?`<small>${esc(rating)}</small>`:''}<div class="caps">${caps}${mat>0?`<b>+${mat}</b>`:''}</div>${turn}`
 }
 const blocked=!!training||!!retry
 const next=awaitingReveal()?ib('next','next','下一步 · 揭示战术，再按一次前进 · →'):ib('next','next','下一步 · →',blocked||pos===path().length-1)
 $('#controls').innerHTML=`<div class="group">${ib('flip','flip','翻转棋盘 · F')}${positionButton(blocked)}</div><div class="group">${ib('first','first','回到开始 · Home',blocked||!pos)}${ib('prev','prev','上一步 · ←',blocked||!pos)}${ib('auto',autoTimer?'pause':'play',autoTimer?'暂停 · 空格':'自动回放 · 空格',blocked||path().length<2)}${next}${ib('last','last','跳到最后 · End',blocked||pos===path().length-1)}</div><div class="group"><span class="step">${pos} / ${path().length-1}</span>${ib('copy','copy','复制当前 FEN')}</div>`
}
let autoTimer=null
function stopAuto(){
 if(!autoTimer)return
 clearTimeout(autoTimer);autoTimer=null
 const b=$('[data-act="auto"]')
 if(b){b.innerHTML=icon('play');b.title='自动回放 · 空格';b.setAttribute('aria-label',b.title)}
}
function toggleAuto(){
 if(autoTimer){stopAuto();return}
 if(training||retry||view==='library'||path().length<2||submitting)return
 function step(){
  if(document.hidden||pos>=path().length-1){stopAuto();return}
  const k=markAt(pos+1)?.kind
  const slow=['brilliant','tricky','blunder'].includes(k)
  autoTimer=pos+1===path().length-1?null:setTimeout(step,opts.pace+(slow?500:0))
  go(pos+1)
 }
 if(pos===path().length-1){autoTimer=setTimeout(step,450);go(0)}
 else step()
}
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){stopAuto();boardSound.hush()}
})
function updateSoundButton(){
 const el=$('#mute'),on=opts.sound&&opts.volume>0
 el.innerHTML=icon(on?'sound':'muted')
 el.setAttribute('aria-pressed',String(on))
 el.title=on?'关闭音效 · M':'开启音效 · M'
 el.setAttribute('aria-label',el.title)
}
function pointerSquare(e){return document.elementFromPoint(e.clientX,e.clientY)?.closest('.sq')?.dataset.sq}
board.addEventListener('pointerdown',e=>{
 stopAuto()
 if(e.button!==0||training?.done||training?.waiting||submitting)return
 const sq=pointerSquare(e)
 if(!sq)return
 const dest=selected&&cur().legal.some(u=>u.startsWith(selected+sq))
 if(dest){choose(selected,sq);return}
 if(!cur().legal.some(u=>u.startsWith(sq))){selected='';drawBoard();return}
 const repeat=selected===sq
 selected=sq;drawBoard()
 drag={sq,repeat,x:e.clientX,y:e.clientY,id:e.pointerId}
 board.setPointerCapture(e.pointerId)
})
board.addEventListener('pointermove',e=>{
 if(!drag||drag.id!==e.pointerId)return
 if(!drag.img&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>5){
  const cell=$('.sq.picked')
  if(!cell)return
  cell.classList.add('moving')
  const el=drag.img=cell.querySelector('img').cloneNode()
  el.id='ghost';el.style.width=el.style.height=cell.clientWidth+'px'
  document.body.append(el)
 }
 if(drag.img){drag.img.style.left=e.clientX+'px';drag.img.style.top=e.clientY+'px'}
})
function release(e){
 if(!drag)return
 const d=drag;drag=null;d.img?.remove()
 let dest=pointerSquare(e)
 if(e.type==='pointerup'&&dest&&d.sq!==dest&&cur().legal.some(u=>u.startsWith(d.sq+dest)))choose(d.sq,dest,true)
 else{if(d.repeat||d.img)selected='';drawBoard()}
}
board.onpointerup=board.onpointercancel=release
function choose(a,b,dropped=false){
 const list=cur().legal.filter(u=>u.startsWith(a+b))
 selected=''
 if(list.length===1){
  boardMotion.dragMove(dropped?list[0]:null)
  play(list[0]).finally(()=>{boardMotion.dragMove(null);if(view!=='library')drawBoard()})
  return
 }
 drawBoard()
 if(list.length>1)dialog('选择升变棋子',`<div class="row">${list.map(u=>btn('play:'+u,`<img width="56" src="/piece/${color(cur())==='w'?u[4].toUpperCase():u[4]}" alt="${u[4]}">`,'','alt grow')).join('')}</div>`)
}
async function play(u){
 if(submitting)return
 if(training){
  if(base().moves[pos]!==u){training.wrong++;wrong='这步不在当前线路中，再试一次。';hint=false;render();return}
  pos++;hint=false;wrong='';advanceTraining();return
 }
 if(retry){
  if(retry.best!==u){wrong='还没找到引擎首选，再试一步。';hint=false;render();return}
  const old=retry;retry=null;hint=false;wrong='';toast('找到了引擎首选！')
  if(g.moves[pos]===u)go(old.from)
  else await variation(pos,[u],old.from)
  return
 }
 if(path()[pos+1]?.uci===u){go(pos+1);return}
 await variation(pos,[u],branch?.back??pos)
}
async function variation(start,moves,back,offset=0){
 const n=++requestId
 const args={root:base().root,chess960:!!base().chess960,moves:[...path().slice(1,start+1).map(f=>f.uci),...moves]}
 submitting=true
 try{
  const data=await api('path',args)
  if(n!==requestId)return
  clearLive()
  const results=new Map([...branch?.results||[]].filter(([i])=>i<=start))
  branch={frames:data.frames,back,shared:Math.min(branch?.shared??start,start),results};pos=start+1+offset
  if(view==='review')tab='engine'
  render()
 }finally{submitting=false}
}
function go(i){
 if(training||retry)return
 pos=Math.max(0,Math.min(path().length-1,i));selected='';hint=false;render()
}
function accuracy(c){
 const values=(report()?.marks||[]).filter((m,i)=>m&&color(g.frames[i-1])===c)
 if(!values.length)return '—'
 const mean=values.reduce((n,m)=>n+Math.exp(-5*m.loss),0)/values.length
 return (100*mean).toFixed(1)
}
const keyKinds=['brilliant','great','tricky','blunder','miss','mistake','inaccuracy']
function graph(){
 const ev=report()?.evals||[],n=g.moves.length||1
 if(!ev.length||ev.length===1&&!g.moves.length)return ''
 const y=e=>Math.min(94,Math.max(6,100/(1+Math.exp(e.cp/235))))
 const pts=ev.map((e,i)=>[i/n*100,y(e)])
 const curve=pts.map(([x,y])=>x+','+y).join(' ')
 let markers=pts.map(([x,y],i)=>{
  const type=report().marks[i]?.kind
  return i===pos||keyKinds.includes(type)?`<span class="point ${i===pos?'sel':''}" style="--c:${tags[type]?.[2]||'#39a77c'};left:${x}%;top:${y}%"></span>`:''
 }).join('')
 return `<div class="accuracy"><div class="acc">${side('w')}白方 <b>${accuracy('w')}</b></div>${btn('legend','准确度','info','plain small')}<div class="acc"><b>${accuracy('b')}</b> 黑方${side('b')}</div></div>
 <div class="graph" title="点击跳转到对应着法" data-act="graph"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><polygon points="0,100 ${curve} ${pts.at(-1)[0]},100" fill="#cbd3d5"/><path d="M0 50h100" stroke="#75828b" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/><polyline points="${curve}" stroke="#e6eeed" stroke-width="1.2" vector-effect="non-scaling-stroke" fill="none"/></svg><span class="cursor" style="left:${pos/n*100}%"></span>${markers}</div>`
}
function titleRow(){
 const o=g.opening
 const current=positionOpening()
 const meta=[o?g.event:'',g.date.replace(/\.\?\?/g,''),g.moves.length+' 步',g.result==='*'?'':g.result].filter(x=>x).join('  ·  ')
 const note=current&&current.name!==o?.name&&pos<=30?'当前 · '+current.name:meta
 const title=o?.id!=null?`<button data-act="studyLine:${o.id}" class="studyTitle" title="研习 ${esc(o.name)}">${openingTitle(o)}</button>`:openingTitle(o,g.event)
 return `<div class="phead between"><div class="grow">${title}<div class="subtitle muted ellip" title="${esc(note)}">${esc(note)}</div></div><div class="group">${ib('studyHere','book','从当前局面研习开局')}${ib('export','down','导出带标记的 PGN')}</div></div>`
}
const chance=p=>p>0&&p<.001?'<0.1%':(100*p).toFixed(1)+'%'
const ratingBand=x=>x<1100?'低于 1100':x>=2000?'2000 及以上':String(Math.floor(x/100)*100)+'–'+(Math.floor(x/100)*100+99)
function predictionPlayers(){
 const {wr,br,event,headers}=base()
 return {wr,br,event,headers:{TimeControl:headers?.TimeControl,TimeClass:headers?.TimeClass}}
}
async function humanMoves(){
 const which=key()
 dialog('人类走法','<p id="predicting">Maia-2 正在本机计算…</p>')
 const placeholder=$('#predicting')
 const result=await api('human',{...lineArgs(),players:predictionPlayers(),opts:{elo:opts.elo}})
 if(!modal.open||!placeholder.isConnected||which!==key())return
 const rows=result.rows.slice(0,6).map((m,i)=>btn('humanPlay:'+m.uci,`<small>${i+1}</small><b>${esc(m.san)}</b><i><em style="width:${m.p*100}%"></em></i><span>${esc(chance(m.p))}</span>${icon('next')}`,'','humanRow','试走 '+m.san)).join('')
 dialog('人类走法',`<div class="audit"><div class="auditLead">${side(color(cur()))}<b>Maia-2 · ${result.mode==='blitz'?'Blitz':'Rapid'}</b></div>
 <p>走棋方分档 ${ratingBand(result.active)}　对手分档 ${ratingBand(result.opponent)}</p>
 ${rows}<p>概率表示同分档棋手在此局面选择该着法的可能性。棋力评价请看 Stockfish。点击一行可试走。</p></div>`)
}
function verificationButton(mark){
 if(hideRecommendations())return ''
 const v=mark?.verification
 if(!v)return ''
 const text=v.mode?'Maia-2 · 选着 '+esc(chance(v.moveP)):v.modelError?'模型提示':v.accept?'弃子核验':'深度复核'
 return btn('evidence',`<span>${text}</span><small>${(v.budget/1000).toFixed(1)} 秒</small>${icon('next')}`,'','reviewEvidence','查看这一步的复核依据')
}
function evidence(){
 const mark=markAt(pos),v=mark?.verification
 if(!v)return
 const band=ratingBand
 const row=(title,value)=>`<div class="between"><span>${title}</span><b>${esc(String(value))}</b></div>`
 const human=v.mode?`<h3>Maia-2 · ${v.mode==='blitz'?'Blitz':'Rapid'}</h3>
 <p>走棋方分档 ${band(v.active)}　对手分档 ${band(v.opponent)}</p>
 <div class="auditGrid">
 ${row('走出 '+cur().san+' 的概率',chance(v.moveP))}
 ${row('对手找到首选 '+v.bestReply,chance(v.replyP))}
 ${row('可接受的应手',chance(v.safeP))}
 ${row('明显偏弱的应手',chance(v.riskP))}
 ${row('其他未核验的应手',chance(v.unknownP))}
 </div><div class="probBar" aria-hidden="true"><i style="width:${v.safeP*100}%"></i><i style="width:${v.riskP*100}%"></i></div>
 <p>这里的概率由模型估计。对手相对首选损失至少 2.5 个预期得分百分点的应手计入偏弱应手。未核验的应手单独列出。</p>
 <p>${v.challenging?'满足人类应对难度条件。':'未满足人类应对难度条件。'}Tricky 还要求实战着法属于好棋或不精准，并带来不同于引擎首选的战术威胁。</p>`:''
 const offer=v.sacrificeNote?`<h3>弃子核验${v.offer?' · '+esc(v.offer):''}</h3>
 ${mark.why.includes(v.sacrificeNote)?'':`<p>${esc(v.sacrificeNote)}</p>`}
 ${v.accept?`<div class="auditGrid">${row('接受弃子',v.accept)}${row('接受后相对原局的子力变化',v.material[0]+' 兵')}${row('接受后白方评估',score({cp:v.acceptCp,mate:v.acceptMate}))}</div>
 <p class="auditPv">${esc(v.acceptPv)}</p>
 ${btn('acceptLine','试走 '+esc(v.accept),'arrow','soft small')}`:''}`:''
 dialog('复核依据 · '+esc(label(path(),pos)),`<div class="audit">
 <div class="auditLead">${badge(mark.kind)}<b>${tags[mark.kind][0]}</b><small>Stockfish 19 · ${(v.budget/1000).toFixed(2)} 秒预算</small></div>
 <div class="auditGrid">${row('走前首选',v.best)}${row('走前 / 走后深度',v.depthBefore+' / '+v.depthAfter)}${row('预期得分损失',(mark.loss*100).toFixed(2)+' 个百分点')}</div>
 <p>${esc(mark.why)}</p>${offer}${human}${v.modelError?`<p>${esc(v.modelError)}</p>`:''}</div>`)
}
function feedback(){
 const r=report(),m=r?.marks[pos],e=r?.evals[pos],p=previousBest()
 if(retry)return `<div class="info"><h2>重试 · ${color(cur())==='w'?'白':'黑'}方走棋</h2><p>${wrong||'在棋盘上找出引擎推荐的着法。'}</p><div class="row foot">${btn('hint','提示','eye','small alt')}${btn('back','结束重试','','small alt')}</div></div>`
 if(!m&&pos&&!reviewing())return trialFeedback()
 const k=m?.kind
 const why=m?m.why:pos===0?(r?'点击棋谱或使用方向键，逐步查看分析。':'点击下方「分析全局」，或在棋盘上走棋。'):reviewing()?'引擎正在逐步计算…':'还没有这一步的分析。可以整局分析，也可以切到引擎查看当前局面。'
 return `<div class="info" style="--c:${tags[k]?.[2]||'#658476'}"><div class="flex">${badge(k)}<h3>${label(g.frames,pos)}</h3>${k?`<span class="mark">${tags[k][0]}${k==='tricky'?' · Tricky':''}</span>`:''}<span class="score">${score(e)}</span></div>
   <p>${esc(hiddenFeedback(m,why))}</p>${verificationButton(m)}${p&&m?`<div class="between foot">${hideRecommendations()?'':btn('best','上一步首选 '+p.first,'arrow','small soft','在分支中演示上一步的首选变化')}${btn('retry','重试','retry','small alt')}</div>`:''}</div>`
}
function moveList(){
 const r=report()
 let rows='',pair=[]
 function flush(){rows+=`<div class="pair"><span>${pair[0]}.</span>${pair[1]||'<span></span>'}${pair[2]||'<span></span>'}</div>`}
 g.frames.forEach((f,i)=>{
  if(!i)return
  const prev=g.frames[i-1],n=prev.fen.split(' ')[5]
  if(pair[0]!==n){if(pair.length)flush();pair=[n]}
  const e=r?.evals[i],k=r?.marks[i]?.kind
  pair[color(prev)==='w'?1:2]=btn('go:'+i,`${f.san}${badge(k)}<small>${e?score(e):''}</small>`,'','move '+(pos===i?'on':''),k?tags[k][0]+' · '+tags[k][3]:'')
 })
 if(pair.length)flush()
 return `<div class="scroll moves">${rows}${g.result!=='*'?`<div class="result">${esc(g.result)}</div>`:''}</div>`
}
function stats(){
 const count=(k,c)=>report()?.marks.filter((m,i)=>m?.kind===k&&color(g.frames[i-1])===c).length||0
 return `<div class="scroll stats"><div class="stat muted">${side('w')}<span>点击分类定位</span>${side('b')}</div>${Object.entries(tags).map(([k,t])=>btn('find:'+k,`<strong>${count(k,'w')}</strong><span class="group">${badge(k)}${t[0]}${k==='tricky'?' Tricky':''}</span><strong>${count(k,'b')}</strong>`,'','stat',t[4],!(count(k,'w')+count(k,'b')))).join('')}</div>`
}
function foot(){
 if(reviewing()){
  const done=active.report?.evals.length||0,total=g.frames.length
  return `<div class="bottom"><div class="grow"><small>Stockfish 19　分析中　${done} / ${total}</small><div class="track"><div style="width:${100*done/total}%"></div></div></div>${btn('stop','停止','x','alt')}</div>`
 }
 const r=g.report
 return `<div class="bottom"><div class="group">${r?focusButton():btn('settings',opts.ms+' ms / 局面','settings','plain')}</div>${btn('review',r?'重新分析':'分析全局',r?'retry':'zap',r?'alt':'primary',r?`上次 ${r.opts.ms} ms / 局面 · 参考等级分 ${r.opts.elo}`:'')}</div>`
}

function key(){return (base().chess960?'960 ':'')+base().root+' '+lineArgs().moves.join(' ')}
function trialFeedback(){
 if(!pos)return ''
 const mark=markAt(pos),k=mark?.kind,e=evaluation(),better=!hideRecommendations()&&e?.bestBefore
 const alt=better&&better.uci[0]!==cur().uci
 const message=liveError||live?.mark?.pending&&live.mark.why||mark?.why||(livePending?'Stockfish 正在比较落子前后的局面…':'暂无评定')
 return `<div class="info trial" style="--c:${tags[k]?.[2]||'#658476'}" aria-live="polite">
 <div class="flex">${badge(k)}<h3>${label(path(),pos)}</h3><span class="mark">${k?tags[k][0]+(k==='tricky'?' · Tricky':''):livePending?'评定中…':'未评定'}</span><span class="score">${score(e)}</span></div>
 <p>${esc(hiddenFeedback(mark,message))}</p>${verificationButton(mark)}
 ${better?`<div class="between foot"><small>白方视角　${score(better)} → ${score(e)}</small>${alt?btn('tryBest','试走 '+better.first,'arrow','small soft','从上一步尝试引擎首选'):'<small>引擎首选</small>'}</div>`:liveError?btn('gradeAgain','重新评定','retry','small soft'):''}</div>`
}
function engineLines(){
 const e=evaluation()
 if(hideRecommendations())return `<div class="scroll lines"><div class="group engineTools">${icon('engine')}<b>Stockfish 19</b></div><p class="muted">${awaitingReveal()?'候选着法已隐藏。点击「揭示」或按 → 查看，再按 → 继续走谱。':'正在检查当前局面…'}</p></div>`
 return `<div class="scroll lines"><div class="between engineTools"><b class="group">${icon('engine')}Stockfish 19</b><div class="group">${!base().chess960&&!cur().end?btn('human','人类走法','','alt small','查看 Maia-2 的走法概率'):''}${btn('deeper',livePending?'计算中…':'深入分析','zap','soft small','对当前局面计算至少 3 秒',livePending||!!cur().end)}</div></div>
 <p class="muted" style="margin:10px 0">${cur().end?'对局结束 · '+cur().end:e?`深度 ${e.depth}　白方视角　点击线路试走`:livePending?'正在计算候选着法…':'尚无评估'}</p>
 ${candidates(cur(),e).map(c=>btn('pv:'+c.rank,`<span class="lineEval"><strong>${opts.bestArrow&&c.shown?`<i class="choiceDot" style="background:${c.shade}"></i>`:''}${score(c.line)}</strong><small>${c.delta}</small></span><span class="grow">${esc(c.line.san)}</span>`,'','pv',c.description+' · 点击试走')).join('')}</div>`
}
function requestLive(deep=false){
 const which=key()
 const grade=!!pos&&(!!branch||view==='review'&&!report()?.marks[pos])
 if(!deep&&(liveKey===which||evaluation()||cur().end&&!grade))return
 const previousLoss=markAt(pos-1)?.loss||0
 liveKey=which;livePending=true;liveError=''
 awaitingReport=view==='review'&&!branch&&!deep&&reviewing()
 clearTimeout(liveTimer)
 const current=++lastProgress
 const request=liveRequest=crypto.randomUUID()
 const {ms,threads,hash,elo}=opts
 const players=predictionPlayers()
 const args={...lineArgs(),request,grade,players,previousLoss,opts:{threads,hash,elo,ms:deep?Math.max(3000,ms):grade?Math.min(ms,250):ms}}
 const readyAt=performance.now()+opts.motion
 liveTimer=setTimeout(async()=>{
  try{
   let result=await api('live',{...args,preview:grade&&!deep})
   if(result.mark?.pending&&current===lastProgress&&key()===which){
    live=result
    if(!drag)render(true)
    if(current!==lastProgress||key()!==which)return
    result=await api('live',args)
   }
   if(!result.lines)throw Error('当前计算已中断。')
   // Cached results can beat the landing animation. Let the piece arrive first.
   while(current===lastProgress&&(drag||performance.now()<readyAt))
    await new Promise(resolve=>setTimeout(resolve,24))
   if(current===lastProgress&&key()===which){
    live=result
    if(branch)branch.results.set(pos,result)
   }
  }catch(err){
   if(current===lastProgress)liveError=err.message
  }finally{
   if(current===lastProgress){liveRequest=null;livePending=false;render()}
  }
 },deep?10:grade?35:150)
}
function clearLive(){
 if(livePending&&liveRequest)api('cancel',{request:liveRequest}).catch(()=>{})
 lastProgress++;clearTimeout(liveTimer);livePending=false;live=null;liveKey='';liveError='';liveRequest=null;awaitingReport=false
}
function trail(){
 return `<div class="trail">${path().map((f,i)=>{
  if(!i)return ''
  const k=opts.marks&&branch?.results.get(i)?.mark?.kind
  return btn('go:'+i,(color(path()[i-1])==='w'?label(path(),i):f.san)+badge(k),'',pos===i?'sel':'',k?tags[k][0]:'')
 }).join('')}</div>`
}
function renderReview(){
 if(retry)return titleRow()+feedback()+`<div class="empty">${icon('target')}答案和后续着法已暂时隐藏</div>`
 if(branch)return `<div class="phead between">${openingTitle(positionOpening(),'试走变化')}${btn('back','返回原谱','retry','alt small')}</div>`+trail()+trialFeedback()+senseSlot()+engineLines()+`<div class="bottom"><small>试走变化 · 原谱保持不变</small>${btn('save','另存当前线路','save','soft')}</div>`
 const tabs=`<div class="tabs">${[['moves','着法记录'],['stats','分类统计'],['engine','引擎线路']].map(([id,t])=>btn('tab:'+id,t,'',tab===id?'on':'')).join('')}${btn('legend','','info','ico push','标记说明')}</div>`
 return titleRow()+graph()+(tab!=='engine'?feedback():!report()?.marks[pos]&&!reviewing()?trialFeedback():'')+senseSlot()+tabs+(tab==='moves'?moveList():tab==='stats'?stats():engineLines())+foot()
}
function render(keep=false){
 if(!g)return
 const y=$('#panel .scroll')?.scrollTop
 $('#main').hidden=view==='library';$('#library').hidden=view!=='library'
 $('#nav').innerHTML=[['review','对局复盘'],['book','开局研习'],['library','我的棋库']].map(([id,t])=>btn('nav:'+id,t,id,view===(id==='book'?'study':id)?'on':'')).join('')
 if(view==='library'){clearSense();renderLibrary();return}
 if(positionView&&(positionView.key!==key()||training||retry))closePosition()
 // A preview ahead of a running review yields to the saved search once it reaches this ply.
 if(liveKey&&(key()!==liveKey||awaitingReport&&report()?.evals[pos]))clearLive()
 const showAnalysis=view==='review'?(tab==='engine'||opts.bestArrow||pos&&!reviewing()&&!report()?.marks[pos]):lessonMode==='detail'&&opts.bestArrow
 if(!training&&!retry&&(branch||showAnalysis)&&!evaluation()&&(view==='study'||!reviewing()||branch||pos>0))requestLive()
 syncSense()
 if(awaitingReveal())stopAuto()
 drawBoard()
 if(positionView){paintPosition();return}
 if(senseView?.open){panel.innerHTML=senseDetails();return}
 panel.innerHTML=view==='review'?renderReview():renderStudy()
 paintSense()
 if(keep&&y!=null&&$('#panel .scroll'))$('#panel .scroll').scrollTop=y
 else{
  const item=$('.move.on')||$('.trail .sel')
  if(item){
   const box=item.closest('.scroll,.trail')
   box.scrollTop+=item.getBoundingClientRect().top-box.getBoundingClientRect().top-box.clientHeight*.45
  }
 }
 if(view==='study'&&(lessonMode==='detail'||branch)&&!training)showBranches()
}
function locate(kind){
 const marks=report()?.marks||[]
 const ids=marks.map((m,i)=>m&&(kind?m.kind===kind:keyKinds.includes(m.kind))?i:0).filter(Boolean)
 if(!ids.length){toast('没有找到对应的关键着法');return}
 tab='moves';go(ids.find(i=>i>pos)||ids[0])
}
async function refresh(){
 home=await api('home')
 Object.assign(opts,home.prefs.settings||{})
 updateSoundButton()
 opts.threads=Math.min(home.cores||1,opts.threads)
 if(!home.engine){$('.status').classList.add('off');$('#engine').textContent='未找到引擎'}
 if(home.job.busy&&!watch){active=home.job;monitor()}
}
function pref(id,value){home.prefs[id]=value;return api('pref',{id,value})}
function reset(){
 clearSense()
 closePosition()
 stopAuto();boardMotion.reset();meterScore=null
 clearLive();requestId++;selected='';hint=false;branch=retry=training=null;wrong='';flipped=false
}
let reviewPos=0
async function openGame(id,initial=false){
 const data=await api('game',{id})
 libraryFocus=null
 reset();g=data;view='review';flipped=reviewSide(g)==='black';tab=g.moves.length?'moves':'engine'
 pos=id==='tricky'?1:initial&&id==='demo'?19:0
 render();await pref('recent',id)
}
async function monitor(){
 if(watch)return
 watch=true
 try{
  while(true){
   const result=await api('job')
   active=result
   if(!result.busy){
    if(result.error)toast('分析失败 · '+result.error)
    else if(result.cancelled)toast('本次分析已停止，原报告已保留。')
    else toast('全局分析完成，已保存到我的棋库。')
    await refresh()
    if(g&&g.id===result.id)g=await api('game',{id:result.id})
    if(g)render(true)
    break
   }
   if(g&&view==='review'&&g.id===result.id&&!branch&&!retry&&!drag)render(true)
   await new Promise(r=>setTimeout(r,450))
  }
 }finally{watch=false}
}
async function runReview(){
 if(active?.busy){toast('已有对局正在分析，请先等它完成。');return}
 if(!g.moves.length){tab='engine';requestLive(true);render();return}
 await api('review',{id:g.id,opts})
 clearLive();tab='moves';active={busy:true,id:g.id};render();monitor()
}
const libraryFilter={player:null,scope:'both',colour:'',opening:'',variation:'',kind:'',query:'',page:1}
const pageSize=24
let libraryRows=[],libraryFocus=null,scrollBack=0
const quickKinds=['brilliant','tricky','blunder']
const normalize=s=>String(s||'').toLowerCase().trim()
const allMine='@all-accounts'
const myAccounts=()=>opts.accounts.split(/[,，;；\n]/).map(s=>s.trim()).filter(Boolean)
const accountSide=(game,name)=>name&&['white','black'].find(s=>normalize(game[s])===normalize(name))
function knownAccounts(){
 const names=new Map()
 for(const name of [...myAccounts(),...home.games.map(a=>a.owner)]){
  if(name&&!names.has(normalize(name)))names.set(normalize(name),name)
 }
 return [...names.values()]
}
function reviewSide(game){
 const fixed=opts.perspectives[game.id]
 if(fixed)return fixed
 const owner=accountSide(game,game.owner)
 if(owner)return owner
 for(const name of myAccounts()){
  const side=accountSide(game,name)
  if(side)return side
 }
 const known=knownAccounts()
 return game.side||game.perspective||accountSide(game,libraryFilter.player)||
   (known.length===1&&accountSide(game,known[0]))||'white'
}
const option=(v,label,pick)=>`<option value="${esc(v)}" ${v===pick?'selected':''}>${esc(label)}</option>`
function libraryData(){
 const accounts=knownAccounts()
 const players=accounts.length>1?[allMine,...accounts]:accounts
 const f=libraryFilter
 if(f.player===null||f.player&&!players.includes(f.player)){
  f.player=players[0]||''
  f.scope=f.player?'mine':'both'
  f.colour=''
 }
 const accountSet=new Set(accounts.map(normalize))
 const rows=home.games.map(a=>{
  const special=a.variant==='Chess960'?'Chess960':a.variant==='From Position'?'From Position':''
  const title=special||a.opening?.name||'Undefined'
  const family=familyOf(title)
  const eco=special?'':a.opening?.eco||a.sourceEco||''
  const text=fold([a.white,a.black,a.event,a.date,a.utc,a.id,eco,a.opening?.cn,title,a.sourceOpening,a.sourceEco].join(' '))
  const own=accountSide(a,a.owner)||['white','black'].find(s=>accountSet.has(normalize(a[s])))||''
  return {a,title,family,eco,text,own}
 })
 rows.sort((x,y)=>(y.a.date+y.a.utc).localeCompare(x.a.date+x.a.utc))
 return {players,rows}
}
function ownSide(a){
 if(!libraryFilter.player)return ''
 if(libraryFilter.player===allMine)return librarySides.get(a.id)||''
 return accountSide(a,libraryFilter.player)||''
}
let librarySides=new Map()
function selectedSides(a){
 const {scope}=libraryFilter
 const own=ownSide(a)
 if(scope==='mine')return own?[own]:[]
 if(scope==='opponent')return own?[own==='white'?'black':'white']:[]
 return scope==='both'?['white','black']:[scope]
}
function markedPlies(a,kind){
 if(!kind||!a.done)return []
 return selectedSides(a).flatMap(s=>a.marksBySide?.[s]?.[kind]||[]).sort((x,y)=>x-y)
}
function renderLibrary(){
 const {players,rows}=libraryData()
 const f=libraryFilter
 librarySides=new Map(rows.map(r=>[r.a.id,r.own]))
 libraryRows=rows.filter(r=>!f.player||(f.colour?ownSide(r.a)===f.colour:ownSide(r.a)))
 const openings=new Map()
 for(const r of libraryRows){
  const item=openings.get(r.family)||{key:r.family,name:r.family,n:0}
  item.n++;openings.set(r.family,item)
 }
 const groups=[...openings.values()].sort((x,y)=>y.n-x.n||x.name.localeCompare(y.name))
 if(!openings.has(f.opening))f.opening=''
 const variations=new Map()
 for(const r of libraryRows)if(r.family===f.opening)variations.set(r.title,(variations.get(r.title)||0)+1)
 if(!variations.has(f.variation))f.variation=''
 const scopes=f.player?[['mine','本人着法'],['opponent','对手着法'],['both','双方着法']]:[['both','双方着法'],['white','白方着法'],['black','黑方着法']]
 const library=$('#library')
 library.innerHTML=`<div class="between"><div class="flex"><h1>我的棋库</h1><span class="tag">${libraryRows.length} 局</span></div>
 <div class="group">${ib('refreshGames','retry','刷新棋库')}${btn('blank','新建分析','plus','soft')}</div></div>
 <div class="libFilters">
 <div class="searchGrid">
 ${players.length?`<select aria-label="棋手" id="libPlayer"><option value="">全部棋谱</option>${players.map(p=>option(p,p===allMine?'我的全部账号':p,f.player)).join('')}</select>`:''}
 ${f.player?`<select id="libColor" aria-label="棋手执色"><option value="">全部执色</option>${option('white','执白',f.colour)}${option('black','执黑',f.colour)}</select>`:''}
 <input id="gameQuery" value="${esc(f.query)}" type="search" placeholder="搜索对手、开局、ECO 或日期" aria-label="搜索棋谱">
 <select id="libOpening" aria-label="开局筛选"><option value="">全部开局</option>${groups.map(x=>option(x.key,`${x.name}（${x.n}）`,f.opening)).join('')}</select>
 ${variations.size?`<select id="libVariation" aria-label="变例筛选"><option value="">全部变例</option>${[...variations].sort((a,b)=>b[1]-a[1]).map(([name,n])=>option(name,(variationOf(name)||name)+'（'+n+'）',f.variation)).join('')}</select>`:''}
 <select aria-label="标记归属" id="libScope">${scopes.map(([v,n])=>option(v,n,f.scope)).join('')}</select>
 </div><div class="markFilters" id="markFilters"></div></div>
 <div class="between libCount"><span id="matchCount" aria-live="polite"></span><small>按对局时间排序</small></div>
 <div class="games"></div><div id="pageNav" class="group"></div>`
 $('#gameQuery').oninput=e=>{f.query=e.target.value;f.page=1;listGames()}
 $('#libOpening').onchange=e=>{f.opening=e.target.value;f.variation='';f.page=1;renderLibrary()}
 if($('#libVariation'))$('#libVariation').onchange=e=>{f.variation=e.target.value;f.page=1;listGames()}
 $('#libScope').onchange=e=>{f.scope=e.target.value;f.page=1;listGames()}
 if($('#libPlayer'))$('#libPlayer').onchange=e=>{
  f.player=e.target.value;f.scope=f.player?'mine':'both';f.colour='';f.page=1;f.opening='';renderLibrary()
 }
 if($('#libColor'))$('#libColor').onchange=e=>{f.colour=e.target.value;f.page=1;renderLibrary()}
 listGames()
}
function listGames(){
 const f=libraryFilter
 const terms=fold(f.query).split(/\s+/).filter(Boolean)
 const baseRows=libraryRows.filter(r=>(!f.opening||r.family===f.opening)&&(!f.variation||r.title===f.variation)&&terms.every(t=>r.text.includes(t)))
 const count=k=>baseRows.filter(r=>markedPlies(r.a,k).length).length
 const labels=k=>k==='tricky'?'Tricky':tags[k][0]
 const chips=['',...quickKinds].map(k=>`<button data-act="markFilter:${k}" aria-pressed="${f.kind===k}" class="chip ${f.kind===k?'active':''}" style="--accent:${k?tags[k][2]:'var(--mint)'}">${k?badge(k)+labels(k):'全部'} <span>${k?count(k):baseRows.length}</span></button>`).join('')
 const others=Object.keys(tags).filter(k=>!quickKinds.includes(k))
 $('#markFilters').innerHTML=chips+`<select id="moreMarks" aria-label="更多标记" class="${others.includes(f.kind)?'active':''}"><option value="">更多标记</option>${others.map(k=>option(k,tags[k][0]+`（${count(k)}）`,f.kind)).join('')}</select>`+btn('clearFilters','清空筛选','x','plain small')
 $('#moreMarks').onchange=e=>{f.kind=e.target.value;f.page=1;listGames()}
 const matches=f.kind?baseRows.filter(r=>markedPlies(r.a,f.kind).length):baseRows
 const pages=Math.max(1,Math.ceil(matches.length/pageSize))
 f.page=Math.min(pages,Math.max(1,f.page))
 const available=baseRows.filter(r=>r.a.done).length
 const hits=matches.reduce((n,r)=>n+markedPlies(r.a,f.kind).length,0)
 $('#matchCount').innerHTML=`<b>${matches.length} 局</b>${f.kind?`　·　${hits} 手${labels(f.kind)}`:''}${available<baseRows.length?`　<small>${baseRows.length-available} 局待分析</small>`:''}`
 $('.games').innerHTML=matches.slice((f.page-1)*pageSize,f.page*pageSize).map(gameCard).join('')||`<div class="empty">${icon('library')}没有符合条件的棋谱${btn('clearFilters','清空筛选','','soft')}</div>`
 $('#pageNav').innerHTML=pages>1?ib('libPage:1','first','第一页',f.page===1)+ib('libPage:'+(f.page-1),'prev','上一页',f.page===1)+`<span>${f.page} / ${pages}</span>`+ib('libPage:'+(f.page+1),'next','下一页',f.page===pages)+ib('libPage:'+pages,'last','最后一页',f.page===pages):''
}
function gameCard({a,title,eco}){
 const {kind}=libraryFilter
 const own=ownSide(a)
 const outcome=!own||a.result==='*'?a.result:a.result==='1/2-1/2'?'和棋':(a.result==='1-0')===(own==='white')?'胜':'负'
 const keys=[...new Set([kind,...quickKinds].filter(Boolean))]
 const hits=keys.map(k=>{
  const n=markedPlies(a,k).length
  if(!n)return ''
  return btn('libHit:'+a.id+':'+k,badge(k)+n,'','small libBadge','跳到'+tags[k][0]+'着法')
 }).join('')
 const name=c=>`<div class="ellip ${own===c?'self':''}">${side(c==='white'?'w':'b')}${esc(a[c])} <small>${esc(c==='white'?a.wr:a.br)}</small></div>`
 const event=a.event.replace(/^Lichess · (?:rated |casual )?/,'').replace(' game · ',' · ')
 return `<article class="game"><div class="between"><small class="ellip" title="${esc(a.event)}">${esc(a.date.replace(/\.\?\?/g,'').replaceAll('.','-'))}　${esc(event)}</small><span class="tag ${outcome==='胜'?'mint':outcome==='负'?'danger':''}">${esc(outcome)}</span></div>
 ${btn('open:'+a.id,name('white')+name('black'),'','open',kind?'定位第一手'+tags[kind][0]:'打开棋谱')}
 <div class="group libOpening" title="${esc(title)}">${eco?`<span class="eco">${esc(eco)}</span>`:''}<span>${openingLabel(title)}</span></div>
 <div class="between libBottom"><div class="group">${hits||`<small>${a.size} 步</small>`}</div>
 <div class="group"><small>${active?.busy&&active.id===a.id?'分析中':a.done?'已分析':'待分析'}</small>${['demo','tricky'].includes(a.id)?'':ib('delete:'+a.id,'trash','删除这盘棋')}</div></div></article>`
}
async function openLibraryGame(id,kind){
 scrollBack=window.scrollY
 const a=home.games.find(x=>x.id===id)
 const sides=selectedSides(a)
 await openGame(id)
 libraryFocus=kind?{id,kind,sides}:null
 const plies=focusPlies()
 go(plies[0]??pos)
 window.scrollTo(0,0)
}
function focusPlies(){
 if(!libraryFocus||libraryFocus.id!==g.id||!g.report)return []
 const {kind,sides}=libraryFocus
 return g.report.marks.flatMap((m,i)=>m?.kind===kind&&sides.includes(color(g.frames[i-1])==='w'?'white':'black')?[i]:[])
}
function nextFocus(){
 const plies=focusPlies()
 tab='moves'
 if(plies.length)go(plies.find(i=>i>pos)??plies[0])
 else locate()
}
function focusButton(){
 const plies=focusPlies()
 if(!plies.length)return btn('key','下一关键步','next','soft','跳到下一处关键着法')
 return btn('nextFocus',badge(libraryFocus.kind)+`定位 ${plies.indexOf(pos)+1||'–'}/${plies.length}`,'next','soft','跳到下一处筛选命中着法')
}
let familyPick='',explorerMode='book'
const shortSan=s=>s.replace(/(\d+\.) /g,'$1')
async function study(here=false,preserve=false){
 const from=here?lineArgs():null
 const fromBlack=here&&flipped
 if(view==='review')reviewPos=branch?.back??retry?.from??pos
 if(!book)book=await api('book')
 reset();view='study'
 if(!preserve){filter='families';query='';familyPick='';explorerMode='book'}
 if(here){
  flipped=fromBlack
  const seq=await api('path',from)
  lesson={id:null,game:{...from,frames:seq.frames,white:g.white,black:g.black,perspective:flipped?'black':'white'},name:'当前线路',guide:'从实战局面出发，点击下方续着或直接在棋盘上试走。'}
  pos=from.moves.length;lessonMode='detail'
 }else{
  lesson={id:null,game:{root,moves:[],frames:(await api('path',{root,moves:[]})).frames,white:'白方',black:'黑方'}}
  pos=0;lessonMode='list'
 }
 render()
}
async function selectLesson(id){
 const game=await api('lesson',{id})
 reset();lesson={id,game,...book[id]};lessonMode='detail';pos=game.moves.length;render()
}
function bookList(){
 const slim=s=>fold(s).replace(/\d+\.\s*/g,'').replace(/\s/g,'')
 const q=slim(query)
 const list=$('.learn')
 const routes=new Set()
 if(filter==='families'&&!familyPick&&!q){
  const groups=new Map(),played=new Map()
  for(const a of home.games)if(a.opening&&!['demo','tricky'].includes(a.id)){
   const key=familyOf(a.opening.name)
   played.set(key,(played.get(key)||0)+1)
  }
  book.forEach((r,i)=>{
   if(routes.has(r.san))return
   routes.add(r.san)
   const name=familyOf(r.name)
   const group=groups.get(name)||{name,id:i,n:0,games:played.get(name)||0}
   group.n++
   if(r.san.length<book[group.id].san.length)group.id=i
   groups.set(name,group)
  })
  const items=[...groups.values()].sort((a,b)=>b.games-a.games||b.n-a.n||a.name.localeCompare(b.name))
  list.innerHTML=`<div class="learn-title">${items.length} 个开局 · 按我的对局数排序</div>`+items.map(a=>
    btn('family:'+a.id,`<div class="grow"><b>${esc(a.name)}</b><small>${esc(shortSan(book[a.id].san))}</small></div><div class="familyCount">${a.games?`<b>${a.games} 局</b>`:''}<small>${a.n} 条线路</small></div>${icon('next')}`,'','familyRow')).join('')
  return
 }
 const filtered=[]
 for(let i=0;i<book.length;i++){
  const r=book[i]
  if(filter==='families'&&familyPick&&familyOf(r.name)!==familyPick)continue
  if(!q&&filter==='featured'&&!r.guide)continue
  if(filter==='stars'&&!home.prefs.stars?.includes(i))continue
  if(q&&![r.name,r.alias,r.cn,r.eco,r.san].some(s=>slim(s).includes(q)))continue
  if(filter==='families'&&routes.has(r.san))continue
  routes.add(r.san)
  filtered.push(i)
 }
 if(familyPick)filtered.sort((a,b)=>book[a].movesCount-book[b].movesCount||book[a].name.localeCompare(book[b].name))
 const total=filtered.length
 function batch(start){
  const html=filtered.slice(start,start+80).map(i=>{
   const r=book[i],p=home.prefs.trained?.[i],fav=home.prefs.stars?.includes(i)
   const title=familyPick?esc(variationOf(r.name)||r.name):openingLabel(r.name)
   return `<div class="lesson"><button class="body" data-act="lesson:${i}"><div class="flex"><span class="eco">${r.eco}</span><b class="lessonName" title="${esc(r.name)}">${title}</b>${p?`<span class="tag">已练 ${p}</span>`:''}</div><small class="ellip" title="${esc(r.san)}">${esc(shortSan(r.san))}</small></button><button title="收藏线路" class="ico ${fav?'mint':''}" data-act="star:${i}">${icon('star',fav)}</button></div>`
  }).join('')
  return html+(total>start+80?btn('more:'+(start+80),'显示更多','next','plain'):'')
 }
 $('.learn').innerHTML=`<div class="learn-title">${total} 条线路</div>`+batch(0)+(total?'':'<div class="empty">暂无符合条件的线路</div>')
 $('.learn').onscroll=null
 $('.learn').addMore=(at)=>{const b=$('[data-act^="more:"]');if(b)b.outerHTML=batch(at)}
}
function renderStudy(){
 if(lessonMode==='list'&&!branch){
  queueMicrotask(()=>{if(!$('#search'))return;bookList();$('#search').oninput=e=>{query=e.target.value;bookList();$('.learn').scrollTop=0}})
  return `<div class="phead between"><h2>开局研习</h2><span class="muted">${book.length.toLocaleString()} 条离线线路</span></div>
  <div class="search"><input id="search" value="${esc(query)}" placeholder="搜索开局、变例、ECO 或走法，如 Vienna Gambit"></div>
  <div class="tabs bookTabs">${[['families','按开局'],['featured','精选讲解'],['all','全部线路'],['stars','收藏']].map(([id,n])=>btn('filter:'+id,n,'',filter===id?'on':'')).join('')}</div>
  ${familyPick?btn('filter:families',esc(familyPick),'prev','pickedFamily','返回开局列表'):''}<div class="learn scroll"></div>`
 }
 const o=positionOpening()
 const title=!branch&&lesson.id!=null&&(pos===base().moves.length||training)?lesson:o
 const head=`<div class="phead"><div class="between">${btn('list','开局目录','prev','small plain')}${branch?btn('back','返回线路','retry','alt small'):''}${lesson.id!=null&&!training?ib('star:'+lesson.id,'star',home.prefs.stars?.includes(lesson.id)?'取消收藏':'收藏线路'):''}</div>
 ${openingTitle(title,pos?'Unclassified':'Starting Position')}</div>`
 if(training){
  const w=training.c==='w'
  return head+`<div class="train"><h3>${side(training.c)}　${w?'执白':'执黑'}练习</h3><div class="track"><div style="width:${100*pos/path().slice(1).length}%"></div></div><small>第 ${pos} / ${path().length-1} 步　偏离线路 ${training.wrong} 次</small>
  <div class="msg ${wrong?'danger':''}">${training.done?'完成了这条线路！':wrong|| (training.waiting?'对方走棋中…':hint?'提示 · '+path()[pos+1].san:'请在棋盘上走出下一步。')}</div>
  ${training.done?`<p>${esc(lesson.guide||lesson.san)}</p>`:''}
  <div class="row">${training.done?btn('train:'+training.c,'再练一次','retry','primary'):btn('hint','显示提示','eye','soft','',training.waiting)}${btn('endtrain','返回学习','','alt')}</div></div>`
 }
 return head+(lesson.guide&&!branch?`<div class="note">${esc(lesson.guide)}</div>`:'')+trail()+(branch?trialFeedback()+senseSlot():'')+
 `<div class="tabs explorerTabs">${btn('explore:book','开局库','','', '查看收录线路')}${btn('explore:personal','我的对局','','','按当前局面统计个人棋谱')}</div>
 <div class="scroll learn"><div class="learn-title">${explorerMode==='personal'?'实战续着 · 白胜 / 和棋 / 黑胜':'后续走法 · 数字表示收录的线路数'}</div><div id="branches"></div></div>
 <div class="bottom">${btn('save','转到复盘','review','alt','另存当前局面与此前走法并分析')}${!branch&&base().moves.length?`<div class="group">${btn('train:w','练白方','','primary','',!base().frames.slice(0,-1).some(f=>color(f)==='w'))}${btn('train:b','练黑方','','soft','',!base().frames.slice(0,-1).some(f=>color(f)==='b'))}</div>`:btn('use','练这条线','target','primary','',!pos)}</div>`
}
async function showBranches(){
 const box=$('#branches')
 if(!box)return
 const personal=explorerMode==='personal'
 $('[data-act="explore:'+explorerMode+'"]').classList.add('on')
 box.innerHTML='<small>正在匹配局面…</small>'
 const data=await api('branches',{...lineArgs(),personal})
 if(!box.isConnected)return
 const current=positionOpening()
 box.innerHTML=data.branches.map(x=>{
  const title=x.line?.name||current?.name||'Unclassified'
  const result=x.results?`<span class="outcomes"><small>${x.results.join(' / ')}</small><span>${x.results.map(n=>`<i style="width:${100*n/x.count}%"></i>`).join('')}</span></span>`:''
  return btn('play:'+x.uci,`<b>${esc(x.san)}</b><span class="branchName">${openingLabel(title)}</span><small>${x.count} ${personal?'局':'条'}</small>${result}`,'','branch',title)
 }).join('')||`<div class="empty">${personal?'个人棋谱前 20 回合中没有这一局面的续着。':'已走出收录线路。可继续试走或转到复盘。'}</div>`
}
function advanceTraining(){
 const t=training
 if(pos===path().length-1){
  t.done=true;t.waiting=false
  if(lesson.id!=null){const rec=home.prefs.trained||{};rec[lesson.id]=(rec[lesson.id]||0)+1;pref('trained',rec)}
 }else{
  t.waiting=color(cur())!==t.c
  if(t.waiting)setTimeout(()=>{if(t===training){pos++;advanceTraining()}},460)
 }
 render()
}

function dialog(title,html){
 modal.innerHTML=`<div class="between"><h2>${title}</h2>${ib('close','x','关闭')}</div>${html}<div id="err"></div>`
 if(!modal.open)modal.showModal()
}
function showImport(){
 dialog('导入棋谱',`<label class="drop">${icon('upload')}选择或拖入 PGN 文件<small>支持多局文件，最多 200 局</small><input type="file" id="file" accept=".pgn,.txt,.fen" hidden></label>
 <textarea id="text" placeholder="粘贴 PGN、走法或 FEN&#10;&#10;1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5"></textarea><p>导入标准棋谱的主线。棋谱和分析结果仅保存在本机。</p><div class="dialogEnd">${btn('importOnly','仅导入','','alt')}${btn('importReview','导入并分析首局','zap','primary')}</div>`)
 const read=async f=>{
  if(!f)return
  if(f.size>6000000)return toast('请使用 6 MB 以内的文件。')
  const bytes=await f.arrayBuffer()
  let content
  try{content=new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
  catch{content=new TextDecoder('gb18030').decode(bytes)}
  $('#text').value=content
 }
 $('#file').onchange=e=>read(e.target.files[0])
 modal.ondragover=e=>e.preventDefault()
 modal.ondrop=e=>{e.preventDefault();if($('#text'))read(e.dataTransfer.files[0])}
}
const soundSlots={move:'普通落子',opponent:'对手落子',capture:'吃子',castle:'王车易位',check:'将军',promotion:'升变',brilliant:'!! 绝妙',tricky:'!? Tricky',blunder:'?? 严重失误'}
function soundFiles(){
 const list=$('#soundFiles')
 if(!list)return
 list.innerHTML=Object.entries(soundSlots).map(([id,title])=>{
  const name=boardSound.filename(id)
  return `<div class="soundFile">
   <div class="grow"><b>${title}</b><small class="ellip" title="${esc(name)}">${esc(name||'默认音效')}</small></div>
   ${name?ib('sample:'+id,'play','试听'+title)+ib('restore:'+id,'retry','恢复默认'+title):''}
   ${btn('pick:'+id,name?'替换':'导入','upload','alt small','选择'+title+'音效')}
   <input type="file" hidden id="audio-${id}" accept=".wav,.mp3,.ogg,.m4a,.flac">
  </div>`
 }).join('')
 list.onchange=async e=>{
  const file=e.target.files?.[0]
  if(!file)return
  const id=e.target.id.slice(6)
  e.target.value=''
  const message=$('#soundMessage')
  message.textContent='正在读取音效…'
  try{
   await boardSound.replace(id,file)
   soundFiles()
   message.textContent=soundSlots[id]+'已保存到本机。'
  }catch(err){message.textContent=err.message}
 }
}
function settings(){
 const select=(s,k,options)=>`<label>${s}<select id="${k}">${options.map(([v,n])=>`<option value="${v}" ${opts[k]===v?'selected':''}>${n}</option>`).join('')}</select></label>`
 const accounts=knownAccounts()
 dialog('复盘设置',`<h3 class="settingTitle">我方在下</h3><div class="form">
 <label>我的账号<input id="accounts" maxlength="240" placeholder="${esc(accounts.length===1?accounts[0]:'自动识别')}" value="${esc(opts.accounts)}"></label>
 <label>本局执色<select id="perspective" ${view!=='review'?'disabled':''}>
 ${[['','自动识别'],['white','我执白'],['black','我执黑']].map(([id,name])=>option(id,name,opts.perspectives[g.id]||'')).join('')}</select></label></div>
 <p>多个账号用逗号分隔。在棋库中选择「我的全部账号」可合并查看本人着法。</p>
 <hr><h3>棋盘提示</h3>
 <div class="soundChecks"><label><input type="checkbox" id="bestArrow" ${opts.bestArrow?'checked':''}>显示候选箭头</label>
 <label><input type="checkbox" id="marks" ${opts.marks?'checked':''}>显示着法标记</label></div>
 <div class="soundChecks"><label><input type="checkbox" id="tactics" ${opts.tactics?'checked':''}>战术嗅觉</label><small>复盘与试走时提示 !! 和强制战术</small></div>
 <div class="arrowSetting">${select('与首选的最大分差','arrowGap',[[25,'0.25 兵'],[50,'0.50 兵'],[75,'0.75 兵'],[100,'1.00 兵']])}
 <div class="arrowScale" aria-hidden="true">首选<i></i>较弱</div></div>
 <p>最多显示三条箭头，颜色越深越好。同分同色，强制将杀按步数比较。</p>
 <hr><h3>棋盘动效与声音</h3><div class="form">
 ${select('棋子移动','motion',[[0,'关闭动画'],[100,'快速'],[180,'标准'],[300,'舒缓']])}
 ${select('自动回放间隔','pace',[[650,'0.65 秒'],[1250,'1.25 秒'],[2000,'2 秒'],[3000,'3 秒']])}</div>
 <div class="soundRow"><label><input type="checkbox" id="sound" ${opts.sound?'checked':''}>音效</label>
 <input type="range" id="volume" min="0" max="100" value="${opts.volume}" aria-label="音效音量"><output id="volumeLabel">${opts.volume}%</output></div>
 <div class="soundChecks"><label><input type="checkbox" id="markSound" ${opts.markSound?'checked':''}>特殊标记提示音</label></div>
 <div class="samples"><small>试听</small>${[['move','落子'],['capture','吃子'],['brilliant','绝妙'],['tricky','Tricky'],['blunder','失误']].map(([id,name])=>btn('sample:'+id,(tags[id]?badge(id):'')+name,'','small alt')).join('')}</div>
 <details class="customSounds"><summary>导入自定义音效</summary>
 <p>选择自己的 WAV、MP3、OGG、M4A 或 FLAC 文件。每段最长 10 秒，最大 2 MB。导入和恢复默认立即生效，文件只存本机。</p>
 <div id="soundFiles"></div><small class="mint" id="soundMessage" role="status"></small></details>
 <hr><h3>Stockfish 19 · NNUE</h3><div class="form">
 ${select('每个局面的计算时间','ms',[[100,'快速 · 0.1 秒'],[300,'标准 · 0.3 秒'],[1000,'精细 · 1 秒'],[3000,'深入 · 3 秒'],[10000,'深度 · 10 秒'],[30000,'长考 · 30 秒']])}
 <label>参考等级分<input type="number" min="400" max="3000" id="elo" value="${opts.elo}"></label>
 <label>线程数（最多 ${Math.min(64,home.cores)}）<input id="threads" type="number" min="1" max="${Math.min(64,home.cores)}" value="${opts.threads}"></label>
 ${select('哈希表大小','hash',[64,128,256,512,1024,2048].map(x=>[x,x+' MB']))}</div>
 <p>参考等级分只影响本地分类，不限制引擎棋力。变更参数后，重新分析可更新已保存的报告。</p>
 <div class="dialogEnd">${btn('legend','标记说明','info','alt')}${btn('apply','保存设置','','primary')}</div>`)
 soundFiles()
 $('#volume').oninput=e=>{
  $('#volumeLabel').value=e.target.value+'%'
  $('#sound').checked=Number(e.target.value)>0
  boardSound.hush()
 }
 $('#sound').onchange=e=>{
  if(!e.target.checked)boardSound.hush()
  else if(+$('#volume').value===0){$('#volume').value=55;$('#volumeLabel').value='55%'}
 }
}
function legend(){
 dialog('着法标记与准确度',`<div class="legend">${Object.keys(tags).map(k=>`<div>${badge(k)}<span>${tags[k][0]}<br><small>${tags[k][3]}</small></span><span>${tags[k][4]}</span></div>`).join('')}</div>
 <p>特殊候选由 Stockfish 19 复核走前、走后和接受弃子的变化。Tricky 结合 Maia-2 对双方走法的概率预测，要求实战着法概率低于 30%，已核验偏弱应手的概率合计至少 35%，可接受应手的概率合计低于 60%。</p>
 <p>准确度为每步 100 × exp(−5 × 预期得分损失) 的平均值。此处的标记和分数是本地估算，可能与 Chess.com 不同。优势图上方代表白方占优。</p>`)
}
async function handle(action,e){
 const [a,v]=action.split(':'),n=Number(v)
 if(!['auto','mute'].includes(a))stopAuto()
 if(awaitingReveal()&&a==='planToggle')return toast('先点击「揭示」或按 →，再查看局面分析。')
 if(a.startsWith('plan'))return positionAction(a,v)
 if(a.startsWith('sense'))return senseAction(a,n,action.split(':')[2])
 switch(a){
 case 'auto':toggleAuto();break
 case 'mute':
  opts.sound=!(opts.sound&&opts.volume>0)
  if(opts.sound&&!opts.volume)opts.volume=55
  if(opts.sound)boardSound.preview('move',opts.volume)
  else boardSound.hush()
  updateSoundButton();await pref('settings',opts);break
 case 'sample':
  boardSound.preview(v,Number($('#volume').value));break
 case 'pick':$('#audio-'+v).click();break
 case 'restore':
  await boardSound.restore(v)
  soundFiles()
  if($('#soundMessage'))$('#soundMessage').textContent=soundSlots[v]+'已恢复默认。'
  break
 case 'close':modal.close();break
 case 'evidence':evidence();break
 case 'human':await humanMoves();break
 case 'humanPlay':
  modal.close()
  if(cur().legal.includes(v))await variation(pos,[v],branch?.back??pos)
  break
 case 'acceptLine':{
  const moves=markAt(pos)?.verification?.acceptUci
  modal.close()
  if(moves&&cur().legal.includes(moves[0]))await variation(pos,moves,branch?.back??pos)
  break
 }
 case 'settings':settings();break
 case 'apply':
  closePosition()
  for(const k of ['elo','threads'])if(!$('#'+k).value||!$('#'+k).reportValidity())return toast('请填写有效的等级分和线程数。')
  for(const k of ['ms','elo','threads','hash','motion','pace','volume','arrowGap'])opts[k]=Number($('#'+k).value)
  for(const k of ['sound','marks','markSound','bestArrow','tactics'])opts[k]=$('#'+k).checked
  opts.accounts=$('#accounts').value.trim()
  if(view==='review'){
   const side=$('#perspective').value
   if(side)opts.perspectives[g.id]=side
   else delete opts.perspectives[g.id]
   flipped=reviewSide(g)==='black'
  }
  boardSound.hush();updateSoundButton()
  branch?.results.clear()
  await pref('settings',opts);modal.close();clearLive();render();toast('已保存设置');break
 case 'legend':legend();break
 case 'import':showImport();break
 case 'importOnly':case 'importReview':{
  const r=await api('import',{text:$('#text').value})
  modal.close();await refresh();await openGame(r.id)
  toast(`已导入 ${r.count} 局棋谱`)
  if(a==='importReview'&&g.moves.length)await runReview()
  break
 }
 case 'export':{
  const {pgn}=await api('export',{id:g.id})
  const el=document.createElement('a')
  el.href=URL.createObjectURL(new Blob([pgn+'\n'],{type:'application/x-chess-pgn;charset=utf-8'}))
  el.download=`ChessLab-${g.id.slice(0,8)}.pgn`;el.click()
  setTimeout(()=>URL.revokeObjectURL(el.href),5000);break
 }
 case 'nav':
  if(v==='review'){
   if(view!=='review'){reset();view='review';flipped=reviewSide(g)==='black';pos=reviewPos;tab=g.moves.length?'moves':'engine';render()}
  }else if(v==='library'){
   if(view==='review')reviewPos=branch?.back??retry?.from??pos
   reset();view='library';await refresh();render();window.scrollTo(0,scrollBack)
  }else await study()
  break
 case 'open':await openLibraryGame(v,libraryFilter.kind);break
 case 'libHit':await openLibraryGame(v,action.split(':')[2]);break
 case 'markFilter':libraryFilter.kind=v;libraryFilter.page=1;listGames();break
 case 'libPage':libraryFilter.page=n;listGames();window.scrollTo(0,0);break
 case 'clearFilters':
  Object.assign(libraryFilter,{scope:libraryFilter.player?'mine':'both',colour:'',opening:'',variation:'',kind:'',query:'',page:1})
  renderLibrary();window.scrollTo(0,0);break
 case 'refreshGames':await refresh();renderLibrary();break
 case 'nextFocus':nextFocus();break
 case 'delete':dialog('删除这盘棋？',`<p>该棋谱和本地分析报告将一起删除，无法撤销。</p><div class="dialogEnd">${btn('close','取消','','alt')}${btn('remove:'+v,'确认删除','trash','danger alt')}</div>`);break
 case 'remove':
  await api('delete',{id:v});modal.close();await refresh()
  if(g.id===v){g=await api('game',{id:home.games[0].id});reviewPos=0}
  render();break
 case 'blank':case 'save':{
  const args=a==='blank'?{root,moves:[]}:{...lineArgs(),perspective:flipped?'black':'white'}
  const saved=await api('save',args)
  await refresh();await openGame(saved.id);pos=args.moves.length;tab='engine';render()
  if(pos)toast('已另存至我的棋库')
  break
 }
 case 'review':await runReview();break
 case 'stop':await api('stop',{id:g.id});break
 case 'flip':flipped=!flipped;drawBoard();break
 case 'copy':await navigator.clipboard.writeText(cur().fen);toast('已复制当前局面的 FEN');break
 case 'first':go(0);break
 case 'last':go(path().length-1);break
 case 'prev':go(pos-1);break
 case 'next':if(!revealTactic())go(pos+1);break
 case 'go':go(n);break
 case 'graph':{
  const box=$('.graph').getBoundingClientRect()
  go(Math.round((e.clientX-box.left)/box.width*g.moves.length));break
 }
 case 'tab':tab=v;render();break
 case 'key':locate();break
 case 'find':locate(v);break
 case 'best':await variation(pos-1,previousBest().uci,pos);break
 case 'tryBest':await variation(pos-1,evaluation().bestBefore.uci,branch?.back??pos);break
 case 'gradeAgain':clearLive();render();break
 case 'currentBest':case 'alternative':case 'pv':{
  const candidate=candidates(cur(),positionView?.analysis||evaluation())[a==='currentBest'?0:n]
  if(candidate)await variation(pos,candidate.line.uci,branch?.back??pos)
  break
 }
 case 'deeper':requestLive(true);render();break
 case 'retry':retry={from:pos,best:previousBest().uci[0]};wrong='';hint=false;selected='';pos--;render();break
 case 'hint':hint=true;wrong='';render();break
 case 'back':
  pos=retry?.from??branch?.back??pos;branch=retry=null;tab='moves';selected='';hint=false;wrong='';clearLive();render();break
 case 'studyHere':await study(true);break
 case 'studyLine':
  if(view==='review')reviewPos=branch?.back??retry?.from??pos
  if(!book)book=await api('book')
  view='study';filter='families';familyPick=familyOf(book[n].name);query='';explorerMode='book';await selectLesson(n);break
 case 'explore':explorerMode=v;render();break
 case 'family':familyPick=familyOf(book[n].name);query='';render();break
 case 'filter':filter=v;query='';familyPick='';render();break
 case 'lesson':await selectLesson(n);break
 case 'list':await study(false,true);break
 case 'more':$('.learn').addMore(n);break
 case 'star':{
  const set=new Set(home.prefs.stars||[])
  if(set.has(n))set.delete(n);else set.add(n)
  await pref('stars',[...set])
  if(lessonMode==='list'&&filter!=='stars'){
   const b=e.target.closest('button');b.innerHTML=icon('star',set.has(n));b.classList.toggle('mint',set.has(n))
  }else render(true)
  toast(set.has(n)?'已收藏线路':'已取消收藏');break
 }
 case 'play':modal.close();await play(v);break
 case 'use':
  lesson={id:null,name:'自选线路',game:{...lineArgs(),frames:path().slice(0,pos+1),white:'白方',black:'黑方'}}
  branch=null;lessonMode='detail';render();break
 case 'train':
  training={c:v,wrong:0};pos=0;flipped=v==='b';wrong='';hint=false;selected='';advanceTraining();break
 case 'endtrain':training=null;flipped=base().perspective==='black';hint=false;wrong=selected='';pos=base().moves.length;render();break
 }
}
document.addEventListener('click',e=>{
 const target=e.target.closest('[data-act]')
 if(target&&!target.disabled)handle(target.dataset.act,e)
})
document.addEventListener('keydown',e=>{
 if(modal.open||view==='library'||/INPUT|TEXTAREA|SELECT/.test(e.target.nodeName)||!g||e.ctrlKey||e.altKey||e.metaKey)return
 if(e.key==='Escape'){
  stopAuto()
  if(positionView){closePosition();render();return}
  if(senseView?.open){senseAction('senseClose');return}
  if(branch||retry)handle('back',e)
  else{selected='';drawBoard()}
  return
 }
 if(e.repeat&&[' ','m','M'].includes(e.key)){e.preventDefault();return}
 const a={ArrowLeft:'prev',ArrowRight:'next',Home:'first',End:'last',f:'flip',F:'flip',m:'mute',M:'mute',' ':'auto'}[e.key]
 if(a){e.preventDefault();handle(a,e)}
})
async function start(){
 document.querySelectorAll('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon)))
 await refresh()
 await boardSound.load().catch(()=>toast('自定义音效未加载，暂用内置音效。'))
 const id=home.games.find(a=>a.id===home.prefs.recent)?.id||'demo'
 await openGame(id,true)
 if(location.hash==='#library'){
  reviewPos=pos;view='library';render()
 }
 setInterval(()=>api('ping').catch(()=>toast('本地服务已关闭，请重新打开 ChessLab。')),20000)
}
start()
