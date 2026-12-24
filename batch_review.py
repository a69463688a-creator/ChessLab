"""Import completed Lichess or Chess.com games and review missing reports locally."""
import argparse
import concurrent.futures
import io
import json
import os
import re
from pathlib import Path

import chess.pgn
import coach
import studio


def parse_export(filename, player):
    raw = Path(filename).read_text(encoding="utf-8-sig")
    src = io.StringIO(raw)
    results = {}
    for g in coach.parse_games(raw, bulk=True):
        pg = chess.pgn.read_game(src)
        h = pg.headers
        if h.get("Site","").casefold()=="chess.com":
            link=h.get("Link","")
            if not re.fullmatch(r"https://www\.chess\.com/game/(?:live|daily)/(?:\d+|[a-fA-F0-9-]{36})",link):
                raise ValueError(f"Invalid Chess.com link {link!r}")
            gameid="chesscom_"+link.split("/")[-1].lower()
            site=h.get("SourceURL",link)
            if site!=link and not re.fullmatch(r"https://www\.chess\.com/game/(?:live|daily)/\d+",site):
                raise ValueError("Invalid Chess.com source URL")
            event="Chess.com · "+h.get("TimeClass",h["Event"]).capitalize()
        else:
            key = h.get("GameId", h.get("Site", "").split("/")[-1])
            if (not re.fullmatch(r"[a-zA-Z0-9]{8}", key) or
                    h.get("Site") not in (f"https://lichess.org/{key}", f"https://lichess.org/game/{key}")):
                raise ValueError(f"Invalid Lichess link {key!r}")
            site=h["Site"]
            gameid="lichess_"+key
            event="Lichess · "+h["Event"]
        if h.get("Variant","Standard") not in ("Standard","From Position","Chess960") or g["result"] not in ("0-1","1-0","1/2-1/2") or not g["moves"]:
            continue
        side = next((s for s in ("white","black") if g[s].casefold()==player.casefold()),None)
        if not side:
            continue
        nodes = list(pg.mainline())
        if [n.move.uci() for n in nodes]!=g["moves"] or pg.errors:
            raise ValueError(f"PGN does not match parsed moves for {gameid}")
        g.update(id=gameid,site=site,headers=dict(h),owner=player,side=side,
                 clocks=[n.clock() for n in nodes])
        g["event"] = event+" · "+h.get("TimeControl","")
        if gameid in results and results[gameid]["moves"]!=g["moves"]:
            raise ValueError(f"Conflicting games for {gameid}")
        results[gameid] = g
    if not results:
        raise ValueError("No matching completed games")
    return list(results.values())


def same(g,h):
    return bool(g.get("chess960"))==bool(h.get("chess960")) and all(g[k]==h[k] for k in ("root","moves","white","black","date","result"))


def insert(games):
    # Atomic import in reverse order keeps the most recent game at the top.
    studio.init()
    with studio.db() as c:
        c.execute("BEGIN IMMEDIATE")
        existing = {i: json.loads(g) for i,g in c.execute("SELECT id,content FROM games")}
        added = 0
        for g in reversed(games):
            old = existing.get(g["id"])
            if old:
                if not same(g,old):
                    raise ValueError("Conflicting local game "+g["id"])
            else:
                old = next((x for x in existing.values() if not x.get("site") and same(x,g)), None)
                if old:
                    g["id"] = old["id"]
                    for key in ("site","headers","clocks","owner","side"):
                        old[key]=g[key]
                    old["opening"]=g["opening"]
                    studio.save(c,old)
                else:
                    studio.save(c,g)
                    added+=1
            if old:
                g["report"]=old["report"]
        c.commit()
    return added


def analyse(g, ms=300, threads=4, *, worker=None, hash_mb=256):
    if g["report"]:
        return "existing"
    rating=g["wr" if g["side"]=="white" else "br"]
    opts=dict(ms=ms,threads=threads,hash=hash_mb,elo=int(rating) if rating.isdigit() else 1500)
    for report in coach.review(g,opts,worker=worker):
        pass
    if len(report["evals"])!=len(g["moves"])+1 or len(report["marks"])!=len(report["evals"]):
        raise RuntimeError("Incomplete engine analysis")
    with studio.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT content FROM games WHERE id=?",(g["id"],)).fetchone()
        if not row:
            return "deleted"
        current=json.loads(row[0])
        if not same(current,g) or current["report"]:
            return "changed"
        current["report"]=report
        current["opening"]=g["opening"]
        studio.save(c,current)
        c.commit()
    return "done"


def analyse_group(group, ms, threads):
    errors=[]
    with coach.engine(dict(threads=threads,hash=64)) as worker:
        for g in group:
            try:
                state=analyse(g,ms,threads,worker=worker,hash_mb=64)
                print(g["id"],len(g["moves"]),state,flush=True)
            except Exception as exc:
                print(g["id"],"ERROR",str(exc),flush=True)
                errors.append(g["id"])
    return errors


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn")
    parser.add_argument("player")
    parser.add_argument("--workers",type=int,default=3,choices=range(1,25))
    parser.add_argument("--threads",type=int,default=2,choices=range(1,9))
    parser.add_argument("--ms",type=int,default=300)
    args=parser.parse_args()
    if args.threads*args.workers>max(os.cpu_count() or 1,6):
        parser.error("Too many concurrent engine threads")
    games=parse_export(args.pgn,args.player)
    print(f"{len(games)} games, {insert(games)} new",flush=True)
    errors=[]
    pending=sorted((g for g in games if not g["report"]),key=lambda g: -len(g["moves"]))
    groups=[[] for _ in range(args.workers)]
    sizes=[0]*len(groups)
    for g in pending:
        i=sizes.index(min(sizes))
        groups[i].append(g)
        sizes[i]+=len(g["moves"])+1
    print(len(pending),"pending,",sum(sizes),"positions",flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(analyse_group,group,args.ms,args.threads) for group in groups if group]
        for f in concurrent.futures.as_completed(futures):
            errors.extend(f.result())
    if errors:
        raise RuntimeError("Retry "+", ".join(errors))
