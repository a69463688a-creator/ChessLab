"use strict";
// A plan belongs to one precise history, independent of board orientation or saved review.
let positionView=null
const positionCache=new Map()
const planTabs={plans:'战略计划',routes:'子力调动',facts:'局面特征',opponent:'对手意图'}
const planCategories={attack:'攻王',centre:'中心突破',wing:'侧翼行动',improve:'改善子力位置',trade:'兑子',target:'攻击弱点',pawns:'推兵',defend:'防守',scheme:'长期计划',route:'调子路线',engine:'引擎线路',prevent:'预防',piece:'关键子力'}
const planStatus={now:'可立即走',prepare:'先准备','not-now':'暂缓',later:'对手计划',line:'引擎线路'}
const planColor=c=>c==='w'?'白方':'黑方'
// Kibitz emits stable identifiers. Translate only the displayed text.
const planHints={
 ActivateEntombedPiece:'解放受困的棋子',ActivateKingInEndgame:'残局中积极出王',
 AdvanceCentralMajority:'推进中心多数兵',AdvanceQueensideMajority:'推进后翼多数兵',
 AlternateTargets:'交替攻击两个弱点',AttackWhereYouAreStronger:'在子力占优的一翼进攻',
 BlockadeBlackPasser:'封锁黑方通路兵',BlockadeThenPressure:'先封锁，再施压',
 BlockadeWhitePasser:'封锁白方通路兵',CastleIntoSafety:'通过易位保护王',
 ChooseBlockader:'选择合适的封锁子',ClaimTheCenter:'争夺中心',
 CompleteDevelopment:'完成出子',CreatePassedPawn:'制造通路兵',
 DoubleOnOpenFile:'在开放线上叠车',HuntBishopPair:'争取双象优势',
 KeepBestPiece:'保留最活跃的棋子',KeepPieceEntombed:'继续限制对方受困的棋子',
 KeepPositionClosed:'保持局面封闭',ManeuverBishopToSupportPoint:'将象调到支撑点',
 ManeuverKnightToOutpost:'将马调往前哨格',ManeuverRookToOpenFile:'将车调到开放线',
 MinorityAttack:'发动少数兵进攻',OpenLinesTowardWeakKing:'打开通往对方王区的线路',
 OpenPositionBeforeOpponentCompletes:'趁对手尚未完成出子时打开局面',
 OpenPositionForBishops:'为双象打开斜线',OutsidePasserDecoy:'用远方通路兵引开对方的王',
 OverprotectStrongPoint:'加强对关键据点的保护',PressureBackwardPawn:'向落后兵施压',
 PressureDoubledPawn:'攻击叠兵',QueenAheadOfHerArmy:'避免过早出后',
 RestrictKnight:'限制对方马的活动',RookBehindPasser:'把车放在通路兵身后',
 RookToSeventh:'用车侵入对方次底线',SamePieceWandering:'避免反复移动同一棋子',
 TakeOpposition:'争取对王优势',TargetWeakPawn:'攻击弱兵',
 TradeOffAttacker:'兑掉进攻子力',TradeOrActivateBadBishop:'兑掉或激活坏象',
 TradeSquareDefender:'兑掉关键格的防守子',UndermineDefender:'削弱防守子力',
 UprootBlockader:'赶走封锁子',UseSpaceAvoidExchanges:'利用空间优势，避免兑子',
 WingPawnStormClosedCenter:'趁中心封闭，在侧翼发动兵潮'
}
const planHint=s=>planHints[s]||'围绕目标格调动子力'
const squareName=s=>/^[a-h][1-8]$/.test(s)
const pathMark=(sqs,tone='idea')=>({arrows:sqs.slice(1).map((to,i)=>({from:sqs[i],to,tone,dashed:i>0})),squares:[{sq:sqs.at(-1),tone}]})
const onBoard=arr=>({squares:arr.filter(squareName).map(sq=>({sq}))})
function positionButton(blocked){
 const done=!!cur().end
 return btn('planToggle','<span>局面分析</span>','position','planButton'+(positionView?' on':''),
  done?'对局已结束':blocked?'练习时暂时隐藏分析':positionView?'关闭局面分析':'局面分析',blocked||done)
}
function closePosition(){
 const p=positionView
 positionView=null
 if(p?.pending)api('cancelPosition',{request:p.request}).catch(()=>{})
}
function positionAction(a,v){
 const p=positionView
 if(a==='planToggle'){
  if(p){closePosition();render();return}
  return openPosition()
 }
 if(!p)return
 if(a==='planReload'){closePosition();return openPosition(true)}
 if(a==='planLine'){
  const line=p.playback[Number(v)]
  if(line&&cur().legal.includes(line[0]))return variation(pos,line,branch?.back??pos)
  return
 }
 if(a==='planTab'&&planTabs[v]){p.tab=v;p.item=0;p.step=-1}
 if(a==='planItem'){p.item=Number(v);p.step=-1}
 if(a==='planStep')p.step=p.step===Number(v)?-1:Number(v)
 if(a==='planShow')p.show=!p.show
 if(a==='planFact')p.fact=p.fact===Number(v)?-1:Number(v)
 drawBoard()
 paintPosition(a==='planTab'||a==='planItem')
}
function pieceAt(map,sq){
 const names={n:'马',b:'象',r:'车',p:'兵',q:'后',k:'王'}
 return names[map[sq]?.toLowerCase()]||'棋子'
}
function routeCards(record,owner,map){
 const schemes=[],routes=[]
 for(const s of record.schemes||[]){
  if(s.favors!==owner)continue
  const steps=[]
  let keyUci
  for(const a of s.steps){
   const sqs=a.squares||[]
   if(a.kind==='clear'){
    const path=a.agent?[a.agent,...a.via||[]]:[]
    const defenders=sqs.map(s=>s+' 的'+pieceAt(map,s)).join('、')
    const u=path.length>1?path[0]+path[1]:a.agent&&sqs[0]?a.agent+sqs[0]:null
    if(!steps.length&&u)keyUci=u
    const marks=path.length>1?pathMark(path):u?pathMark([a.agent,sqs[0]],'danger'):onBoard(path)
    marks.squares.push(...sqs.map(sq=>({sq,tone:'danger'})))
    const text=path.length>1?`先用${pieceAt(map,path[0])}向 ${defenders}施压（${path.join(' → ')}）。`:`先向 ${defenders}施压。`
    steps.push({text,marks})
   }else if(a.kind==='maneuver'){
    if(!steps.length)keyUci=sqs[0]+sqs[1]
    steps.push({text:`${steps.some(st=>st.route)?'备选路线 · ':''}${pieceAt(map,sqs[0])} · ${sqs.join(' → ')}`,marks:pathMark(sqs),route:true})
   }else if(a.kind==='exploit'){
    const target=sqs.find(sq=>map[sq]?.toLowerCase()==='p'&&sq!==s.target)
    const text=target&&a.hint==='PressureBackwardPawn'?`向 ${target} 的落后兵施压。`:planHint(a.hint)+(target?' · '+target:'')
    steps.push({text,marks:onBoard(sqs)})
   }
  }
  if(!steps.length)continue
  const marks={arrows:[],squares:[{sq:s.target}]}
  let usedRoute=false
  for(const step of steps){
   if(step.route&&usedRoute)continue
   if(step.route)usedRoute=true
   marks.arrows.push(...step.marks.arrows||[])
   marks.squares.push(...step.marks.squares||[])
  }
  schemes.push({category:'scheme',title:'争夺 '+s.target+' 格',origin:'Kibitz',keyUci,steps,marks})
 }
 for(const r of record.routes||[]){
  if(r.favors!==owner)continue
  const path=[r.from,...r.via||[],r.to]
  const marks=pathMark(path)
  const guards=r.blocked_by||[]
  marks.squares.push(...guards.map(sq=>({sq,tone:'danger'})))
  const why={
   permanent_hole:`在 ${r.to} 建立前哨。对方的兵无法再赶走占据这里的棋子。`,
   support_point:`把象调到 ${r.to}，以此为支撑点。`,
   open_file:`把车调到 ${r.to}，占据开放线。`
  }[r.reason]||`把${pieceAt(map,r.from)}调到 ${r.to}。`
  routes.push({category:'route',title:pieceAt(map,r.from)+' · '+path.join(' → '),origin:'Kibitz',
   why,risk:guards.length?'行动前先留意 '+guards.join('、')+' 上的防守子。':'',
   steps:[],keyUci:path[0]+path[1],marks})
 }
 const aims=[]
 for(const a of record.plans||[]){
  if(a.favors!==owner||record.schemes?.some(s=>s.favors===owner&&s.target===a.target))continue
  const [title,...support]=a.hints.map(planHint)
  if(!title)continue
  aims.push({category:'scheme',title:title+(a.target?' · '+a.target:''),origin:'Kibitz',
   why:support.join(' · '),marks:onBoard(a.squares||[]),steps:[]})
 }
 return {schemes,routes,aims}
}
function assemblePosition(p){
 const {record,lines,mate}=p.analysis
 const turn=p.turn,other=turn==='w'?'b':'w',best=lines[0]
 const map=pieceMap(cur())
 const ours=routeCards(record,turn==='w'?'white':'black',map)
 const theirs=routeCards(record,turn==='w'?'black':'white',map)
 const own=p.read?.sides[turn],opp=p.read?.sides[other]
 const mainCard={title:mate!=null?planColor(mate>0?'w':'b')+'有强制将杀':cur().check?'先应将':'推荐变化',
  category:cur().check?'defend':'engine',origin:'Stockfish 19',keyUci:best.uci[0],marks:pathMark([best.uci[0].slice(0,2),best.uci[0].slice(2,4)]),steps:[]}
 const tactical=!!cur().check||mate!=null||cur().legal.length===1||p.chess960||!window.ChessPlans
 const plans=[...ours.schemes,...own?.plans||[],...ours.aims]
 const routes=[...ours.routes,...(own?.plans||[]).filter(x=>x.category==='improve'&&!ours.routes.some(r=>r.keyUci&&r.keyUci===x.keyUci))]
 const opponent=[...theirs.schemes,...opp?.plans||[],...theirs.aims,...theirs.routes]
 if(!plans.length)plans.push(mainCard)
 const suggestions=record.suggestions||[]
 for(const s of suggestions){
  if(plans.concat(routes).some(a=>a.keyUci===s.uci))continue
  const sqs=[s.uci.slice(0,2),s.uci.slice(2,4)]
  routes.push({title:s.san+' · '+pieceAt(map,sqs[0])+' '+sqs.join(' → '),origin:'Kibitz',category:s.prevents?'prevent':'piece',
   why:(s.prevents?'阻止对手':'')+s.helps.map(planHint).join(' · '),keyUci:s.uci,steps:[],marks:pathMark(sqs)})
 }
 // Distinguish a real alternating engine line from a schematic piece route.
 for(const line of lines){
  const u=line.uci[0],from=u.slice(0,2),to=u.slice(2,4)
  if(routes.some(r=>r.keyUci===u))continue
  if(map[from]?.toLowerCase()==='p'&&routes.length)continue
  routes.push({category:'engine',title:pieceAt(map,from)+' · '+from+' → '+to,keyUci:u,
   origin:'Stockfish 19',marks:pathMark([from,to]),steps:[]})
 }
 if(!plans.some(a=>a.keyUci===best.uci[0]||a.engine?.follows==='main'))plans.push(mainCard)
 p.lists={plans,routes,opponent}
 p.facts=[]
 if(p.read){
  for(const t of p.read.types)p.facts.push({title:t.name,why:t.meaning,marks:t.marks,group:'局面类型'})
  for(const c of [turn,other])for(const field of ['likes','dislikes'])for(const f of p.read.sides[c][field])
   p.facts.push({title:f.title,why:f.text,marks:f.marks,group:planColor(c)+(field==='likes'?'优势':'弱点'),bad:field==='dislikes'})
 }
 p.choices=new Map()
 // A long-term idea can be actively misleading when a forcing line takes priority.
 if(tactical){
  const options=[mainCard]
  if(mate==null)for(const l of lines.slice(1)){
   const u=l.uci[0]
   options.push({...mainCard,title:l.first,keyUci:u,marks:pathMark([u.slice(0,2),u.slice(2,4)])})
  }
  p.lists={plans:options}
  for(const card of options){
   const line=lines.find(l=>l.uci[0]===card.keyUci)
   card.keySan=line.first
   p.checks.set(card.keyUci,{verdict:'line',line,cost:(best.cp-line.cp)*(turn==='w'?1:-1)})
  }
  return
 }
 for(const card of [...plans,...routes]){
  const u=card.keyUci
  if(!u||!cur().legal.includes(u))continue
  card.keySan=lines.find(l=>l.uci[0]===u)?.first||ChessPlans.firstMove(p.fen,u)
  if(card.keySan&&!p.choices.has(u))p.choices.set(u,card)
 }
}
async function openPosition(force=false){
 if(training||retry||cur().end||submitting)return
 stopAuto();selected=''
 const id=key(),cacheKey=JSON.stringify([id,opts.ms,opts.threads,opts.hash])
 const saved=positionCache.get(cacheKey)
 const p=positionView={key:id,request:crypto.randomUUID(),turn:color(cur()),fen:cur().fen,tab:'plans',item:0,step:-1,fact:-1,
  chess960:!!base().chess960,pending:true,checks:new Map(),show:true,playback:[]}
 if(saved&&!force){Object.assign(p,saved);p.pending=false;render();return}
 const args={...lineArgs(),request:p.request,opts:{ms:opts.ms,threads:opts.threads,hash:opts.hash}}
 render()
 try{
  const result=await api('position',args)
  if(p!==positionView)return
  if(result.cancelled||result.fen!==p.fen)throw Error('分析已中断，请重试。')
  p.analysis=result
  if(!args.chess960){
   try{p.read=ChessPlans.read(p.fen,result.lines)}
   catch(err){console.warn(err);p.warning='兵形模块无法识别此局面。'}
  }else p.warning='Chess960 仅展示引擎线路。'
  assemblePosition(p)
  const main=result.lines[0]
  const known=new Map(result.lines.map(l=>[l.uci[0],l]))
  const extra=[...p.choices.keys()].filter(u=>!known.has(u)).slice(0,10)
  const apply=async(u,line)=>{
   const card=p.choices.get(u)
   if(!card||!line)return
   const verdict=await ChessPlans.check(p.fen,{...card,side:p.turn},main,line)
   p.checks.set(u,{...verdict,line})
  }
  for(const [u,line] of known)await apply(u,line)
  if(p!==positionView)return
  if(!drag)drawBoard()
  paintPosition()
  if(extra.length){
   const tested=await api('probe',{...args,candidates:extra})
   if(p!==positionView)return
   if(tested.cancelled)throw Error('首着验证已中断。')
   for(const u of extra)await apply(u,tested.lines[u])
  }
  if(p!==positionView)return
  if(!p.warning&&!result.record.error){
   positionCache.set(cacheKey,{analysis:p.analysis,read:p.read,lists:p.lists,facts:p.facts,choices:p.choices,checks:p.checks})
   if(positionCache.size>18)positionCache.delete(positionCache.keys().next().value)
  }
 }catch(e){if(p===positionView)p.error=e.message}
 finally{
  if(p===positionView){
   p.pending=false
   if(!drag)drawBoard()
   paintPosition()
  }
 }
}

function positionOverlay(){
 const p=positionView
 if(!p||!p.lists||selected)return ''
 const card=p.lists[p.tab]?.[p.item]
 const marks=p.tab==='facts'?p.facts[p.fact]?.marks:card?.steps?.[p.step]?.marks||card?.marks
 if(!marks)return ''
 // Hiding the schematic overlay restores the normal engine arrows.
 if(!p.show||!opts.bestArrow)return ''
 let shapes=''
 const tone=t=>t==='danger'||t==='bad'?'#db5345':p.tab==='opponent'?'#dc7a27':'#006d56'
 const marked=new Set()
 for(const band of marks.bands||[]){
  if(!Number.isInteger(band.index)||band.index<0||band.index>7)continue
  const [x,y]=center('abcdefgh'[band.index]+(band.index+1))
  const file=band.kind==='file'
  shapes+=`<rect x="${file?x-50:0}" y="${file?0:y-50}" width="${file?100:800}" height="${file?800:100}" fill="${tone(band.tone)}" fill-opacity=".22"/>`
 }
 for(const link of marks.links||[]){
  if(!squareName(link.from)||!squareName(link.to))continue
  const [x,y]=center(link.from),[u,v]=center(link.to)
  shapes+=`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${tone(link.tone)}" stroke-width="6" stroke-dasharray="10 12"/>`
 }
 for(const m of [...marks.squares||[],...marks.icons||[],...marks.badges||[]]){
  if(!squareName(m.sq)||marked.has(m.sq))continue
  marked.add(m.sq)
  const [x,y]=center(m.sq)
  shapes+=`<rect x="${x-44}" y="${y-44}" width="88" height="88" fill="none" rx="12" stroke="${tone(m.tone)}" stroke-width="7" />`
 }
 for(const a of (marks.arrows||[]).filter(a=>a.from!==a.to&&squareName(a.from)&&squareName(a.to)).slice(0,3)){
  const [x,y]=center(a.from),[u,v]=center(a.to)
  const d=Math.hypot(u-x,v-y),angle=Math.atan2(v-y,u-x)*180/Math.PI
  shapes+=`<g transform="translate(${x} ${y}) rotate(${angle})" fill="${tone(a.tone)}"><path d="M15 0H${d-36}" stroke="${tone(a.tone)}" stroke-width="11" stroke-linecap="round" ${a.dashed?'stroke-dasharray="12 16"':''}/><path d="M${d-5} 0l-35-20v40Z"/></g>`
 }
 return shapes?`<svg class="arrow strategicArrow" viewBox="0 0 800 800" aria-label="计划示意，非连续着法">${shapes}</svg>`:''
}
function positionLine(p,line,refuted=false){
 if(!line)return ''
 const i=p.playback.push(line.uci)-1
 const preview=line.san.split(' ').slice(0,8).join(' ').replace(/ \d+\.+$/,'')
 return btn('planLine:'+i,`<span>${refuted?'查看反驳':'试走 '+esc(line.first)}</span><small>${esc(preview)}</small>${icon('next')}`,'','plLine',line.san)
}
function positionDetails(p,card){
 const rival=p.tab==='opponent'
 const u=card.keyUci,check=!rival&&p.checks.get(u)
 const status=rival?'对手计划':check?planStatus[check.verdict]:card.keySan&&p.pending?'核验中…':card.keySan?'未核验':u?'需准备':'战略方向'
 const direct=check?.line
 const label=card.engine?.follows==='main'?'主线呼应':card.engine?.follows==='other'?'候选线呼应':''
 const cost=check?.cost
 const gap=direct&&(u===p.analysis.lines[0].uci[0]?'引擎首选':direct.mate!=null||Math.abs(cost)>=2000?'将杀变化':
  cost<0?'单独搜索评分更高':'与首选相差 '+(cost/100).toFixed(2)+' 兵')
 const steps=(card.steps||[]).map((s,i)=>btn('planStep:'+i,`<i>${i+1}</i><span>${esc(s.text)}</span>`,'','plStep'+(i===p.step?' on':''))).join('')
 const fallback=!rival&&!direct&&card.engine?.line?.pv?.length?p.analysis.lines.find(l=>l.uci[0]===card.engine.line.pv[0]):null
 const origin=card.origin==='Kibitz'?'调子分析':card.origin||'局面研判'
 return `<article class="plCard"><div class="between"><span class="plKind" title="${esc(card.origin||'whatsthisposition')}">${planCategories[card.category]||'战略方向'} · ${esc(origin)}</span>
 <span class="plTag ${check?.verdict||''}">${status}</span></div>
 <h3>${esc(card.title)}</h3>
 ${card.why?`<p>${esc(card.why)}</p>`:''}
 ${steps?`<div class="plSteps">${steps}</div>`:''}
 ${card.risk?`<p class="plRisk"><b>注意</b>　${esc(card.risk)}</p>`:''}
 ${direct?`<div class="plCheck"><div class="between"><b>首着核验　${esc(direct.first)}　${score(direct)}</b><small>${gap}</small></div>${positionLine(p,direct,check.verdict==='not-now')}</div>`:''}
 ${fallback?`<div class="plCheck"><small>${label} · ${esc(card.engine.note)}</small>${positionLine(p,fallback)}</div>`:''}
 </article>`
}
function positionBody(p){
 if(!p.lists)return ''
 if(p.tab==='facts'){
  let last=''
  return p.facts.map((f,i)=>{
   const group=f.group===last?'':`<h4>${f.group}</h4>`
   last=f.group
   return group+btn('planFact:'+i,`<b>${esc(f.title)}</b><span>${esc(f.why)}</span>`,'','plPoint'+(p.fact===i?' on':'')+(f.bad?' weak':''))
  }).join('')||'<div class="empty">此局面暂无结构特征。</div>'
 }
 const list=p.lists[p.tab]
 const card=list[p.item]
 if(!card)return '<div class="empty">当前没有可识别的计划。</div>'
 const rival=p.tab==='opponent'
 const answer=p.lists.opponent?.[0]
 const primary=p.analysis.lines[0]
 const warning=p.analysis.mate!=null?'存在强制将杀，先看引擎线路。':cur().check?'王正在被将军，必须先应将。':cur().legal.length===1?'只有一手合法着法。':''
 return `${warning?`<div class="plAlert">${warning}</div>`:''}
 ${rival?`<div class="plAlert">轮到${planColor(p.turn)}，以下是对手可能的意图。</div>`:''}
 ${positionDetails(p,card)}
 ${p.tab==='plans'&&answer?btn('planTab:opponent',`<span>对手意图</span><b>${esc(answer.title)}</b>${icon('next')}`,'','plCounter'):''}
 ${list.length>1?'<h4>其他方案</h4>':''}
 ${list.map((c,i)=>{
  if(i===p.item)return ''
  const checked=!rival&&p.checks.get(c.keyUci)
  const state=checked?planStatus[checked.verdict]:c.engine?.follows==='main'?'主线呼应':''
  return btn('planItem:'+i,`<span><b>${esc(c.title)}</b><small>${planCategories[c.category]||'战略方向'}${!rival&&c.keySan?' · '+esc(c.keySan):''}</small></span><small class="${checked?.verdict||''}">${state}</small>${icon('next')}`,'','plOther')
 }).join('')}
 ${!rival&&card.keyUci!==primary.uci[0]&&!(card.engine?.follows==='main'&&!p.checks.has(card.keyUci))?`<h4>Stockfish 首选 · ${score(primary)}</h4>${positionLine(p,primary)}`:''}`
}
function paintPosition(top=false){
 const p=positionView
 if(!p)return
 const y=top?0:$('#panel .plBody')?.scrollTop||0
 const a=p.analysis,turn=planColor(p.turn),warning=p.error||p.warning||a?.record?.error
 p.playback=[]
 const tags=(p.read?.types||[]).filter(t=>['phase','centre','structure'].includes(t.group)).slice(0,4)
 const msg=p.error?'分析中断':!a?'正在分析局面…':p.pending?'正在核验计划首着…':`深度 ${a.depth} · 白方视角 ${score(a)}`
 const tabs=Object.entries(planTabs).filter(([id])=>id==='facts'?p.facts?.length:p.lists?.[id])
 panel.innerHTML=`<div class="plHead"><div class="between">
 <h2 class="group">${icon('position')}局面分析</h2>
 <div class="group">${ib('planReload','retry','重新分析局面',p.pending)}${btn('planToggle',view==='study'?'返回研习':branch?'返回变化':'返回复盘','prev','alt small')}</div></div>
 <div class="between plMeta"><b class="group">${side(p.turn)}${turn}行棋</b><small role="status">${msg}</small></div>
 ${tags.length?`<div class="plTags">${tags.map(t=>`<span>${esc(t.name)}</span>`).join('')}</div>`:''}</div>
 ${warning?`<div class="plAlert">${esc(warning)}</div>`:''}
 ${p.lists?`<div class="tabs planTabs">${tabs.map(([id,n])=>btn('planTab:'+id,n,'',p.tab===id?'on':'')).join('')}</div><div class="scroll plBody">${positionBody(p)}</div>`:
 `<div class="empty">${icon('engine')}${p.pending?'Stockfish 19 正在比较候选着法':btn('planReload','重新分析','retry','alt')}</div>`}
 <div class="bottom plFoot"><small>计划示意仅供参考，核验限首着。</small>${btn('planShow',p.show&&opts.bestArrow?'隐藏示意':'显示示意','eye','small '+(p.show&&opts.bestArrow?'soft':'alt'),opts.bestArrow?'切换计划示意和引擎箭头':'请先在设置中开启棋盘箭头',!opts.bestArrow||!p.lists)}</div>`
 if($('.plBody'))$('.plBody').scrollTop=y
}
