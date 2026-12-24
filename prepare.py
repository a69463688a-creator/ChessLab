"""Build the offline position index and the sample game from the included data."""
import csv
import gzip
import json
import re
import sys
from pathlib import Path
import chess

BASE = Path(__file__).resolve().parent
NAMES = {
    "Italian Game": "意大利开局", "Ruy Lopez": "西班牙开局", "Scotch Game": "苏格兰开局",
    "Sicilian Defense": "西西里防御", "Caro-Kann Defense": "卡罗康防御", "French Defense": "法兰西防御",
    "Philidor Defense": "菲利多尔防御", "Scandinavian Defense": "斯堪的纳维亚防御",
    "English Opening": "英格兰开局", "London System": "伦敦体系", "Queen's Gambit": "后翼弃兵",
    "Queen's Gambit Declined": "拒后翼弃兵", "Queen's Gambit Accepted": "接受后翼弃兵",
    "King's Gambit": "王翼弃兵", "King's Indian Defense": "古印度防御", "Queen's Indian Defense": "后印度防御",
    "Nimzo-Indian Defense": "尼姆佐印度防御", "Slav Defense": "斯拉夫防御", "Semi-Slav Defense": "半斯拉夫防御",
    "Grünfeld Defense": "格林菲尔德防御", "Dutch Defense": "荷兰防御", "Pirc Defense": "皮尔茨防御",
    "Vienna Game": "维也纳开局", "Russian Game": "俄罗斯防御", "Petrov's Defense": "俄罗斯防御",
    "Four Knights Game": "四马开局", "Alekhine Defense": "阿廖欣防御", "Réti Opening": "列蒂开局",
    "King's Pawn Game": "王兵开局", "Queen's Pawn Game": "后兵开局", "Catalan Opening": "加泰罗尼亚开局",
    "Bishop's Opening": "象开局", "Benoni Defense": "别诺尼防御", "Modern Defense": "现代防御",
    "Indian Defense": "印度防御", "Benko Gambit": "本科弃兵", "King's Indian Attack": "王印度进攻"
}

# Each lesson follows a concrete line. The last field explains the resulting position.
LESSONS = """
C54|意大利开局 · 中心突破|e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4 cxd4 Bb4+ Bd2|白象瞄准 f7，c3 为 d4 做准备。黑象将军后，白方用 Bd2 挡将并出子。留意 e4 兵是否有足够保护。
B90|西西里防御 · 纳伊多夫|e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6|黑方用侧兵换掉中心兵，得到半开放的 c 线。a6 限制白马或白象进入 b5，也为后翼扩张准备 …b5。
D53|拒后翼弃兵 · 古典布局|d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O|白方用 c 兵挑战 d5，Bg5 牵制 f6 马。黑方先完成易位，再考虑 …c5 或 …e5，给 c8 象找到出路。
C88|西班牙开局 · 墨菲防御|e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3|白象对 c6 马施压，间接针对 e5。易位后用 Re1 守住 e4，再把象退到 b3，保留通往 f7 的斜线。
D00|伦敦体系 · 稳固中心|d4 d5 Bf4 Nf6 e3 e6 Nf3 Bd6 Bg3 O-O Bd3|先让黑格象走到兵链外，再用 e3 稳住中心。保留 g3 象，后续可走 c3、Nbd2，寻找 Ne5 的机会。
B12|卡罗康防御 · 前进变例|e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5|黑方趁 e6 还没走，先把浅格象摆到 f5。白兵推进后，黑方用 …c5 打击 d4 这个兵链根部。
C02|法兰西防御 · 前进变例|e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6|白方在王翼有空间，黑方从后翼施压。…Qb6 同时盯住 d4 和 b2，白方出子时需要兼顾这两个兵。
C45|苏格兰开局 · 古典变例|e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6 c3|早走 d4 打开中心。黑象和黑后一起攻击 d4，白方以 Be3 和 c3 加固，同时要留意 f2。
E90|古印度防御 · 王翼象|d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O|黑方允许白兵占领中心，借 g7 象远程施压。完成易位后，再选择 …e5 或 …c5 冲击白方中心。
D17|斯拉夫防御 · 经典布局|d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5|黑方用 c6 守住 d5，避免封住浅格象。白方用 a4 阻止 …b5 护住多兵，准备 e3 后用象吃回。
B01|斯堪的纳维亚防御|e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6|白方以 Nc3 攻后并出子，随后用 d4 占中心。黑后退到 a5 后，需要警惕白方在长斜线上发动的攻击。
A22|英格兰开局 · 逆西西里|c4 e5 Nc3 Nf6 g3 d5 cxd5 Nxd5 Bg2|白方从侧翼控制 d5，g2 象接管长斜线。观察 d5 马和 b7 兵的位置，再决定如何发展王翼马。
C42|俄罗斯防御 · 对称中心|e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3|黑方先走 …d6 赶马，再取回 e4 兵。白方用 Bd3 对 e4 马施压，并准备短易位。
E48|尼姆佐印度防御|d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5|黑象牵制 c3 马，阻碍白方直接走 e4。白方准备 Nf3 和易位，若黑方换马，要衡量双象对叠兵的补偿。
C41|菲利多尔防御 · 兑换变例|e4 e5 Nf3 d6 d4 exd4 Nxd4 Nf6 Nc3 Be7|黑方用 d6 保护 e5，代价是王翼象的活动空间有限。白方及时用 d4 打开中心，以双马控制关键格。
"""


GUIDE_NAMES = [
    "Giuoco Piano Game: Classical, Center Attack",
    "Sicilian Defense: Open, Najdorf Variation",
    "Queen's Gambit Declined: Classical Variation",
    "Ruy López Opening: Morphy Defense, Closed",
    "Queen's Pawn Opening: Accelerated London System",
    "Caro-Kann Defense: Advance Variation",
    "French Defense: Advance Variation",
    "Scotch Game: Classical Variation",
    "King's Indian Defense: Normal Variation",
    "Slav Defense: Czech Variation",
    "Scandinavian Defense: Mieses-Kotrč, Main Line",
    "English Opening: King's English Variation",
    "Petrov's Defense: Classical Variation",
    "Nimzo-Indian Defense: Rubinstein Variation",
    "Philidor Defense: Exchange Variation",
]


def english_name(name):
    family, _, variation = name.partition(": ")
    family = {
        "Ruy Lopez":"Ruy López Opening", "King's Pawn Game":"King's Pawn Opening",
        "Queen's Pawn Game":"Queen's Pawn Opening", "Indian Defense":"Indian Game",
        "Alekhine Defense":"Alekhine's Defense", "Bird Opening":"Bird's Opening",
        "Zukertort Opening":"Réti Opening", "Nimzo-Larsen Attack":"Nimzowitsch-Larsen Attack",
        "Van't Kruijs Opening":"Van 't Kruijs Opening", "Owen Defense":"Owen's Defense",
    }.get(family, family)
    if family == "Sicilian Defense":
        if variation.startswith("Closed"):
            family,variation = "Closed Sicilian Defense",variation.split(", ",1)[1] if ", " in variation else ""
        elif variation.startswith("Alapin Variation"):
            family,variation = "Alapin Sicilian Defense",variation.partition(", ")[2]
        elif re.match(r"^(Najdorf|Classical|Dragon|Scheveningen|Accelerated Dragon|Sveshnikov) Variation",variation):
            variation = "Open, "+variation
    if family=="Vienna Game" and variation=="Vienna Gambit":
        variation="Falkbeer, Vienna Gambit"
    if family=="Italian Game" and variation.startswith("Giuoco Piano"):
        family,variation="Giuoco Piano Game",variation.partition(", ")[2]
    if family=="Italian Game" and variation.startswith(("Giuoco Pianissimo","Evans Gambit","Classical Variation")):
        family="Giuoco Piano Game"
    if family=="Ruy López Opening" and variation.startswith(("Closed","Open,")):
        variation="Morphy Defense, "+variation
    # Chess.com commonly shortens the parent branch before a more specific name.
    variation=re.sub(r"\b(Advance|Najdorf|Dragon|Classical|Scheveningen|Accelerated Dragon) Variation, ", r"\1, ", variation)
    return family+(": "+variation if variation else "")


def build():
    records, names, tree = [], {}, {}
    routes={}
    for row in (BASE/"book/english.txt").read_text(encoding="utf-8").splitlines():
        if not row or row.startswith("#"):
            continue
        eco,title,san=row.split("|")
        b=chess.Board()
        for token in san.split():
            b.push_san(token)
        routes[b.epd()]=(eco,title,san)
    def add(eco, name, moves, guide=""):
        b = chess.Board()
        uci, san = [], []
        idx = len(records)
        for token in moves.split():
            if token.endswith("."):
                continue
            move = b.parse_san(token)
            if not b.is_legal(move):
                raise ValueError(token)
            edge = tree.setdefault(b.epd(), {})
            edge.setdefault(move.uci(), [idx, 0])[1] += 1
            san.append(b.variation_san([move]) if b.turn else b.san(move))
            uci.append(move.uci())
            b.push(move)
        cn = name if guide else NAMES.get(name.split(":")[0], "")
        title=GUIDE_NAMES[idx] if guide else english_name(name)
        if b.epd() in routes:
            eco,title,_=routes[b.epd()]
        records.append(dict(eco=eco, name=title, cn=cn, san=" ".join(san),
                            moves=uci, guide=guide, alias=name if not guide and name!=title else ""))
        if not guide:
            names.setdefault(b.epd(), idx)
    for line in LESSONS.strip().splitlines():
        add(*line.split("|"))
    for path in sorted((BASE / "book").glob("*.tsv")):
        with path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                add(row["eco"], row["name"], row["pgn"])
    # Append only. Existing lesson IDs are also used by local favourites and practice counts.
    for epd,(eco,title,san) in routes.items():
        if epd not in names:
            add(eco,title,san)
    # Guided exercises inherit the same English label as the corresponding game.
    for row in records[:len(GUIDE_NAMES)]:
        b=chess.Board()
        for uci in row["moves"]:
            b.push_uci(uci)
            if b.epd() in names:
                row["name"]=records[names[b.epd()]]["name"]
    print(len(records), "lines,", len(tree), "branching positions")
    with gzip.open(BASE / "book/index.gz", "wt", encoding="utf-8") as f:
        json.dump([records, names, tree], f, ensure_ascii=False, separators=(",", ":"))


def tricky():
    # Keep the two captured MultiPV searches together so the example is reproducible.
    import coach
    case = json.loads((BASE / "tests/tricky.json").read_text())
    board = chess.Board()
    for u in case["record"]["moves"]:
        board.push_uci(u)
    move = board.parse_uci(case["move"])
    game = coach.new_game(board.fen(), [move.uci()], event="Tricky · 防守难题")
    game["id"] = "tricky"
    tag = coach.classify(board, move, case["pre"], case["post"], 1500)
    assert tag["kind"] == "tricky"
    game["report"] = dict(opts=dict(elo=1500, threads=5, hash=256, ms=200, initial_ms=180),
                          evals=[case["pre"], case["post"]], marks=[None,tag])
    (BASE / "book/tricky.json").write_text(json.dumps(game, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if "tricky" in sys.argv:
        tricky()
    elif "demo" in sys.argv:
        import coach
        sample = coach.parse_games("""[Event "巴黎歌剧院 · 示范对局"]
[Date "1858.??.??"]
[White "Paul Morphy"]
[Black "Duke Karl & Count Isouard"]
[Result "1-0"]

1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7
8.Nc3 c6 9.Bg5 b5 10.Nxb5 cxb5 11.Bxb5+ Nbd7 12.O-O-O Rd8 13.Rxd7 Rxd7
14.Rd1 Qe6 15.Bxd7+ Nxd7 16.Qb8+ Nxb8 17.Rd8# 1-0""")[0]
        sample["id"] = "demo"
        for report in coach.review(sample, dict(ms=650, elo=1500, threads=6, hash=256)):
            mark = report["marks"][-1]
            print(len(report["marks"])-1, report["evals"][-1]["cp"], mark, flush=True)
        sample["report"] = report
        (BASE / "book/demo.json").write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
    else:
        build()
