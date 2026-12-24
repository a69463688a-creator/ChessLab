// Apply the Chinese templates only when building the local browser bundle.
// Keep upstream source untouched. Reject drift instead of patching unrelated lines.
const fs=require('node:fs')
const path=require('node:path')
const crypto=require('node:crypto')
const versions={kinds:'cc39c018db1be033',plans:'e69d95a362095d9a',points:'5281f16bc52c4fec',structures:'ec26f1a3743a5120'}
const read=p=>fs.readFileSync(p,'utf8').replace(/\r\n/g,'\n')
function localize(file){
 const name=path.basename(file,'.ts'),source=read(file)
 if(crypto.createHash('sha256').update(source).digest('hex').slice(0,16)!==versions[name])
  throw new Error('Review Chinese templates for '+file)
 const lines=source.split('\n')
 const used=new Set()
 for(const row of read(path.join(__dirname,name+'.txt')).split('\n')){
  if(!row||row.startsWith('#'))continue
  const [,mode,n,s]=row.match(/^([=@]?)(\d+) (.+)$/)||[]
  const orig=lines[n-1]
  if(!orig||used.has(n))throw new Error(name+' invalid template '+row)
  used.add(n)
  if(mode==='=') lines[n-1]=s // A conditional expression or multiple text values.
  else if(mode==='@'){
   const [label,meaning]=s.split('|')
   if(!meaning||!orig.includes('meaning: "'))throw new Error(row)
   lines[n-1]=orig.replace(/name: "[^"]+", meaning: "[^"]+"/,'name: "' +label+'", meaning: "' +meaning+'"')
  }else{
   // A single quoted label or interpolated template, leaving marks and logic intact.
   const q=orig.includes('`')?'`':'"'
   const a=orig.indexOf(q),b=orig.lastIndexOf(q)
   if(a<0||a===b)throw new Error(row)
   lines[n-1]=orig.slice(0,a+1)+s+orig.slice(b)
  }
 }
 return read(path.join(__dirname,'terms.ts'))+'\n'+lines.join('\n')
}
module.exports={name:'chesslab-zh',setup(build){
 build.onLoad({filter:/[\\/]commentary[\\/](kinds|plans|points|structures)\.ts$/},args=>({
   contents:localize(args.path),loader:'ts',resolveDir:path.dirname(args.path)
 }))
}}
