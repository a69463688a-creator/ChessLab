// ChessLab adapter. The upstream TypeScript sources below are shipped unchanged.
import { buildCommentary } from "./whatsthisposition/src/lib/commentary";
import { planTiming } from "./whatsthisposition/src/lib/plans/timing";
import { Chess } from "chess.js";

function lineOf(l) {
  return { pv:l.uci, depth:l.depth, eval:l.mate == null ? {kind:"cp",cp:l.cp} :
    {kind:"mate",moves:Math.abs(l.mate),winner:l.cp>0?"w":"b"} };
}

export function read(fen, lines) {
  // The panel uses the individual cards, not the upstream English narrative.
  const {phase, types, sides}=buildCommentary(fen,{lines:lines.map(lineOf)});
  return {phase, types, sides};
}

export async function check(fen, plan, best, choice) {
  const line=lineOf(choice);
  const info=await planTiming(fen,{...plan,conditions:[]},lineOf(best),async()=>[line],line.depth,null);
  return { verdict:info.verdict, cost:info.cost };
}

export function firstMove(fen, uci) {
  if (!uci) return null;
  const move=new Chess(fen).moves({verbose:true}).find(m=>m.lan===uci);
  return move?.san;
}
