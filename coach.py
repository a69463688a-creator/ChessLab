"""Chess rules, offline opening lookup and engine-backed game review."""
import gzip
import io
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
from urllib.parse import urlsplit, unquote
import uuid
from contextlib import contextmanager
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import human

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
ENGINE = ROOT / "engine/stockfish/stockfish-windows-x86-64-universal.exe"
with gzip.open(ROOT / "book/index.gz", "rt", encoding="utf-8") as f:
    BOOK, NAMES, TREE = json.load(f)

OPENING_VERSION = 3


def _name_key(text):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD",text.casefold()))


URL_NAMES = {}
for _id in sorted(NAMES.values(),key=lambda i:len(BOOK[i]["moves"])):
    URL_NAMES.setdefault(_name_key(BOOK[_id]["name"]),[]).append(_id)


def source_opening(headers):
    """Resolve a Chess.com PGN opening link locally, never fetch a PGN-supplied URL."""
    url=headers.get("ECOUrl","")
    if not url:
        return None
    try:
        link=urlsplit(url)
    except ValueError:
        return None
    if link.hostname not in ("chess.com","www.chess.com") or "/openings/" not in link.path:
        return None
    slug=unquote(link.path.rstrip("/").split("/")[-1])
    # Trailing SAN in the address refines the page position, not its English title.
    key=_name_key(re.split(r"(?:-\d+\.|\.\.\.)",slug,1)[0])
    code=headers.get("ECO","")
    if key=="undefined":
        info=dict(id=None,name="Undefined",cn="",eco="A00")
    elif key in URL_NAMES:
        choices=URL_NAMES[key]
        info=opening(next((i for i in choices if BOOK[i]["eco"]==code),choices[0]))
    else:
        return None
    if re.fullmatch(r"[A-E]\d{2}",code):
        info["eco"]=code
    return dict(info,source="Chess.com")

LABELS = dict(brilliant="绝妙", great="妙着", tricky="刁钻", best="最佳", excellent="优秀",
              good="好棋", book="定式", inaccuracy="不精准", mistake="失误", miss="错失机会", blunder="严重失误")
NAGS = dict(brilliant=3, great=1, tricky=5, inaccuracy=6, mistake=2, blunder=4)
VALUE = [0, 1, 3, 3, 5, 9, 100]
PIECE = " 兵马象车后王"


def opening(idx):
    if idx is None:
        return None
    r = BOOK[idx]
    return dict(id=idx, eco=r["eco"], name=r["name"], cn=r["cn"])


def position(board, move="", san=""):
    outcome = board.outcome()
    epd = board.epd()
    return dict(fen=board.fen(), uci=move, san=san,
                legal=[] if outcome else [m.uci() for m in board.legal_moves],
                check=chess.square_name(board.king(board.turn)) if board.is_check() else "",
                end=outcome.result() if outcome else "", opening=None if board.chess960 else opening(NAMES.get(epd)))


def game_board(game):
    return chess.Board(game["root"], chess960=bool(game.get("chess960")))


def identify(game, frames=None):
    if game.get("chess960"):
        return None
    named=source_opening(game.get("headers",{}))
    if named:
        return named
    if frames is not None:
        return next((p["opening"] for p in reversed(frames) if p["opening"]),None)
    board=game_board(game)
    for u in game["moves"]:
        board.push_uci(u)
    while True:
        idx=NAMES.get(board.epd())
        if idx is not None or not board.move_stack:
            return opening(idx)
        board.pop()


def replay(game, frames=True):
    b = game_board(game)
    if not b.is_valid() or b.fullmove_number > 100000 or b.halfmove_clock > 100000:
        raise ValueError("局面不合法，请检查 FEN。")
    moves = game["moves"]
    if not isinstance(moves, list) or len(moves) > 1200:
        raise ValueError("单局最多支持 1200 个半回合。")
    result = [position(b)] if frames else []
    for u in moves:
        m = b.parse_uci(u)
        if not m or b.is_game_over():
            raise ValueError("有非法着法或对局已经结束。")
        san = b.san(m) if frames else ""
        b.push(m)
        if frames:
            result.append(position(b, u, san))
    return result if frames else b


def branches(b):
    if b.chess960:
        return []
    opts = TREE.get(b.epd(), {})
    rows=[]
    for u,(_,n) in sorted(opts.items(),key=lambda z:-z[1][1]):
        m=b.parse_uci(u)
        san=b.san(m)
        b.push(m)
        idx=NAMES.get(b.epd())
        b.pop()
        rows.append(dict(uci=u,san=san,count=n,line=opening(idx)))
    return rows


def new_game(root, moves, **kw):
    game = dict(id=uuid.uuid4().hex, root=root, moves=moves, white="白方", black="黑方",
                wr="", br="", date="", result="*", event="自由分析", report=None)
    game.update(kw)
    frames = replay(game)
    game["opening"] = identify(game,frames)
    if game["result"] == "*" and frames[-1]["end"]:
        game["result"] = frames[-1]["end"]
    return game


def parse_games(text, *, bulk=False):
    text = text.strip("\ufeff \t\r\n")
    if not bulk and len(text) > 6_000_000:
        raise ValueError("单次导入请控制在 6 MB 内。")
    if re.match(r"^[prnbqkPRNBQK1-8/]+ [wb] ", text):
        b = chess.Board(text)
        return [new_game(b.fen(), [], event="FEN 局面")]
    src = io.StringIO(text)
    games = []
    while (g := chess.pgn.read_game(src)) is not None:
        if not bulk and len(games) >= 200:
            raise ValueError("单次最多导入 200 局，请拆分文件。")
        if g.errors:
            raise ValueError(f"第 {len(games)+1} 局有非法着法，{str(g.errors[0])[:120]}")
        b = g.board()
        if type(b) is not chess.Board:
            raise ValueError("仅支持标准国际象棋、指定起始局面与 Chess960。")
        moves = [m.uci() for m in g.mainline_moves()]
        if not moves and "FEN" not in g.headers:
            raise ValueError("没有识别到着法。请粘贴标准 PGN 棋谱或 FEN 局面。")
        def field(key, fallback=""):
            val = g.headers.get(key, "").strip()[:120]
            return val if val and val not in ("?", "????.??.??") else fallback
        headers={k:g.headers[k][:500] for k in ("ECO","Opening","Variation","ECOUrl","Variant","UTCTime","TimeControl","TimeClass") if k in g.headers}
        games.append(new_game(b.fen(), moves, chess960=b.chess960, headers=headers,white=field("White","白方"), black=field("Black","黑方"),
                              wr=field("WhiteElo"), br=field("BlackElo"), event=field("Event","导入棋谱"),
                              date=field("Date"), result=field("Result","*")))
    if not games:
        raise ValueError("请提供 PGN 或 FEN。")
    return games


def export_game(game):
    b = game_board(game)
    pg = chess.pgn.Game()
    pg.setup(b)
    for tag, key in (("White","white"), ("Black","black"), ("WhiteElo","wr"), ("BlackElo","br"),
                     ("Date","date"), ("Event","event"), ("Result","result")):
        if game[key]:
            pg.headers[tag] = game[key].replace('"', "'").replace("\\", "/")
    if game["opening"]:
        write_opening(pg,game)
    node, report = pg, game["report"]
    for i, u in enumerate(game["moves"], 1):
        m = b.parse_uci(u)
        node = node.add_variation(m)
        if report and i < len(report["marks"]):
            tag = report["marks"][i]
            kind = tag["kind"]
            if kind in NAGS:
                node.nags.add(NAGS[kind])
            ev = report["evals"][i]
            best = report["evals"][i-1]["lines"][0]["first"]
            node.comment = f'{LABELS[kind]} ({kind}) · {tag["why"]} Stockfish 19 推荐 {best}'
            score = chess.engine.Mate(ev["mate"]) if ev["mate"] is not None else chess.engine.Cp(ev["cp"])
            if not b.gives_check(m) or ev["lines"]:
                node.set_eval(chess.engine.PovScore(score, chess.WHITE), ev["depth"])
        b.push(m)
    return pg.accept(chess.pgn.StringExporter(columns=None, variations=False, comments=True))


def write_opening(pg,game):
    info=game.get("opening")
    if not info:
        return
    pg.headers["ECO"]=info["eco"]
    pg.headers["Opening"]=info["name"]
    pg.headers.pop("Variation",None)
    if info.get("source")=="Chess.com":
        pg.headers["ECOUrl"]=game["headers"]["ECOUrl"].replace('"',"'").replace("\\","/")


def settings(raw):
    def bound(k, default, lo, hi):
        return max(lo, min(int(raw.get(k, default)), hi))
    return dict(ms=bound("ms", 300, 80, 30000), elo=bound("elo", 1500, 400, 3000),
                threads=bound("threads", 4, 1, min(64, os.cpu_count() or 1)), hash=bound("hash", 256, 16, 2048))


@contextmanager
def engine(opts):
    sf = chess.engine.SimpleEngine.popen_uci(str(ENGINE), cwd=str(ENGINE.parent),
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        if sf.id["name"] != "Stockfish 19":
            raise RuntimeError("本地引擎版本不匹配。")
        sf.configure({"Threads": opts["threads"], "Hash": opts["hash"]})
        yield sf
    finally:
        try:
            sf.quit()
        except (chess.engine.EngineTerminatedError, TimeoutError):
            pass
        finally:
            sf.close()


def evaluate(sf, b, ms, cancelled=lambda: False, *, root_move=None):
    end = b.outcome()
    if end:
        cp = 0 if end.winner is None else (10000 if end.winner else -10000)
        return dict(cp=cp, mate=0 if cp else None, depth=0, lines=[])
    restricted = [root_move] if root_move is not None else None
    with sf.analysis(b, chess.engine.Limit(time=ms/1000), multipv=1 if restricted else 3,
                     root_moves=restricted) as analysis:
        for info in analysis:
            if cancelled():
                analysis.stop()
                analysis.wait()
                raise InterruptedError()
        raw = analysis.multipv
    lines = []
    for r in raw:
        pv = r.get("pv", [])[:12]
        if not pv or "score" not in r:
            continue
        score = r["score"].white()
        lines.append(dict(cp=score.score(mate_score=10000), mate=score.mate(), first=b.san(pv[0]),
                          uci=[m.uci() for m in pv], san=b.variation_san(pv), depth=r.get("depth",0)))
    if not lines:
        raise RuntimeError("引擎没有返回候选着法，请增加计算时间。")
    top = lines[0]
    return dict(cp=top["cp"], mate=top["mate"], depth=top["depth"], lines=lines)


def expected(cp, elo):
    # Local, rating-adjusted logistic approximation to expected game points.
    scale = 165 - 0.042 * (elo - 1500)
    return 1 / (1 + math.exp(-cp / scale))


def exchange(b, sq, depth=0):
    """Net material available by legal captures on one square, with the option to stop."""
    target = b.piece_type_at(sq)
    if not target or depth >= 8:
        return 0
    best = 0
    for m in list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[sq])):
        bonus = VALUE[m.promotion]-1 if m.promotion else 0
        b.push(m)
        gain = VALUE[target]+bonus-exchange(b, sq, depth+1)
        b.pop()
        best = max(best, gain)
    return best


def offers(b, m, after):
    """Yield new negative exchanges, ignoring pre-existing hanging material."""
    taken = 1 if b.is_en_passant(m) else VALUE[b.piece_type_at(m.to_square) or 0]
    # A pre-existing loose piece does not by itself constitute a new sacrifice.
    offered = {c.to_square for c in after.generate_legal_captures()}
    for sq in sorted(offered, key=lambda s: (-VALUE[after.piece_type_at(s) or 0],s)):
        piece = after.piece_type_at(sq)
        if not piece or piece in (chess.PAWN, chess.KING) or m.promotion:
            continue
        deficit = exchange(after, sq) - taken
        if deficit < (1 if piece in (chess.KNIGHT, chess.BISHOP) else 2):
            continue
        if sq != m.to_square:
            old = b.copy(stack=False)
            old.push(chess.Move.null())
            if exchange(old, sq) >= deficit:
                continue
        yield sq, deficit, f"{chess.square_name(sq)} 的{PIECE[piece]}"


def sacrifice(b, m, after):
    return next((name for _,_,name in offers(b,m,after)), "")


def threats(b, m, after, sac):
    """Describe tactical motifs made by the move (including a new mate-in-one threat)."""
    tags = set()
    if sac:
        tags.add("弃子")
    hits = []
    for sq in after.attacks(m.to_square):
        p = after.piece_at(sq)
        if p and p.color == after.turn and p.piece_type != chess.PAWN:
            if VALUE[p.piece_type] > VALUE[after.piece_type_at(m.to_square)] or not after.is_attacked_by(after.turn, sq):
                hits.append(sq)
    if len(hits) >= 2:
        tags.add("双重攻击")
    elif hits and not after.is_check():
        tags.add("攻子")
    if not after.is_check():
        virtual = after.copy(stack=False)
        virtual.push(chess.Move.null())
        for follow in list(virtual.legal_moves):
            if not virtual.gives_check(follow):
                continue
            virtual.push(follow)
            mate = virtual.is_checkmate()
            virtual.pop()
            if mate and (not b.is_legal(follow) or not _is_mate(b, follow)):
                tags.add("一步杀威胁")
                break
    return tags


def _is_mate(b, move):
    test = b.copy(stack=False)
    test.push(move)
    return test.is_checkmate()


def basic(loss):
    for threshold, kind in ((.02,"excellent"),(.05,"good"),(.10,"inaccuracy"),(.20,"mistake")):
        if loss < threshold:
            return kind
    return "blunder"


def classify(b, m, pre, post, elo, previous=None, *, proof=None):
    sign = 1 if b.turn else -1
    after = b.copy(stack=False)
    after.push(m)
    choices = pre["lines"]
    top = chess.Move.from_uci(choices[0]["uci"][0])
    matched = next((v for v in choices if v["uci"][0] == m.uci()), None)
    # Where possible compare two lines from the very same MultiPV search.
    before = expected(sign*pre["cp"], elo)
    played = expected(sign*(matched or post)["cp"], elo)
    loss = max(0., before-played)
    gap = before-expected(sign*choices[1]["cp"], elo) if len(choices)>1 else 0
    forced = b.legal_moves.count() == 1
    recapture = bool(b.move_stack and m.to_square == b.peek().to_square and b.is_capture(m)
                     and _previous_capture(b))
    def label(kind, reason):
        return dict(kind=kind, loss=round(loss,5), why=reason)
    if after.is_checkmate():
        return label("best", "将死！对方的王已没有合法应对。")
    if m.uci() in TREE.get(b.epd(), {}) and loss < .10:
        return label("book", "这步在开局库中有记录，可在开局研习里继续探索。")
    if forced:
        return label("best", "这是当前局面唯一的合法着法。")
    sac = sacrifice(b, m, after) if post["lines"] and loss < .10 and not recapture else ""
    if proof is not None:
        sac = proof.get("offer","")
    if loss < .02:
        if sac and played >= .40 and before-gap < .83 and (m == top or elo < 1800 or loss < .01) and (
                proof is None or proof.get("compensated")):
            return label("brilliant", f"主动让出 {sac}，弃子后仍有充分补偿。看看对方接受弃子后的变化。")
        if m == top and not recapture and gap >= .08 + elo/30000 and played > .20:
            return label("great", f"抓住关键着法！次选 {choices[1]['first']} 会少约 {gap*100:.0f}% 的预期得分。")
        if m == top:
            return label("best", "与引擎首选一致。" + ("这步给对方将军。" if after.is_check() else ""))
        return label("excellent", "与首选效果接近，预期得分损失不到 2%。")
    if previous and previous["loss"] >= .10 and before >= .72 and played < .61:
        return label("miss", f"对方刚留下机会，{choices[0]['first']} 能保持明显优势。")
    delta = sign * (chess.square_rank(m.to_square)-chess.square_rank(m.from_square))
    replies = post["lines"]
    if loss < .10 and len(replies)>1 and delta >= 0 and not recapture and not b.is_castling(m):
        diff = expected(sign*replies[1]["cp"], elo) - expected(sign*replies[0]["cp"], elo)
        # A narrow defence and a non-routine tactical motif approximate practical difficulty.
        if diff >= (.025 + elo/35000 if proof is None else .025) and (
                proof is None or proof.get("challenging")):
            tags = threats(b, m, after, sac)
            if tags:
                alt = b.copy(stack=False)
                alt.push(top)
                other = threats(b, top, alt, sacrifice(b, top, alt))
                novel = tags - other
                if elo >= 1800 or b.is_capture(m):
                    novel.discard("攻子")
                if novel:
                    motif = sorted(novel, key=lambda x: (-len(x), x))[0]
                    tactic = "攻击对方棋子" if motif=="攻子" else "利用"+motif
                    if proof is not None:
                        return label("tricky",f"{tactic}。若用 {proof['pitfall']} 代替 {replies[0]['first']}，对手的预期得分会下降约 {proof['penalty']*100:.0f} 个百分点。")
                    return label("tricky", f"{tactic}，给对手出了难题。若用 {replies[1]['first']} 代替 {replies[0]['first']}，对手的预期得分会下降约 {diff*100:.0f}%。")
    kind = basic(loss)
    if kind == "good":
        return label(kind, f"这步可行，{choices[0]['first']} 略好一些。")
    if post["mate"] is not None and post["cp"]*sign < 0 and pre["mate"] is None:
        return label(kind, "这步让对手有了强制将杀的路线。试试引擎首选。")
    reply = f" 对方可以走 {replies[0]['first']}。" if replies else ""
    return label(kind, f"预期得分下降约 {loss*100:.0f}%。{reply}")


def _previous_capture(b):
    last = b.pop()
    capture = b.is_capture(last)
    b.push(last)
    return capture


SPECIAL = ("brilliant","tricky")


def needs_check(b, m, pre, post, mark, elo):
    """Screen cheaply. The final labels always require a separate deep pass."""
    if mark["kind"] in SPECIAL:
        return True
    if mark["kind"] not in ("excellent","good","inaccuracy","best","great") or not post["lines"]:
        return False
    if b.legal_moves.count()<=1 or b.is_castling(m) or (
            b.move_stack and m.to_square==b.peek().to_square and b.is_capture(m) and _previous_capture(b)):
        return False
    after=b.copy(stack=False)
    after.push(m)
    sign=1 if b.turn else -1
    loss=mark["loss"]
    if loss<.035 and expected(sign*post["cp"],elo)>=.36 and sacrifice(b,m,after):
        if len(pre["lines"])>1 and expected(sign*pre["lines"][1]["cp"],elo)<.88:
            return True
    if not .02<=loss<.10 or len(post["lines"])<2 or sign*(m.to_square//8-m.from_square//8)<0:
        return False
    diff=expected(sign*post["lines"][1]["cp"],elo)-expected(sign*post["cp"],elo)
    if diff<.025:
        return False
    tags=threats(b,m,after,sacrifice(b,m,after))
    if elo>=1800 or b.is_capture(m):
        tags.discard("攻子")
    if not tags:
        return False
    top=b.parse_uci(pre["lines"][0]["uci"][0])
    alt=b.copy(stack=False)
    alt.push(top)
    return bool(tags-threats(b,top,alt,sacrifice(b,top,alt)))


def _balance(b, side):
    return sum((1 if p.color==side else -1)*VALUE[p.piece_type] for p in b.piece_map().values())


def _unavoidable(b,m,sq,deficit):
    """A piece already lost with no material-saving alternative is not a gift."""
    old_sq = m.from_square if m.to_square==sq else sq
    old = b.copy(stack=False)
    old.push(chess.Move.null())
    if exchange(old,old_sq) < deficit:
        return False
    for alt in list(b.legal_moves):
        if alt==m:
            continue
        # Any escape, defence or counter-capture that saves the material is sufficient.
        dest = alt.to_square if alt.from_square==old_sq else old_sq
        gain = 1 if b.is_en_passant(alt) else VALUE[b.piece_type_at(alt.to_square) or 0]
        nxt=b.copy(stack=False)
        nxt.push(alt)
        if exchange(nxt,dest)-gain < deficit and exchange(nxt,alt.to_square)-gain < deficit:
            return False
    return True


def _trace_offer(b,m,after,line):
    """Count real material from before the sacrifice, including captures elsewhere."""
    start=_balance(b,b.turn)
    test=after.copy(stack=False)
    trail=[]
    for u in line["uci"][:10]:
        test.push_uci(u)
        trail.append(_balance(test,b.turn)-start)
    # Only count a recovery that survives the following reply, when available.
    recovered=next((j+1 for j in range(1,len(trail),2)
                    if trail[j]>=0 and (j+1==len(trail) or trail[j+1]>=0)),None)
    return trail,recovered


def _offer_check(b,m,after,search_reply,proof,elo):
    side=1 if b.turn else -1
    for sq,deficit,name in offers(b,m,after):
        if _unavoidable(b,m,sq,deficit):
            proof["sacrificeNote"]="原有子力损失无法通过其他走法避免。"
            continue
        takes=[]
        for cap in list(after.generate_legal_captures(to_mask=chess.BB_SQUARES[sq])):
            test=after.copy(stack=False)
            test.push(cap)
            gain=_balance(b,b.turn)-_balance(test,b.turn)-exchange(test,sq)
            if gain>=deficit:
                takes.append(cap)
        if not takes:
            continue
        # Give priority to the most testing acceptance in the deep MultiPV result.
        take=min(takes,key=lambda a:proof["replyOrder"].get(a.uci(),100))
        line=search_reply(take.uci(),650)
        trail,back=_trace_offer(b,m,after,line)
        proof.update(accept=line["first"],acceptPv=line["san"],acceptUci=line["uci"],
                     acceptCp=line["cp"],acceptMate=line["mate"],deficit=deficit,material=trail,recovered=back)
        if back==2 and not (line["mate"] is not None and line["cp"]*side>0):
            proof["sacrificeNote"]="接受后下一手就能收回子力，按短暂交换处理。"
            continue
        compensation=expected(line["cp"]*side,elo)>=.40
        if line["mate"] is not None and line["cp"]*side>0:
            reason="接受弃子后存在强制将杀。"
        elif back:
            reason=f"接受后约 {back//2} 个回合可收回子力。"
        else:
            reason="接受后的计算线路中仍暂时少子。"
        if not compensation:
            reason+="引擎未确认足够补偿。"
        proof.update(offer=name,compensated=compensation,sacrificeNote=reason)
        return


def _difficulty(b,m,after,pre,post,elo,context,search_reply,proof):
    """Estimate human choices on both sides. Never count an unsearched defence as a mistake."""
    if b.chess960:
        proof["modelError"]="Chess960 暂无 Maia-2 预测。"
        return
    own=human.predict(b,context)
    replies=human.predict(after,context)
    if not own or not replies:
        proof["modelError"]="Maia-2 不可用，未确认 Tricky。"
        return
    first=post["lines"][0]["uci"][0]
    proof.update(mode=context["mode"],active=context["white" if b.turn else "black"],
                 opponent=context["black" if b.turn else "white"],moveP=round(own[m.uci()],6),
                 bestReply=post["lines"][0]["first"],replyP=round(replies[first],6))
    # Sum probability mass across ALL tested adequate replies, not just the best one.
    targets=list(proof["replyOrder"])
    for u in sorted(replies,key=replies.get,reverse=True):
        if len(targets)>=len(post["lines"])+2 or replies[u]<.03:
            break
        if u not in targets:
            targets.append(u)
    sign=1 if b.turn else -1
    baseline=expected(sign*post["cp"],elo)
    bad=good=0.
    trap=None
    for u in targets:
        line=search_reply(u,400)
        penalty=expected(sign*line["cp"],elo)-baseline
        if penalty<.025:
            good+=replies[u]
        else:
            bad+=replies[u]
            if trap is None or replies[u]>trap[0]:
                trap=(replies[u],line,penalty)
    proof.update(safeP=round(good,6),riskP=round(bad,6),unknownP=round(max(0.,1-bad-good),6))
    if trap:
        proof.update(pitfall=trap[1]["first"],penalty=round(trap[2],6))
    proof["challenging"]=bool(trap and own[m.uci()]<.30 and bad>=.35 and good<.60)


def confirm(sf,b,m,pre,post,elo,previous,context,cancelled=lambda:False,*,searched=False):
    """Confirm one candidate. A separate pair of searches avoids stale adjacent evaluations."""
    after=b.copy()
    after.push(m)
    if cancelled():
        raise InterruptedError()
    if not searched:
        if not pre or pre.get("searchMs",0)<1500:
            pre=dict(evaluate(sf,b,1500,cancelled),searchMs=1500)
        if not post or post.get("searchMs",0)<1500:
            post=dict(evaluate(sf,after,1500,cancelled),searchMs=1500)
    initial=classify(b,m,pre,post,elo,previous)
    proof=dict(budget=3000,depthBefore=pre["depth"],depthAfter=post["depth"],
               replyOrder={l["uci"][0]:i for i,l in enumerate(post["lines"])})
    checked={l["uci"][0]:l for l in post["lines"]}
    def search_reply(u,ms):
        if cancelled():
            raise InterruptedError()
        if u not in checked:
            line=evaluate(sf,after,ms,cancelled,root_move=after.parse_uci(u))["lines"][0]
            if line["uci"][0]!=u:
                raise ValueError("引擎核验线路与目标着法不符。")
            checked[u]=line
            proof["budget"]+=ms
        return checked[u]
    if not post["lines"]:
        proof["sacrificeNote"]="走后已经终局，对手不能再接受弃子。"
    if post["lines"] and initial["loss"]<.10 and not (b.move_stack and m.to_square==b.peek().to_square
                                    and b.is_capture(m) and _previous_capture(b)):
        _offer_check(b,m,after,search_reply,proof,elo)
        if proof.get("compensated") and expected((1 if b.turn else -1)*post["cp"],elo)<.40:
            proof.update(compensated=False,sacrificeNote="对手可以拒绝弃子，走后局面缺少足够补偿。")
    if .02<=initial["loss"]<.10 and len(post["lines"])>1:
        _difficulty(b,m,after,pre,post,elo,context,search_reply,proof)
    if cancelled():
        raise InterruptedError()
    mark=classify(b,m,pre,post,elo,previous,proof=proof)
    del proof["replyOrder"]
    proof.update(beforeCp=pre["cp"],afterCp=post["cp"],best=pre["lines"][0]["first"])
    mark["verification"]=proof
    if mark["kind"]=="brilliant":
        mark["why"]=f"主动让出 {proof['offer']}，{proof['accept']} 后有充分补偿。"+proof["sacrificeNote"]
    return mark,pre,post


def grade(sf,b,m,pre,post,opts,previous,context,cancelled=lambda:False,*,preview=False):
    elo=opts["elo"]
    mark=classify(b,m,pre,post,elo,previous)
    if not needs_check(b,m,pre,post,mark,elo):
        return mark,pre,post
    if preview:
        # No special badge or sound until the second pass has finished.
        return dict(pending=True,loss=mark["loss"],why="Stockfish 19 正在复核特殊着法…"),pre,post
    result=confirm(sf,b,m,pre,post,elo,previous,context,cancelled,searched=opts["ms"]>=1500)
    result[0]["verification"]["candidate"]=mark["kind"]
    if opts["ms"]>=1500:
        result[0]["verification"]["budget"]+=2*(opts["ms"]-1500)
    return result


def reconcile(sf,game,report,indices,cancelled=lambda:False):
    """Keep adjacent grades in sync when a deeper search changes a shared position."""
    opts=report["opts"]
    context=human.context(game,opts["elo"])
    marks,evals=report["marks"],report["evals"]
    pending=set(indices)
    while pending:
        if cancelled():
            raise InterruptedError()
        i=min(pending)
        pending.remove(i)
        if not 0<i<len(marks) or marks[i].get("verification"):
            continue
        b=replay(dict(game,moves=game["moves"][:i-1]),frames=False)
        m=b.parse_uci(game["moves"][i-1])
        mark,pre,post=grade(sf,b,m,evals[i-1],evals[i],opts,marks[i-1],context,cancelled)
        if pre is not evals[i-1]:
            pending.add(i-1)
        if post is not evals[i]:
            pending.add(i+1)
        if (mark["loss"]>=.10)!=(marks[i]["loss"]>=.10):
            pending.add(i+1)
        evals[i-1],evals[i],marks[i]=pre,post,mark


def review(game, raw, cancelled=lambda: False, *, worker=None):
    from contextlib import nullcontext
    opts = settings(raw)
    b = game_board(game)
    context = human.context(game,opts["elo"])
    with (nullcontext(worker) if worker is not None else engine(opts)) as sf:
        report = dict(opts=opts, evals=[evaluate(sf, b, opts["ms"], cancelled)], marks=[None],quality=2)
        yield report
        for u in game["moves"]:
            if cancelled():
                raise InterruptedError()
            m = b.parse_uci(u)
            b.push(m)
            ev = evaluate(sf, b, opts["ms"], cancelled)
            b.pop()
            mark,prior,ev = grade(sf,b,m,report["evals"][-1],ev,opts,report["marks"][-1],context,cancelled)
            changed=report["evals"][-1] is not prior
            report["evals"][-1]=prior
            b.push(m)
            report["evals"].append(ev)
            report["marks"].append(mark)
            if changed:
                reconcile(sf,game,report,[len(report["marks"])-2],cancelled)
            yield report
