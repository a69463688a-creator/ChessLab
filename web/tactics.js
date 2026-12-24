"use strict"
// One alert per exact position, history and evaluation. Only the user opens its solution.
let senseView=null
const senseCache=new Map()
// Compare full moves (including promotions), never SAN fragments or board orientation.
function missedTactic(){
 const first=senseView?.hit?.lines[0].moves[0]
 return view==='review'&&!branch&&!!first&&first.uci!==g.moves[pos]
}
function awaitingReveal(){
 return missedTactic()&&!senseView.revealed
}
function hideRecommendations(){
 if(view!=='review'||branch||!opts.tactics||training||retry||positionView||!pos||cur().end)return false
 // The engine can finish before the tactical check. Do not flash its answer for a frame.
 if(livePending||evaluation()?.mark?.pending)return true
 return !!senseView?.screening||awaitingReveal()
}
function revealTactic(){
 if(!awaitingReveal())return false
 senseView.revealed=true
 render(true)
 return true
}
function hiddenFeedback(mark,message){
 if(!hideRecommendations())return message
 const loss=mark?.loss
 if(loss>=.02)return `这一步使预期得分下降约 ${Math.round(loss*100)}%。`
 return awaitingReveal()?`轮到${planColor(color(cur()))}，试着找出战术机会。`:'正在检查对方的应手…'
}
function clearSense(){
 const s=senseView
 senseView=null
 if(!s)return
 clearTimeout(s.timer)
 clearTimeout(s.wait)
 if(s.running)api('cancelTactics',{request:s.request}).catch(()=>{})
}
function syncSense(){
 const e=evaluation()
 if(!opts.tactics||!pos||training||retry||positionView||cur().end||!e?.lines?.length||
    view!=='review'&&!branch||livePending||e.mark?.pending){
  clearSense()
  return
 }
 // Reuse a verified hit only if the next ply is actually part of this saved line.
 const saved=view==='review'&&(!branch||pos<=branch.shared)?report():null
 const next=saved?.marks[pos+1],u=g.moves[pos]
 const confirmed=u&&next?.kind==='brilliant'&&next.verification?.compensated&&next.verification.acceptUci?.length?
  {uci:u,mark:next,replies:saved.evals[pos+1]?.lines?.[0]?.uci||[]}:null
 const {threads,hash,ms}=opts
 const elo=saved?.opts?.elo??opts.elo
 const evaluationData={fen:cur().fen,cp:e.cp,mate:e.mate,lines:e.lines.slice(0,3),depth:e.depth}
 const id=JSON.stringify([key(),evaluationData,elo,ms,confirmed])
 if(senseView?.id===id)return
 clearSense()
 const s=senseView={id,request:crypto.randomUUID(),turn:color(cur()),open:false,revealed:false}
 if(senseCache.has(id)){s.hit=senseCache.get(id);return}
 // A verified played sacrifice or a recorded mating move is already known to match.
 const playedMate=e.lines[0].mate*(s.turn==='w'?1:-1)>0&&e.lines[0].uci[0]===u
 s.screening=view==='review'&&!branch&&!confirmed&&!playedMate
 const args={...lineArgs(),request:s.request,evaluation:evaluationData,confirmed,players:predictionPlayers(),opts:{elo,threads,ms,hash}}
 s.timer=setTimeout(async()=>{
  if(s!==senseView)return
  s.running=true
  s.wait=setTimeout(()=>{if(s===senseView){s.busy=true;paintSense()}},550)
  try{
   const result=await api('tactics',args)
   if(s!==senseView||result.cancelled||result.fen!==cur().fen)return
   s.hit=result.hit
   senseCache.set(id,s.hit)
   if(senseCache.size>180)senseCache.delete(senseCache.keys().next().value)
  }catch(err){
   if(s===senseView)s.error=err.message
  }finally{
   clearTimeout(s.wait)
   s.running=s.busy=false
   if(s===senseView){
    const refresh=s.screening
    s.screening=false
    if(refresh)render(true)
    else paintSense()
   }
  }
 },s.screening||confirmed||e.mate!=null?0:95)
}
function senseSlot(){
 return '<div id="senseSlot" role="status" aria-live="polite"></div>'
}
function paintSense(){
 const slot=$('#senseSlot')
 if(!slot)return
 const s=senseView,hit=s?.hit
 if(!hit){
  slot.innerHTML=s?.error?btn('senseRetry','战术检测中断 · 点击重试','retry','senseWait',s.error):
   s?.busy?'<div class="senseWait"><i></i>正在核验战术机会…</div>':''
  return
 }
 const brilliant=hit.kind==='brilliant',who=planColor(s.turn)
 const label=brilliant?'有 !! 机会':hit.kind==='mate'?'有强制将杀':'有强制战术'
 const hidden=awaitingReveal()
 const text=missedTactic()&&s.revealed?who+' · '+hit.lines[0].moves[0].san:who+label
 const action=hidden?'揭示':'看解析'
 slot.innerHTML=btn(hidden?'senseReveal':'senseOpen',`<i class="senseSign">${brilliant?'!!':icon('zap',true)}</i><b>战术嗅觉</b><span>${esc(text)}</span><small>${action}</small>${icon(hidden?'eye':'next')}`,'',
  'senseAlert '+hit.kind+(hidden?' concealed':''),'战术嗅觉 · '+text+'，'+action+(hidden?'推荐着法 · →':'战术组合'))
}
function senseArrow(){
 const s=senseView
 if(!s?.open||!s.hit||!opts.bestArrow||selected)return ''
 const m=s.hit.lines[0].moves[0]
 return arrow(m.uci,'战术首着 '+m.san,{shade:s.hit.kind==='brilliant'?'#0d978f':'#cf7219'})
}
function senseDetails(){
 const s=senseView,h=s.hit,first=h.lines[0].moves[0],who=planColor(s.turn)
 const available=!branch&&view==='review'&&g.frames[pos+1]
 const same=available?.uci===first.uci
 const actual=available?`<p class="senseActual">${same?'实战中走出了这步棋。':'实战走了 '+esc(available.san)+'，可试走 '+esc(first.san)+' 比较两条变化。'}</p>`:''
 const lines=h.lines.map((line,i)=>{
  const rows=line.moves.map((move,j)=>{
   const note=move.note?`<small>${esc(move.note)}</small>`:''
   return btn('senseStep:'+i+':'+j,`<span>${esc(move.number)}</span><b>${esc(move.san)}</b>${note}`,'',
      'senseMove '+(j%2?'defence':'attack'),'推演至 '+move.number+move.san)
  }).join('')
  return `<section class="senseLine"><div class="between"><h3>${esc(line.label)}</h3>${btn('senseLine:'+i,'试走这条线','play','soft small')}</div><div class="senseSteps">${rows}</div></section>`
 }).join('')
 return `<div class="between senseHeader"><h2 class="group">${icon('zap')}战术嗅觉</h2>
  ${btn('senseClose',branch?'返回变化':'返回复盘','prev','alt small')}</div>
  <div class="scroll senseBody ${h.kind}">
   <div class="group senseMeta">${side(s.turn)}<b>${who}行棋</b><small>在 ${esc(label(path(),pos))} 之后</small></div>
   <article class="senseIntro"><div class="group"><strong>${esc(first.number+first.san)}</strong>
    ${h.kind==='brilliant'?badge('brilliant'):''}<h3>${esc(h.title)}</h3></div>
    <p>${esc(h.why)}</p>${actual}</article>
   ${lines}
  </div>
  <div class="bottom senseFooter"><small>Stockfish 19 · 深度 ${h.depth}</small><small>点击着法可推演到该步</small></div>`
}
async function senseAction(action,index,step){
 const s=senseView
 if(!s)return
 if(action==='senseRetry'){clearSense();render(true);return}
 if(!s.hit)return
 if(action==='senseReveal'){revealTactic();return}
 if(awaitingReveal())return
 if(action==='senseOpen'||action==='senseClose'){
  s.open=action==='senseOpen'
  selected=''
  render()
  return
 }
 const moves=s.hit.lines[index]?.moves
 if(!s.open||!moves||!cur().legal.includes(moves[0].uci)||submitting)return
 const goal=action==='senseStep'?Number(step):0
 if(!moves[goal])return
 await variation(pos,moves.map(m=>m.uci),branch?.back??pos,goal)
}
