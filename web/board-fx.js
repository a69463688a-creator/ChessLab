'use strict';

// The board is drawn synchronously. Only real transitions schedule sound and motion.
const boardSound = (() => {
 const names = ['move', 'capture', 'brilliant', 'tricky', 'blunder']
 const files = new Map(names.map(name => [name, fetch('/sounds/'+name+'.wav')
  .then(r => { if (!r.ok) throw Error('Missing sound: '+name); return r.arrayBuffer() })
  .catch(() => null)]))
 const custom = new Map()
 function bytesOf(encoded){
  return Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)).buffer
 }
 function decode(name){
  const item=custom.get(name)
  if(item){
   if(!item.buffer)item.buffer=context.decodeAudioData(bytesOf(item.audio)).catch(()=>buffers.get(name))
   return item.buffer
  }
  return buffers.get(name)
 }
 async function load(){
  const saved=await api('sounds')
  for(const [name,file] of Object.entries(saved))custom.set(name,file)
 }
 async function replace(name,file){
  if(!file)return
  if(file.size>2000000)throw Error('请选用 2 MB 以内的音效。')
  unlock()
  const reader=new FileReader()
  const audio=await new Promise((resolve,reject)=>{
   reader.onload=()=>resolve(reader.result.split(',')[1])
   reader.onerror=()=>reject(Error('无法读取文件。'))
   reader.readAsDataURL(file)
  })
  let buffer
  try{buffer=await context.decodeAudioData(bytesOf(audio))}
  catch{throw Error('无法解码这段音效，请换用有效的 WAV 或 MP3 文件。')}
  if(!buffer.duration||buffer.duration>10)throw Error('请选用 10 秒以内的短音效。')
  const item={name:file.name,audio}
  await api('sound',{...item,id:name})
  hush()
  custom.set(name,{...item,buffer:Promise.resolve(buffer)})
 }
 async function restore(name){
  await api('sound',{id:name,reset:true})
  hush()
  custom.delete(name)
 }
 let context, buffers, current, generation = 0
 const enabled = () => opts.sound && opts.volume > 0
 function unlock(){
  if (!window.AudioContext) return
  if (!context) {
   context = new AudioContext({latencyHint:'interactive'})
   buffers = new Map(names.map(name => [name, files.get(name)
    .then(bytes => bytes && context.decodeAudioData(bytes))
    .catch(() => null)]))
  }
  if (context.state === 'suspended') context.resume().catch(()=>{})
 }
 function onGesture(){ if (enabled()) unlock() }
 document.addEventListener('pointerdown',onGesture,true)
 document.addEventListener('keydown',onGesture,true)
 function hush(){
  generation++
  if (!current) return
  const now=context.currentTime
  current.bus.gain.cancelScheduledValues(now)
  current.bus.gain.setTargetAtTime(0,now,.004)
  current.sources.forEach(s=>s.stop(now+.02))
  current=null
 }
 function play(cues,volume=opts.volume){
  hush()
  if (!cues.length || volume<=0 || document.hidden) return
  // The first real interaction unlocks the audio device. Never queue startup cues.
  if (!context) return
  const id=generation
  const bus=context.createGain()
  bus.gain.value=Math.pow(volume/100,1.35)
  bus.connect(context.destination)
  const group=current={bus,sources:new Set()}
  const start=context.currentTime
  for (const [name,ms,level=1,rate=1] of cues) {
   decode(name)?.then(buffer=>{
    if (generation!==id || !buffer || context.state==='closed') return
    const source=context.createBufferSource()
    const gain=context.createGain()
    source.buffer=buffer
    source.playbackRate.value=rate
    gain.gain.value=level
    source.connect(gain).connect(bus)
    group.sources.add(source)
    source.onended=()=>{group.sources.delete(source);source.disconnect();gain.disconnect()}
    source.start(Math.max(context.currentTime,start+ms/1000))
   })
  }
 }
 function notify(frame,kind,ms,reverse=false){
  if(!enabled())return hush()
  const cues=[]
  const at=Math.max(0,ms-21)
  const castle=frame?.san.startsWith('O-O')
  const capture=frame?.san.includes('x')
  const special=opts.markSound && ['brilliant','tricky','blunder'].includes(kind)
  if(!frame&&!special)return
  const opponent=frame?.fen.split(' ')[1]===(flipped?'b':'w')
  const move=opponent&&custom.has('opponent')?'opponent':'move'
  const unique=frame?.check&&custom.has('check')?'check':
   frame?.san.includes('=')&&custom.has('promotion')?'promotion':
   castle&&custom.has('castle')?'castle':''
  if (frame) {
   if (reverse) cues.push(custom.has('move')?['move',at]:['move',at,.52,.91])
   else if(unique)cues.push([unique,at])
   else if(custom.has(capture?'capture':move))cues.push([capture?'capture':move,at])
   else if(castle) cues.push(['move',Math.max(0,at-40),.72,1.07],['move',at+46,.8,.88])
   else cues.push([capture?'capture':'move',at,special ? .66 : 1,frame.check?1.12:1])
  }
  if (special) cues.push([kind,ms+(frame?36:0)])
  else if(frame && !reverse && !unique && frame.san.includes('=') && !custom.has('tricky')) cues.push(['tricky',ms+55,.68,1.08])
  play(cues)
 }
 return {notify,hush,load,replace,restore,filename:name=>custom.get(name)?.name,preview(name,volume){
  unlock()
  play(custom.has(name)||['move','capture'].includes(name)?[[name,0]]:[['move',0,.65],[name,82]],volume)
 }}
})()

const boardMotion = (() => {
 let previous=null, markup=null, overlay='', drop=null
 const cell=s=>board.querySelector('[data-sq="'+s+'"]')
 const speed=()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : opts.motion
 function target(frame,rotated960){
  if (!frame.uci) return ''
  if (rotated960 && frame.san.startsWith('O-O')) return (frame.san.startsWith('O-O-O')?'c':'g')+frame.uci[1]
  return frame.uci.slice(2,4)
 }
 function floating(square,piece){
  const img=document.createElement('img')
  img.src='/piece/'+piece
  img.alt=''
  img.className='fxGhost'
  img.setAttribute('aria-hidden','true')
  cell(square).append(img)
  return img
 }
 function slide(img,from,to,duration){
  if(!img || !duration || from===to)return
  const a=center(from), b=center(to)
  const unit=board.getBoundingClientRect().width/800
  const offset='translate3d('+((a[0]-b[0])*unit)+'px,'+((a[1]-b[1])*unit)+'px,0)'
  const moving=img.animate([
   {transform:offset,zIndex:5},
   {transform:'translate3d(0,0,0)',zIndex:5}
  ],{duration,easing:'cubic-bezier(.18,.67,.31,1)',fill:'backwards'})
  moving.id='chess-slide'
 }
 function fade(img,show,duration){
  if(!img)return
  const anim=img.animate([{opacity:show?0:1},{opacity:show?1:0}],
   {duration:duration*.48,delay:show?duration*.15:duration*.45,fill:'both',easing:'ease-out'})
  anim.id='chess-capture'
  anim.onfinish=()=>{if(!show)img.remove();else anim.cancel()}
 }
 function travel(before,after,is960,reverse,ms,dragged){
  const u=after.uci, src=u.slice(0,2), dst=target(after,is960)
  const old=pieceMap(before), map=pieceMap(after)
  const [from,to]=reverse?[dst,src]:[src,dst]
  const landing=cell(to).querySelector('.piece')
  const castle=after.san.startsWith('O-O')
  if(castle){
   const short=!after.san.startsWith('O-O-O')
   const rookFrom=is960?u.slice(2,4):(short?'h':'a')+src[1]
   const rookTo=(short?'f':'d')+src[1]
   const [a,b]=reverse?[rookTo,rookFrom]:[rookFrom,rookTo]
   slide(cell(b).querySelector('.piece'),a,b,ms)
  }
  if(!castle && after.san.includes('x')){
   // En passant removes the pawn beside the origin instead of the target square.
   const taken=old[dst]?dst:dst[0]+src[1]
   if(reverse)fade(cell(taken).querySelector('.piece'),true,ms)
   else if(old[taken])fade(floating(taken,old[taken]),false,ms)
  }
  if(dragged)return
  if(u.length===5 && landing){
   const pawn=floating(to,reverse?map[dst]:old[src])
   slide(pawn,from,to,ms)
   fade(pawn,false,ms)
   landing.animate([{opacity:0,transform:'scale(.72)'},{opacity:1,transform:'scale(1)'}],
     {duration:ms*.48,delay:ms*.63,fill:'backwards'})
  }else slide(landing,from,to,ms)
 }
 function reveal(frame,kind,delay,is960){
  if(!kind)return
  const sq=cell(target(frame,is960)), marker=sq?.querySelector('.badge')
  if(!marker)return
  const special=['brilliant','tricky','blunder','great'].includes(kind)
  marker.style.setProperty('--wait',delay+'ms')
  marker.classList.add('fxPop','fx-'+kind)
  if(!special)return
  sq.style.setProperty('--glow',tags[kind][2])
  sq.style.setProperty('--wait',delay+'ms')
  sq.classList.add('fxGlow')
  if(kind==='brilliant'||kind==='tricky'){
   const count=kind==='brilliant'?10:6
   for(let n=0;n<count;n++){
    const spark=document.createElement('i')
    spark.style.setProperty('--angle',(n*360/count+10)+'deg')
    spark.style.setProperty('--reach',(n%2===0?'1.66em':'1.24em'))
    spark.setAttribute('aria-hidden','true')
    marker.append(spark)
    spark.onanimationend=()=>spark.remove()
   }
  }
 }
 function paint(html,f,kind,arrows=''){
  const last=previous
  const parent=path()[pos-1]
  const game=base().id||base()
  const is960=!!base().chess960
  previous={game,view,frame:f,parent,pos,kind,show:opts.marks,review:!training&&!retry,flipped}
  // Engine polling, button hovers and evaluation changes must leave ongoing motion alone.
  if (markup!==html){
   board.innerHTML=html+arrows
   markup=html
   overlay=arrows
  }else if(overlay!==arrows){
   // Late tactical checks change arrows without restarting a slide or badge animation.
   board.querySelectorAll(':scope > .arrow').forEach(el=>el.remove())
   board.insertAdjacentHTML('beforeend',arrows)
   overlay=arrows
  }
  if(document.hidden)return
  if(!last || last.game!==game || last.view!==view){
   if(kind){
    if(speed())reveal(f,kind,0,is960)
    boardSound.notify(null,kind,0)
   }
   return
  }
  const stayed=last.pos===pos && last.frame.fen===f.fen
  if(stayed){
   if(!last.kind && kind && last.show && last.review && last.flipped===flipped && !drag){
    if(speed())reveal(f,kind,0,is960)
    boardSound.notify(null,kind,0)
   }
   return
  }
  const reverse=last.pos===pos+1 && last.parent?.fen===f.fen
  const before=reverse?f:parent
  const after=reverse?last.frame:f
  if(!before||!after.uci){boardSound.hush();return}
  const dragged=drop===after.uci && !reverse
  const ms=speed()
  const duration=dragged?Math.min(85,ms):ms
  if(duration){
   travel(before,after,is960,reverse,duration,dragged)
   reveal(f,kind,dragged?5:duration*.82,is960)
  }
  boardSound.notify(after,kind,dragged?0:duration,reverse)
 }
 return {paint,target,dragMove(u){drop=u},reset(){
  previous=null;markup=null;drop=null;boardSound.hush()
 }}
})()
