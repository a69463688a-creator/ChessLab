"""Local tactical opportunities for the player to move, independent of the recorded continuation."""
import chess

import coach
import human


def continuation(board, moves, label):
    """Rebuild SAN and annotations on the exact history, including moves starting with Black."""
    b = board.copy()
    rows = []
    for u in moves[:13]:
        if b.outcome():
            break
        m = b.parse_uci(u)
        if not m:
            raise ValueError("战术线路含无效着法。")
        san = b.san(m)
        number = str(b.fullmove_number) + ("." if b.turn else "...")
        note = ""
        if b.is_capture(m):
            piece = chess.PAWN if b.is_en_passant(m) else b.piece_type_at(m.to_square)
            note = "吃" + coach.PIECE[piece]
        if m.promotion:
            note += "升" + coach.PIECE[m.promotion]
        b.push(m)
        if b.is_checkmate():
            note = "将死"
        elif b.is_stalemate():
            note = "逼和"
        elif b.is_check():
            note = (note + " · " if note else "") + ("双将" if len(b.checkers()) > 1 else "将军")
        rows.append(dict(uci=u, san=san, number=number, note=note))
    return dict(label=label, moves=rows)


def brilliant(board, u, mark, replies, depth):
    proof = mark.get("verification") or {}
    if mark.get("kind") != "brilliant" or not proof.get("compensated") or not proof.get("acceptUci"):
        return None
    accept = [u] + proof["acceptUci"]
    lines = []
    if replies and replies[0] != accept[1]:
        lines.append(continuation(board, [u]+replies, "最佳应对"))
    lines.append(continuation(board, accept, "接受弃子" if lines else "最佳应对 · 接受弃子"))
    side,other = ("白方","黑方") if board.turn else ("黑方","白方")
    why = (f"若{other}用 {proof['accept']} 吃掉 {proof['offer']}，{side}仍有充分补偿。"
           + proof["sacrificeNote"])
    return dict(kind="brilliant", title="弃子妙手", why=why, lines=lines,
                depth=proof.get("depthBefore", depth), cp=proof["afterCp"], mate=None)


def mate(board, ev):
    top = ev["lines"][0]
    distance = (top.get("mate") or 0) * (1 if board.turn else -1)
    if distance <= 0:
        return None
    line = continuation(board, top["uci"][:2*distance-1], "将杀主线")
    last = line["moves"][-1]
    complete = last["san"].endswith("#")
    if distance == 1 and not complete:
        return None
    if distance == 1:
        why = "走出这步后，对方的王没有合法应对。"
    elif complete:
        why = f"即使对方按引擎主线防守，也会被 {last['san']} 将死。"
    else:
        why = "引擎已算出强制将杀。下方列出主线的前几手，可以继续试走。"
    return dict(kind="mate", title=f"{distance} 步强制将杀", why=why,
                lines=[line], depth=ev["depth"], cp=top["cp"], mate=top["mate"])


def _recapture(b, m):
    return (b.move_stack and b.peek().to_square == m.to_square and b.is_capture(m)
            and coach._previous_capture(b))


def _pressures(b, m, after):
    """Concrete forcing features, based on the moved piece and newly opened lines."""
    side = b.turn
    origin = chess.square_name(m.to_square)
    piece = coach.PIECE[after.piece_type_at(m.to_square)]
    hits = []
    for sq in after.attacks(m.to_square):
        p = after.piece_at(sq)
        if not p or p.color == side or p.piece_type == chess.KING:
            continue
        if coach.VALUE[p.piece_type] > coach.VALUE[after.piece_type_at(m.to_square)] or (
                p.piece_type != chess.PAWN and not after.is_attacked_by(not side, sq)):
            hits.append((coach.VALUE[p.piece_type], chess.square_name(sq)+" 的"+coach.PIECE[p.piece_type]))
    targets = [s for _,s in sorted(hits,reverse=True)]
    if m.promotion:
        return "升变战术", f"兵在 {origin} 升变为{piece}。"
    if len(after.checkers()) > 1:
        return "双将", "两个棋子同时将军，对方只能移动王。"
    if after.is_check() and m.to_square not in after.checkers():
        return "闪将", f"{piece}走到 {origin}，让另一枚棋子将军。"
    if after.is_check() and after.piece_type_at(m.to_square) in (chess.BISHOP,chess.ROOK,chess.QUEEN):
        king=after.king(after.turn)
        behind=after.occupied_co[after.turn] & ~(after.pawns | after.kings)
        for sq in chess.scan_forward(behind):
            if chess.between(m.to_square,sq) & after.occupied == chess.BB_SQUARES[king]:
                return "串击", (f"{origin} 的{piece}将军，对方的王挡在 {chess.square_name(sq)} 的"
                              f"{coach.PIECE[after.piece_type_at(sq)]}前面。王一旦离开，这枚棋子就会暴露。")
    if after.is_check() and targets:
        return "将军抽子", f"{origin} 的{piece}在将军的同时攻击 {targets[0]}。"
    if len(targets) >= 2:
        return "双重攻击", f"{origin} 的{piece}同时攻击 "+" 和 ".join(targets[:2])+"。"
    if after.is_check():
        return "将军得子", "先将军，迫使对方应将。"
    for sq in after.attacks(m.to_square):
        if (after.color_at(sq) == after.turn and after.is_pinned(after.turn,sq)
                and not b.is_pinned(after.turn,sq)):
            return "牵制得子", f"{chess.square_name(sq)} 的{coach.PIECE[after.piece_type_at(sq)]}被牵制在王前。"
    if targets:
        return "攻子战术", f"{origin} 的{piece}攻击 {targets[0]}。"
    return "", ""


def _payoff(b, pv):
    """Only credit gains that survive the opponent's answer, never a transient capture."""
    start = coach._balance(b, b.turn)
    test = b.copy()
    checks = 0
    best = None
    for i,u in enumerate(pv[:10]):
        if test.outcome():
            break
        m = test.parse_uci(u)
        if not m:
            return None
        test.push(m)
        if i % 2:
            continue
        checks += int(test.is_check())
        if test.outcome():
            break
        gain = coach._balance(test,b.turn) - start
        if gain < 2 or i+1 >= len(pv):
            continue
        reply = test.copy()
        reply.push_uci(pv[i+1])
        gain = min(gain,coach._balance(reply,b.turn)-start)
        # Reject a win that leaves an immediate profitable capture on the board.
        if gain < 2 or (reply.outcome() and reply.outcome().winner != b.turn):
            continue
        loose = max((coach.exchange(test,sq) for sq in {x.to_square for x in test.generate_legal_captures()}), default=0)
        gain = min(gain, coach._balance(test,b.turn)-start-loose)
        if gain >= 2 and (best is None or gain > best[0]):
            best = (gain, i+1, checks)
    return best


def combination(b,ev):
    """Screen the top line for a forcing move and a concrete, stable tactical outcome."""
    lines = ev["lines"]
    if len(lines)<2 or not lines[0].get("uci"):
        return None
    top,second = lines[:2]
    sign = 1 if b.turn else -1
    cp, gap = sign*top["cp"], sign*(top["cp"]-second["cp"])
    if top.get("mate") is not None or cp < -90:
        return None
    pv = top["uci"]
    m = b.parse_uci(pv[0])
    if b.is_castling(m) or len(pv)<2:
        return None
    after = b.copy()
    after.push(m)
    if after.outcome():
        return None
    title,why = _pressures(b,m,after)
    if abs(cp)<=30 and gap>=180 and after.is_check():
        test=b.copy()
        for i,u in enumerate(pv):
            test.push_uci(u)
            if i%2==0 and not test.is_check():
                break
            if i>=4 and test.is_repetition(2):
                return dict(kind="forcing",title="连续将军求和",why="主线通过连续将军重复局面，其他候选明显不利。",
                            lines=[continuation(b,pv[:i+1],"连续将军")],cp=top["cp"],mate=None,depth=ev["depth"])
    payoff = _payoff(b,pv)
    if not payoff:
        return None
    gain, length, checks = payoff
    # No routine recaptures, isolated checks, or distant material swings in quiet lines.
    if length == 1 and (_recapture(b,m) or not (after.is_check() or m.promotion)):
        return None
    if not title:
        if gap < 120 or length<3:
            return None
        if "一步杀威胁" in coach.threats(b,m,after,""):
            title,why = "制造杀棋威胁","这步威胁下一手将死，对方需要先解杀。"
        elif b.is_capture(m) and checks:
            title,why = "连续吃子与将军","先吃子，再利用将军争取子力优势。"
        elif coach.sacrifice(b,m,after):
            title,why = "战术弃子","先让出子力，随后争取更大的收益。"
        else:
            return None
    if gap < 100 and not (length<=5 and (after.is_check() or title=="双重攻击") and gain>=3):
        return None
    if length>5 and checks<2:
        return None
    if title=="攻子战术" and not checks and length>3:
        return None
    if length==1 and title=="将军得子":
        why="吃子的同时将军，对方无法立即收回足够子力。"
    line = continuation(b,pv[:length],"得子主线")
    end=line["moves"][-1]
    why += f"按引擎主线走到 {end['number']}{end['san']}，相对当前局面净得约 {gain} 兵的子力。"
    return dict(kind="forcing",title=title,why=why,lines=[line],cp=top["cp"],mate=None,depth=ev["depth"])


def candidates(b,ev,elo):
    """Screen the full local MultiPV, including alternatives not played in the game."""
    lines=ev["lines"]
    sign=1 if b.turn else -1
    if len(lines)<2 or coach.expected(sign*lines[1]["cp"],elo)>=.88:
        return
    for l in lines[:3]:
        m=b.parse_uci(l["uci"][0])
        if not m or b.is_castling(m) or _recapture(b,m):
            continue
        chance=coach.expected(sign*l["cp"],elo)
        if chance<.36 or coach.expected(sign*lines[0]["cp"],elo)-chance>.04:
            continue
        after=b.copy()
        after.push(m)
        if not after.outcome() and coach.sacrifice(b,m,after):
            yield m


def scan(board, args, opts, engine, stopped):
    """Keep quiet positions cheap. Only plausible sacrifices or concrete tactics start a search."""
    ev = args.get("evaluation") or {}
    if not board.move_stack or board.outcome() or not ev.get("lines"):
        return None
    if ev.get("fen") != board.fen():
        raise ValueError("战术评估与当前局面不符。")
    known=args.get("confirmed")
    if known:
        result=brilliant(board,known["uci"],known["mark"],known["replies"],ev["depth"])
        if result:
            return result
    result=mate(board,ev)
    if result:
        return result
    elo=opts["elo"]
    offers=list(candidates(board,ev,elo))
    if not offers and not combination(board,ev):
        return None
    if stopped():
        raise InterruptedError()
    sf=engine()
    ms=1500 if offers else max(450,min(opts["ms"],1000))
    pre=dict(coach.evaluate(sf,board,ms,stopped),searchMs=ms)
    result=mate(board,pre)
    if result:
        return result
    deeper=list(candidates(board,pre,elo))
    if deeper and ms<1500:
        pre=dict(coach.evaluate(sf,board,1500,stopped),searchMs=1500)
        deeper=list(candidates(board,pre,elo))
    for m in deeper:
        if stopped():
            raise InterruptedError()
        mark,_,post=coach.confirm(sf,board,m,pre,None,elo,None,human.context(args.get("players",{}),elo),stopped)
        result=brilliant(board,m.uci(),mark,post["lines"][0]["uci"] if post["lines"] else [],pre["depth"])
        if result:
            return result
    result=mate(board,pre) or combination(board,pre)
    if not result or result["kind"]=="mate":
        return result
    # Independent search for the defender. Do not mistake a cooperative line for a win.
    first=pre["lines"][0]["uci"][0]
    after=board.copy()
    after.push_uci(first)
    reply=coach.evaluate(sf,after,max(350,ms//2),stopped)
    if not reply["lines"]:
        return None
    if reply["mate"] is not None:
        # The deeper reply search can discover a mate that the root search missed.
        sign=1 if board.turn else -1
        if reply["mate"]*sign<=0:
            return None
        forcing=dict(reply["lines"][0],mate=reply["mate"]+sign,uci=[first]+reply["lines"][0]["uci"])
        return mate(board,dict(depth=reply["depth"],lines=[forcing]))
    line=dict(pre["lines"][0],uci=[first]+reply["lines"][0]["uci"],cp=reply["cp"])
    return combination(board,dict(pre,lines=[line,*pre["lines"][1:]]))
