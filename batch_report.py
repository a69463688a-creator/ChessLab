"""Build an offline player report and an annotated PGN for the games in one export."""
import argparse
from collections import Counter
from html import escape
import io
import json
import math
from pathlib import Path
from statistics import mean

import chess.pgn
import chess.svg
import batch_review
import coach
import studio

BADGES = {"brilliant":("!!","#239e95"),"great":("!","#397ccd"),"tricky":("!?","#9355d6"),
          "inaccuracy":("?!","#bd8621"),"mistake":("?","#dc701c"),"miss":("×","#ba6253"),"blunder":("??","#d6464a")}
def tag(k):
    mark,color = BADGES[k]
    return f'<b class="tag" style="background:{color}" title="{coach.LABELS[k]}">{mark}</b>'


def line(g,i):
    b=coach.game_board(g)
    for m in g["moves"][:i-1]:
        b.push_uci(m)
    return b.variation_san([b.parse_uci(g["moves"][i-1])])


def result(g):
    if g["result"]=="1/2-1/2":
        return "和"
    return "胜" if (g["result"]=="1-0")== (g["side"]=="white") else "负"


def annotated(g):
    pg=chess.pgn.read_game(io.StringIO(coach.export_game(g)))
    pg.headers.update(g["headers"])
    coach.write_opening(pg,g)
    pg.headers["Annotator"]="Stockfish 19 / ChessLab"
    for node,t in zip(pg.mainline(),g["clocks"]):
        if t is not None:
            node.set_clock(t)
    return pg.accept(chess.pgn.StringExporter(columns=None,comments=True,variations=False))


def review(g):
    r=g["report"]
    assert len(r["marks"])==len(r["evals"])==len(g["moves"])+1
    white=g["side"]=="white"
    ids=list(range(1 if white==coach.game_board(g).turn else 2,len(r["marks"]),2))
    marks=r["marks"]
    counts=Counter(marks[i]["kind"] for i in ids)
    acc=mean(100*math.exp(-5*marks[i]["loss"]) for i in ids) if ids else None
    h=g["headers"]
    speed=h.get("TimeClass") or next((s for s in ("bullet","blitz","rapid","classical") if s in h["Event"].lower()),"other")
    return dict(g=g,ids=ids,counts=counts,acc=acc,outcome=result(g),side="白" if white else "黑",
                opp=g["black" if white else "white"],time=h["TimeControl"],speed=speed,
                timeout=h.get("Termination")=="Time forfeit" or h.get("Termination","").endswith(" won on time"))


def detail(game):
    g=game["g"]
    r=g["report"]
    marks=r["marks"]
    rows=[]
    for i in game["ids"]:
        k=marks[i]["kind"]
        if k not in BADGES:
            continue
        best=r["evals"][i-1]["lines"][0]
        pv=best["san"].split(" ")[:6]
        t=g["clocks"][i-1]
        clock=f"{int(t)//60}:{int(t)%60:02d}" if t is not None else "—"
        rows.append(f'<tr><td>{tag(k)} {line(g,i)}</td><td>{clock}</td><td>{marks[i]["loss"]*100:.1f}</td>'
                    f'<td>{escape(marks[i]["why"])}<br><small>首选线路　{escape(" ".join(pv))}</small></td></tr>')
    if not rows:
        return '<p>本局没有筛选出的关键着法。</p>'
    return '<table><thead><tr><th>实战</th><th>走后剩余</th><th>损失（百分点）</th><th>判定与参考走法</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'


def exercises(dest,games):
    path=dest.with_name(dest.name+"-重点.json")
    if not path.exists():
        return ""
    pieces=[]
    for item in json.loads(path.read_text(encoding="utf-8")):
        g=next(g for g in games if g["headers"].get("GameId",g["id"])==item["id"])
        ply=item["ply"]
        b=coach.replay(dict(g,moves=g["moves"][:ply]),False)
        assert b.turn==(g["side"]=="white")
        for u in item["line"].split():
            b.parse_san(u)
            b.push_san(u)
        b=coach.replay(dict(g,moves=g["moves"][:ply]),False)
        svg=chess.svg.board(board=b,orientation=b.turn,lastmove=b.peek() if b.move_stack else None,
                           colors={"square light":"#e6ebd9","square dark":"#759e8a"})
        name=g["black" if b.turn else "white"]
        pieces.append(f'<article><small>对 {escape(name)}　·　第 {b.fullmove_number} 回合</small>'
                      f'<h3>{escape(item["question"])}</h3>{svg}<details><summary>查看答案</summary>'
                      f'<p>{escape(item["answer"])}</p></details></article>')
    return f'<h2>{len(pieces)} 个值得重走的局面</h2><p>从本人视角看棋盘。先想一步，再展开答案。重点局面额外计算约 4 秒，原始批量标记保留。</p><div class="exercises">'+''.join(pieces)+'</div>'


def report(filename,player):
    original=batch_review.parse_export(filename,player)
    games=[studio.get_game(g["id"]) for g in original]
    assert all(batch_review.same(g,o) and g["report"] for g,o in zip(games,original))
    data=[review(g) for g in games]
    def platform(g):
        return "Chess.com" if g["id"].startswith("chesscom_") else "Lichess"
    platforms=" + ".join(sorted(set(map(platform,games))))
    dest=Path(filename).with_suffix("")
    pgn="\n\n".join(annotated(g) for g in games)+"\n"
    parsed=coach.parse_games(pgn,bulk=True)
    assert len(parsed)==len(games) and all(batch_review.same(g,h) for g,h in zip(games,parsed))
    dest.with_name(dest.name+"-分析.pgn").write_text(pgn,encoding="utf-8")
    total=sum((d["counts"] for d in data),Counter())
    def score(ds):
        c=Counter(g["outcome"] for g in ds)
        return f'{c["胜"]} 胜　{c["和"]} 和　{c["负"]} 负'
    def accuracy(ds):
        vals=[d["acc"] for d in ds if d["acc"] is not None]
        return f"{mean(vals):.1f}" if vals else "—"
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>
    body{font:15px/1.65 "Segoe UI","Microsoft YaHei",sans-serif;background:#121718;color:#f3f6f7;margin:0}
    main{max-width:1020px;margin:auto;padding:28px 4%}h1,h2{line-height:1.4;margin:18px 0 4px}h2{font-size:18px}
    p,small{color:#adbfbf}a,strong{color:#92ebbf} .metrics,summary{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    .card,details{background:#1d2426;border:1px solid #303a3e;border-radius:11px;padding:15px}
    .card{flex:auto}.card strong{display:block;font-size:22px}details{margin:9px auto;overflow:auto}
    details[open]{border-color:#518870}summary{cursor:pointer;list-style:none}summary:before{content:'＋';color:#8ce4bc}
    details[open] summary:before{content:'−'}summary:hover{color:#90ebc6}.name{flex:1;min-width:165px}
    .tag{border-radius:50%;display:inline-block;vertical-align:middle;text-align:center;line-height:23px;width:23px;font-size:14px;color:white}
    table{font-size:14px;width:100%;border-collapse:collapse;text-align:left}
    td,th{padding:8px 10px;border-bottom:1px solid #303c3e}th,td:not(:last-child){white-space:nowrap}
    section{overflow:auto}th{color:#a4baba;font-weight:500}.lose{color:#ffa5a0}.chips{margin:22px 0}.chip{display:inline-block;margin:4px 12px 0 0}
    .exercises{display:grid;grid-template-columns:repeat(auto-fit,minmax(255px,1fr));gap:20px}
    h3{font-size:16px;margin:4px 0 10px}article svg{display:block;width:100%;height:auto;border-radius:8px}
    article details{padding:9px 12px}article p{margin:8px 0 0}
    </style>"""
    html+=f'<title>{escape(player)} · ChessLab 复盘</title><main><small>ChessLab　 /　 {platforms}　 /　 STOCKFISH 19</small><h1>{escape(player)} 的 {len(data)} 局复盘</h1>'
    html+=f'<p>{games[-1]["date"]} — {games[0]["date"]}　按 UTC 日期排列。所有战绩、标记和准确度均从 {escape(player)} 的角度统计。</p>'
    html+='<div class="metrics">'
    for title,val in [("战绩",score(data)),("每局准确度均值",accuracy(data)),("本人落子",sum(total.values())),("因超时判负",sum(d["timeout"] and d["outcome"]=="负" for d in data))]:
        html+=f'<div class="card"><small>{title}</small><strong>{val}</strong></div>'
    html+='</div><div class="chips">'+''.join(f'<span class="chip">{tag(k)} {coach.LABELS[k]}　{total[k]}</span>' for k in BADGES)+'</div>'
    html+='<section><table><tr><th>分组</th><th>局数</th><th>战绩</th><th>平均准确度</th><th>严重失误</th><th>超时负</th></tr>'
    for k,title in (("白","执白"),("黑","执黑"),("rapid","Rapid"),("blitz","Blitz"),("bullet","Bullet"),("classical","Classical"),("other","其他")):
        ds=[d for d in data if k in (d["side"],d["speed"])]
        if ds:
            html+=f'<tr><td>{title}</td><td>{len(ds)}</td><td>{score(ds)}</td><td>{accuracy(ds)}</td><td>{sum(d["counts"]["blunder"] for d in ds)}</td><td>{sum(d["timeout"] and d["outcome"]=="负" for d in ds)}</td></tr>'
    def opening_name(g):
        h=g["headers"]
        return {"Chess960":"Chess960","From Position":"From Position"}.get(h.get("Variant")) or (g.get("opening") or {}).get("name","Undefined")
    def family(d):
        return opening_name(d["g"]).split(":")[0]
    families=Counter(map(family,data)).most_common()
    html+='</table></section><h2>常见开局</h2><section><table><tr><th>开局</th><th>局数</th><th>战绩</th><th>平均准确度</th><th>绝妙</th><th>Tricky</th></tr>'
    for name,count in families[:10]:
        ds=[d for d in data if family(d)==name]
        html+=f'<tr><td>{escape(name)}</td><td>{count}</td><td>{score(ds)}</td><td>{accuracy(ds)}</td><td>{sum(d["counts"]["brilliant"] for d in ds)}</td><td>{sum(d["counts"]["tricky"] for d in ds)}</td></tr>'
    html+='</table></section>'+exercises(dest,games)+'<h2>逐局复盘</h2><p>点击一局展开关键着法。损失表示相对首选的预期得分下降，已赢局面的失误可能仅造成很小的损失。</p>'
    html+='<div class="picker"><select id="opening"><option value="">全部开局</option>'+''.join(f'<option value="{escape(n)}">{escape(n)}（{c}）</option>' for n,c in families)+'</select> '
    html+='<select id="variation" hidden aria-label="变例"></select> <select id="mark"><option value="">全部标记</option>'+''.join(f'<option value="{k}">{v[0]} {coach.LABELS[k]} {k.title()}</option>' for k,v in BADGES.items())+'</select> <b id="found"></b></div>'
    for d in data:
        g=d["g"]
        h=g["headers"]
        icons=" ".join(f'{tag(k)} {d["counts"][k]}' for k in ("brilliant","tricky","blunder") if d["counts"][k])
        css=' class="lose"' if d["outcome"]=="负" else ""
        kinds=" ".join(d["counts"].keys())
        html+=f'<details data-family="{escape(family(d))}" data-opening="{escape(opening_name(g))}" data-marks="{kinds}"><summary><small>{g["date"]} {h["UTCTime"][:5]}</small>执{d["side"]} <b class="name">对 {escape(d["opp"])}</b> <small>{escape(d["time"])}</small> <strong{css}>{"超时判" if d["timeout"] else ""}{d["outcome"]}</strong> 准确度 {accuracy([d])}　{icons}</summary>'
        html+=f'<p>{escape((g.get("opening") or {}).get("eco",""))}　{escape(opening_name(g))}　<a href="{escape(g["site"])}" rel="noreferrer" target="_blank">{platform(g)} 原局 ↗</a></p>'+detail(d)+'</details>'
        key=sorted(d["ids"],key=lambda i:-g["report"]["marks"][i]["loss"])[:1]
        print(g["id"],d["opp"],d["outcome"],accuracy([d]),[(line(g,i),g["report"]["evals"][i-1]["lines"][0]["first"],g["report"]["marks"][i]["loss"]) for i in key],
              [(line(g,i),g["report"]["marks"][i]["kind"]) for i in d["ids"] if g["report"]["marks"][i]["kind"] in ("brilliant","tricky")])
    timings=Counter(g["report"]["opts"]["ms"] for g in games)
    note="，".join(f"{count} 局每局面约 {ms/1000:g} 秒" for ms,count in timings.most_common())
    html+='''<style>.picker{position:sticky;top:0;background:#121718;padding:12px 0}select{max-width:100%;border:1px solid #3a494a;border-radius:7px;padding:9px;color:white;background:#222c2c;font:inherit}#found{margin-left:10px;color:#92ebbf}</style>
    <script>
    const opening=document.querySelector("#opening"),variation=document.querySelector("#variation"),mark=document.querySelector("#mark");
    const games=[...document.querySelectorAll("[data-family]")];
    function filter(){
      let n=0;
      for(const d of games){
        d.hidden=!!((opening.value&&d.dataset.family!==opening.value)||(variation.value&&d.dataset.opening!==variation.value)||(mark.value&&!d.dataset.marks.split(" ").includes(mark.value)));
        if(!d.hidden)n++;
      }
      document.querySelector("#found").textContent=n+" 局";
    }
    opening.onchange=()=>{
      variation.replaceChildren(new Option("全部变例",""));
      const names=new Set(games.filter(d=>d.dataset.family===opening.value).map(d=>d.dataset.opening));
      variation.hidden=!names.size||(names.size===1&&names.has(opening.value));
      for(const name of [...names].sort())variation.add(new Option(name.split(": ").slice(1).join(": ")||name,name));
      filter();
    };
    variation.onchange=mark.onchange=filter;
    opening.onchange();
    </script>'''
    verified=sum(bool(m and m.get("verification")) for g in games for m in g["report"]["marks"])
    detail_note=f"双方共 {verified} 手进行过深度复核。Tricky 使用 Maia-2 的走法概率估计应对难度。" if verified else ""
    html+=f'<p>Stockfish 19 · {note} · 最多 3 条候选。{detail_note}标记按该账号每局的等级分估算。局内准确度是每步 100 × exp(−5 × 预期得分损失) 的平均值，各局等权。结果来自 ChessLab 本地模型。只统计所选棋谱，短局对均值有影响。</p></main></html>'
    dest.with_name(dest.name+"-复盘.html").write_text(html,encoding="utf-8")
    print(score(data),accuracy(data),total)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn")
    parser.add_argument("player")
    args=parser.parse_args()
    report(args.pgn,args.player)
