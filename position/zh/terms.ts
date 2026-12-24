// Shared vocabulary injected into localized commentary modules at build time.
const Z = {w:"白方",b:"黑方"}
const ZP = {p:"兵",n:"马",b:"象",r:"车",q:"后",k:"王"}
const wingCN = (w:string) => w==="kingside"?"王翼":w==="queenside"?"后翼":"中心"
function matCN(text:string,reverse=false){
  const term:Record<string,string>={
    "the exchange":"一车","a piece":"一个轻子","a pawn":"一兵","a bishop":"一象",
    "a knight":"一马","a rook":"一车","a queen":"一后","a minor piece":"一个轻子",
    "two":"两","three":"三","four":"四","five":"五","six":"六","seven":"七","eight":"八",
    "knights":"马","bishops":"象","pawns":"兵","rooks":"车","queens":"后","minor pieces":"个轻子","and":"和"
  }
  const zh=(s:string)=>s.replace(/the exchange|a (?:minor piece|pawn|bishop|knight|rook|queen|piece)|minor pieces|[a-z]+/g,v=>term[v]??v).replace(/, /g,"、").replace(/ /g,"")
  const [up,down]=text.replace(/ up$/,"").split(" for ")
  const a=zh(up)
  const b=[up.includes("the exchange")?"一个轻子":"",down?zh(down):""].filter(Boolean).join("和")
  if(!b)return (reverse?"少":"多")+a
  return reverse?`多${b}，少${a}`:`多${a}，少${b}`
}
