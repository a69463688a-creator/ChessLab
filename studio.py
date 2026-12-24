"""Local-only desktop host for ChessLab. All persistent user data lives in data/."""
import argparse
import base64
import json
import logging
import os
import sqlite3
import subprocess
import threading
import time
import webbrowser
from collections import OrderedDict
from contextlib import closing, ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chess
import chess.svg
import coach
import human
import tactics
from coach import ROOT

DATA = ROOT / "data"
lock = threading.Lock()
job = None
last_use = time.monotonic()
SOUND_SLOTS = {"move", "opponent", "capture", "castle", "check", "promotion",
               "brilliant", "tricky", "blunder"}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def db():
    return closing(sqlite3.connect(DATA / "studio.db", timeout=10, isolation_level=None))


def init():
    DATA.mkdir(exist_ok=True)
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, meta TEXT, content TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS prefs (id TEXT PRIMARY KEY, content TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS sounds (id TEXT PRIMARY KEY, name TEXT, audio BLOB)")
        for sample in ("tricky", "demo"):
            if not c.execute("SELECT 1 FROM games WHERE id=?", (sample,)).fetchone():
                example=json.loads((ROOT / f"book/{sample}.json").read_text(encoding="utf-8"))
                example["opening"]=coach.identify(example)
                save(c,example)
        c.execute("BEGIN IMMEDIATE")
        for ident,meta in c.execute("SELECT id,meta FROM games").fetchall():
            info=json.loads(meta)
            if "marksBySide" not in info or info.get("openingVersion")!=coach.OPENING_VERSION:
                g=json.loads(c.execute("SELECT content FROM games WHERE id=?", (ident,)).fetchone()[0])
                g["opening"]=coach.identify(g)
                c.execute("UPDATE games SET meta=? WHERE id=?", (encode(metadata(g)),ident))
        c.commit()


def metadata(g):
    meta = {k:v for k,v in g.items() if k not in ("moves", "report", "root","headers","clocks")}
    headers=g.get("headers",{})
    sides={"white":{}, "black":{}}
    order=("white","black") if g["root"].split()[1]=="w" else ("black","white")
    if g.get("report"):
        for i,m in enumerate(g["report"]["marks"][1:],1):
            if m:
                sides[order[(i-1)%2]].setdefault(m["kind"],[]).append(i)
    meta.update(size=len(g["moves"]), done=bool(g["report"]), marksBySide=sides,openingVersion=coach.OPENING_VERSION,
                sourceEco=headers.get("ECO",""),sourceOpening=headers.get("Opening",""),
                utc=headers.get("UTCTime",""), variant=headers.get("Variant") or
                ("Chess960" if g.get("chess960") else "Standard" if g["root"]==chess.STARTING_FEN else "From Position"))
    return meta


def save(c, g):
    meta=metadata(g)
    c.execute("INSERT INTO games VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET meta=excluded.meta, content=excluded.content",
              (g["id"], encode(meta), encode(g)))


def get_game(ident):
    with db() as c:
        row = c.execute("SELECT content,meta FROM games WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("找不到这盘棋。")
    game=json.loads(row[0])
    info=json.loads(row[1])
    game["opening"]=info.get("opening") if info.get("openingVersion")==coach.OPENING_VERSION else coach.identify(game)
    return game


def unpack(g):
    return dict(**g, frames=coach.replay(g))


explorer_lock = threading.Lock()
explorer_cache = (None,{})


def personal_branches(board):
    """Count each completed standard game once per opening position, even after repetitions."""
    global explorer_cache
    if board.chess960 or board.outcome():
        return []
    with explorer_lock,db() as c:
        key=(DATA,tuple(c.execute("SELECT id FROM games WHERE id NOT IN ('demo','tricky') ORDER BY rowid")))
        if key!=explorer_cache[0]:
            index={}
            rows=c.execute("""SELECT json_extract(content,'$.moves'),json_extract(content,'$.result')
                FROM games WHERE id NOT IN ('demo','tricky') AND json_extract(content,'$.root')=?
                AND NOT coalesce(json_extract(content,'$.chess960'),0)""",(chess.STARTING_FEN,))
            for moves,result in rows:
                if result not in ("1-0","1/2-1/2","0-1"):
                    continue
                b=chess.Board()
                seen=set()
                for u in json.loads(moves)[:40]:
                    epd=b.epd()
                    if epd not in seen:
                        counts=index.setdefault(epd,{}).setdefault(u,[0,0,0])
                        counts[("1-0","1/2-1/2","0-1").index(result)]+=1
                        seen.add(epd)
                    b.push_uci(u)
            explorer_cache=key,index
        stats=explorer_cache[1].get(board.epd(),{})
    out=[]
    for u,counts in stats.items():
        m=board.parse_uci(u)
        san=board.san(m)
        board.push(m)
        line=coach.opening(coach.NAMES.get(board.epd()))
        board.pop()
        out.append(dict(uci=u,san=san,count=sum(counts),results=counts,line=line))
    return sorted(out,key=lambda r:-r["count"])


def work(task, g, opts):
    try:
        for report in coach.review(g, opts, task["stop"].is_set):
            task["data"] = encode(report)
        if not task["stop"].is_set():
            g["report"] = report
            with db() as c:
                save(c, g)
    except InterruptedError:
        pass
    except Exception as e:
        logging.exception("Review failed")
        task["error"] = str(e)[:240]
    finally:
        task["busy"] = False


def status(full=False):
    with lock:
        if not job:
            return {}
        return dict(id=job["id"], busy=job["busy"], error=job.get("error"),
                    cancelled=job["stop"].is_set(), report=json.loads(job["data"]) if full else None)


class LiveReview:
    """Reuse one local engine and recent searches across consecutive trial moves."""
    def __init__(self):
        self.lock = threading.Lock()
        self.stack = ExitStack()
        self.cache = OrderedDict()
        self.token = None
        self.sf = None
        self.used = 0

    def close(self, idle=0):
        with self.lock:
            if time.monotonic() - self.used >= idle:
                self.sf = None
                self.stack.close()
                self.cache.clear()

    def cancel(self, request=None):
        if request is None or (self.token and self.token[0] == request):
            self.token = None

    def analyse(self, args):
        board = coach.replay(args, frames=False)
        opts = coach.settings(args["opts"])
        config = (opts["threads"], opts["hash"])
        token = self.token = (args.get("request"), object())
        def cancelled():
            return self.token is not token

        def search():
            if cancelled():
                raise InterruptedError()
            # Repetition and draw rights depend on the entire history, not just the FEN.
            key = (board.chess960, args["root"], tuple(board.move_stack))
            cached = self.cache.get(key)
            if cached and cached[0] >= opts["ms"]:
                self.cache.move_to_end(key)
                return cached[1]
            result = coach.evaluate(self.sf, board, opts["ms"], cancelled)
            self.cache[key] = (opts["ms"], result)
            if len(self.cache) > 160:
                self.cache.popitem(last=False)
            return result

        with self.lock:
            if cancelled():
                return {}
            try:
                if self.sf is None or self.config != config:
                    self.stack.close()
                    self.sf = None
                    self.cache.clear()
                    self.sf = self.stack.enter_context(coach.engine(opts))
                    self.config = config
                if not args.get("grade") or not board.move_stack:
                    return search()
                move = board.pop()
                pre = search()
                board.push(move)
                post = search()
                board.pop()
                previous = {"loss":float(args.get("previousLoss") or 0)}
                context = human.context(args.get("players",{}),opts["elo"])
                mark,pre,post = coach.grade(self.sf,board,move,pre,post,opts,previous,
                                              context,cancelled,preview=args.get("preview") is True)
                return dict(post, mark=mark, bestBefore=pre["lines"][0])
            except InterruptedError:
                return {}
            except Exception:
                self.sf = None
                self.stack.close()
                raise
            finally:
                self.used = time.monotonic()


live = LiveReview()


class TacticalReview(LiveReview):
    """A low-priority search lane. Never cancel a move grade or a strategic probe."""
    def scan(self, args):
        token = self.token = (args["request"], object())
        def stopped():
            return self.token is not token

        board = coach.replay(args, frames=False)
        opts = coach.settings(args["opts"])
        opts.update(threads=min(2,opts["threads"]), hash=min(64,opts["hash"]))
        config = (opts["threads"], opts["hash"])

        def engine():
            if stopped():
                raise InterruptedError()
            if self.sf is None or self.config != config:
                self.stack.close()
                self.sf = None
                self.sf = self.stack.enter_context(coach.engine(opts))
                self.config = config
            return self.sf

        with self.lock:
            try:
                if stopped():
                    return {"cancelled":True}
                hit = tactics.scan(board,args,opts,engine,stopped)
                return dict(fen=board.fen(), hit=hit) if not stopped() else {"cancelled":True}
            except InterruptedError:
                return {"cancelled":True}
            except chess.engine.EngineError:
                self.sf = None
                self.stack.close()
                raise
            finally:
                self.used = time.monotonic()


radar = TacticalReview()


def strategic_features(board):
    """One local FEN in, one JSON record out. Keep the player's PGN and identity out of it."""
    program = ROOT / "engine" / "chesslab-plans.exe"
    try:
        result = subprocess.run([str(program), board.fen()], capture_output=True, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=6)
        record = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as err:
        logging.warning("Kibitz unavailable: %s", type(err).__name__)
        return {"error": "Kibitz 未能处理此局面，仍可查看兵形和引擎分析。"}
    legal = {board.san(m):m.uci() for m in board.legal_moves}
    record["suggestions"] = [dict(r,uci=legal[r["san"]]) for r in record["suggestions"] if r["san"] in legal]
    return record


class PlanReview(LiveReview):
    """A dedicated Stockfish search, independent of live grading and game review."""
    def examine(self, args, probe=False):
        board = coach.replay(args, frames=False)
        if board.outcome():
            raise ValueError("对局已经结束。")
        opts = coach.settings(args["opts"])
        opts.update(threads=min(4, opts["threads"]), hash=min(128, opts["hash"]))
        config = (opts["threads"], opts["hash"])
        ms = max(500, min(2000, opts["ms"]))
        identity = (args["request"], args["root"], tuple(board.move_stack), board.chess960)
        if not probe:
            self.token = (args["request"], identity)
        token = self.token
        def stopped():
            return not token or self.token is not token or token[1] != identity
        with self.lock:
            if stopped():
                return {"cancelled": True}
            try:
                if self.sf is None or self.config != config:
                    self.stack.close()
                    self.sf = None
                    self.sf = self.stack.enter_context(coach.engine(opts))
                    self.config = config
                if not probe:
                    record = strategic_features(board) if not board.chess960 else {}
                    main = coach.evaluate(self.sf, board, ms, stopped)
                    return dict(main, record=record, fen=board.fen())
                # Validate each requested first move on the exact position and history.
                legal = {m.uci():m for m in board.legal_moves}
                moves = args["candidates"]
                if not isinstance(moves,list) or len(moves)>10 or any(
                        not isinstance(u,str) or u not in legal for u in moves):
                    raise ValueError("计划首着无效。")
                lines = {}
                for u in dict.fromkeys(moves):
                    if stopped():
                        raise InterruptedError()
                    answer = coach.evaluate(self.sf, board, max(200,ms//2), stopped, root_move=legal[u])
                    line = answer["lines"][0]
                    if line["uci"][0] == u:
                        lines[u] = line
                return dict(lines=lines)
            except InterruptedError:
                return {"cancelled": True}
            except Exception:
                self.sf = None
                self.stack.close()
                raise
            finally:
                self.used = time.monotonic()


plans = PlanReview()


def api(action, args):
    global job
    ident = args.get("id", "")
    if action == "home":
        with db() as c:
            games = [json.loads(row[0]) for row in c.execute("SELECT meta FROM games ORDER BY rowid DESC")]
            prefs = dict((k, json.loads(v)) for k,v in c.execute("SELECT id,content FROM prefs"))
        return dict(games=games, prefs=prefs, job=status(), engine=coach.ENGINE.is_file(),
                    cores=os.cpu_count(), count=len(coach.BOOK))
    if action == "pref":
        if ident not in {"settings", "recent", "stars", "trained"}:
            raise ValueError("设置项无效。")
        with db() as c:
            c.execute("INSERT OR REPLACE INTO prefs VALUES(?,?)", (ident, encode(args["value"])))
        return {}
    if action == "game":
        return unpack(get_game(ident))
    if action == "sounds":
        with db() as c:
            return {slot:dict(name=name, audio=base64.b64encode(data).decode("ascii"))
                    for slot,name,data in c.execute("SELECT id,name,audio FROM sounds")}
    if action == "sound":
        if ident not in SOUND_SLOTS:
            raise ValueError("未知音效。")
        with db() as c:
            if args.get("reset") is True:
                c.execute("DELETE FROM sounds WHERE id=?", (ident,))
            else:
                audio = base64.b64decode(args["audio"], validate=True)
                if not 12 <= len(audio) <= 2_000_000 or not (
                    audio.startswith((b"RIFF", b"OggS", b"ID3", b"fLaC"))
                    or audio[:1] == b"\xff" and audio[1] & 0xe0 == 0xe0
                    or audio[4:8] == b"ftyp"
                ):
                    raise ValueError("请选择 2 MB 以内的音效文件。")
                c.execute("INSERT OR REPLACE INTO sounds VALUES(?,?,?)",
                          (ident, str(args["name"])[:140], audio))
        return {}
    if action == "export":
        return {"pgn":coach.export_game(get_game(ident))}
    if action in ("import","save"):
        games = coach.parse_games(args["text"]) if action=="import" else [coach.new_game(args["root"],args["moves"],chess960=bool(args.get("chess960")))]
        if action == "save" and args.get("perspective") in ("white","black"):
            games[0]["perspective"] = args["perspective"]
        with db() as c:
            c.execute("BEGIN")
            for g in reversed(games):
                save(c,g)
            c.commit()
        return {"id":games[0]["id"],"count":len(games)}
    if action == "delete":
        with lock, db() as c:
            if ident in ("demo","tricky") or (job and job["busy"] and job["id"] == ident):
                raise ValueError("示范棋和分析中的对局不能删除。")
            c.execute("DELETE FROM games WHERE id=?", (ident,))
        return {}
    if action == "book":
        return [dict({k:v for k,v in r.items() if k!="moves"},movesCount=len(r["moves"])) for r in coach.BOOK]
    if action == "lesson":
        line = coach.BOOK[int(ident)]
        return unpack(coach.new_game(chess.STARTING_FEN, line["moves"], event=line["name"]))
    if action in ("path", "branches"):
        if action == "path":
            return dict(frames=coach.replay(args))
        b=coach.replay(args, frames=False)
        return dict(branches=personal_branches(b) if args.get("personal") else coach.branches(b))
    if action == "review":
        with lock:
            if job and job["busy"]:
                raise ValueError("另有对局正在分析，请先停止或等待完成。")
            g = get_game(ident)
            job = dict(id=ident, busy=True, stop=threading.Event(), data="null")
            threading.Thread(target=work, args=(job,g,args["opts"]), daemon=True).start()
        return {}
    if action == "job":
        return status(True)
    if action == "stop":
        with lock:
            if job and job["busy"] and job["id"] == ident:
                job["stop"].set()
        return {}
    if action == "live":
        return live.analyse(args)
    if action == "tactics":
        return radar.scan(args)
    if action == "cancelTactics":
        radar.cancel(args.get("request"))
        return {}
    if action == "human":
        board=coach.replay(args,frames=False)
        if board.chess960 or board.outcome():
            raise ValueError("此局面不支持人类走法预测。")
        ctx=human.context(args.get("players",{}),coach.settings(args.get("opts",{}))["elo"])
        probs=human.predict(board,ctx)
        if not probs:
            raise ValueError("Maia-2 加载失败，请检查 engine/maia2 文件夹并重启 ChessLab。")
        rows=[dict(uci=u,san=board.san(board.parse_uci(u)),p=round(p,7))
              for u,p in sorted(probs.items(),key=lambda item:-item[1])]
        return dict(fen=board.fen(),mode=ctx["mode"],rows=rows,
                    active=ctx["white" if board.turn else "black"],
                    opponent=ctx["black" if board.turn else "white"])
    if action in ("position","probe"):
        return plans.examine(args, probe=action=="probe")
    if action == "cancelPosition":
        plans.cancel(args.get("request"))
        return {}
    if action == "cancel":
        live.cancel(args.get("request"))
        return {}
    if action == "ping":
        return {}
    raise ValueError("未知请求。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, mime="application/json; charset=utf-8", code=200):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=86400" if mime in ("image/svg+xml", "audio/wav") else "no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def valid(self):
        addr = "127.0.0.1:" + str(self.server.server_port)
        return self.headers.get("Host")==addr and self.headers.get("Origin","http://"+addr)=="http://"+addr

    def do_GET(self):
        global last_use
        if not self.valid():
            return self.send("",code=403)
        last_use = time.monotonic()
        files = {"/": ("index.html","text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript"),
                 "/board-fx.js": ("board-fx.js","text/javascript"),
                 "/style.css": ("style.css", "text/css"), "/logo.svg": ("logo.svg","image/svg+xml")}
        for cue in ("move", "capture", "brilliant", "tricky", "blunder"):
            files[f"/sounds/{cue}.wav"]=(f"sounds/{cue}.wav","audio/wav")
        files.update({"/position-core.js": ("position-core.js","text/javascript"),
                      "/tactics.js": ("tactics.js","text/javascript"),
                      "/tactics.css": ("tactics.css","text/css"),
                      "/position.js": ("position.js","text/javascript"),
                      "/position.css": ("position.css","text/css")})
        if self.path in files:
            name, mime = files[self.path]
            return self.send((ROOT / "web" / name).read_bytes(), mime)
        if self.path.startswith("/piece/") and self.path[7:] in chess.svg.PIECES:
            svg = chess.svg.piece(chess.Piece.from_symbol(self.path[7:]))
            return self.send(svg.replace("#000000", "#22272d").replace("#000", "#22272d"), "image/svg+xml")
        self.send("",code=404)

    def do_POST(self):
        global last_use
        if not self.valid() or self.headers.get("Content-Type")!="application/json" or not self.path.startswith("/api/"):
            return self.send("",code=403)
        last_use = time.monotonic()
        try:
            n = int(self.headers.get("Content-Length",0))
            if n<1 or n>12_000_000:
                raise ValueError("内容过大或为空。")
            result = api(self.path[5:], json.loads(self.rfile.read(n)))
            self.send(encode(result))
        except Exception as e:
            if not isinstance(e, ValueError):
                logging.exception("API error")
            self.send(encode(dict(error=str(e)[:240] or "请求失败，请重试。")),code=400)


def launch(url):
    for base in ("ProgramFiles(x86)", "ProgramFiles","LocalAppData"):
        edge = Path(os.environ.get(base,"")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.exists():
            subprocess.Popen([str(edge), "--app="+url, "--window-size=1350,910"])
            return
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--library", action="store_true")
    parser.add_argument("--idle-timeout", type=int, default=180)
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    logging.basicConfig(filename=DATA / "studio.log",level=logging.WARNING,encoding="utf-8")
    init()
    with ThreadingHTTPServer(("127.0.0.1", args.port),Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        server.timeout = 2
        if args.no_open:
            print(url, flush=True)
        else:
            launch(url + ("#library" if args.library else ""))
        try:
            while time.monotonic() - last_use < args.idle_timeout or (job and job["busy"]):
                server.handle_request()
                if live.sf and time.monotonic() - live.used > 45 and not live.lock.locked():
                    live.close(idle=45)
                if plans.sf and time.monotonic() - plans.used > 45 and not plans.lock.locked():
                    plans.close(idle=45)
                if radar.sf and time.monotonic() - radar.used > 45 and not radar.lock.locked():
                    radar.close(idle=45)
        finally:
            radar.cancel()
            radar.close()
            plans.cancel()
            plans.close()
            live.cancel()
            live.close()


if __name__ == "__main__":
    main()
