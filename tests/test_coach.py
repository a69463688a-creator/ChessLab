import copy
import json
import tempfile
import unittest
from pathlib import Path

import chess
import coach
import studio


class ReviewTests(unittest.TestCase):
    def test_english_openings(self):
        vienna=coach.parse_games("1.e4 e5 2.Nc3 Nf6 3.f4 *")[0]
        self.assertEqual(vienna["opening"]["name"],"Vienna Game: Falkbeer, Vienna Gambit")
        self.assertIn('[Opening "Vienna Game: Falkbeer, Vienna Gambit"]',coach.export_game(vienna))
        self.assertEqual(next(r for r in coach.branches(chess.Board()) if r["uci"]=="e2e4")["line"]["name"],"King's Pawn Opening")
        transposed=[coach.parse_games(s)[0]["opening"] for s in
                    ("1.e4 e5 2.Bc4 Nf6 3.Nc3 Nc6 *","1.e4 e5 2.Nc3 Nc6 3.Bc4 Nf6 *")]
        self.assertEqual(transposed[0]["name"],"Bishop's Opening: Berlin, Vienna Hybrid Variation")
        self.assertEqual(transposed[0],transposed[1])
        self.assertFalse(any('\u4e00'<=c<='\u9fff' for row in coach.BOOK for c in row["name"]))

    def test_opening_from_pgn(self):
        url="https://www.chess.com/openings/Sicilian-Defense-Bowdler-Attack-2...Nc6"
        g=coach.parse_games(f'[ECO "B20"]\n[ECOUrl "{url}"]\n\n1.e4 c5 2.Bc4 Nc6 *')[0]
        self.assertEqual(g["opening"]["source"],"Chess.com")
        self.assertEqual(g["opening"]["name"],"Sicilian Defense: Bowdler Attack")
        self.assertIn(url,coach.export_game(g))
        sicilian=coach.source_opening(dict(ECO="B50",ECOUrl="https://www.chess.com/openings/Sicilian-Defense-2.Nf3-d6"))
        self.assertEqual(coach.BOOK[sicilian["id"]]["moves"],["e2e4","c7c5","g1f3","d7d6"])
        self.assertIsNone(coach.source_opening({"ECOUrl":url.replace('chess.com','example.org')}))
        self.assertEqual(coach.source_opening({"ECOUrl":"https://www.chess.com/openings/Undefined"})["name"],"Undefined")

    def test_expected_points_thresholds(self):
        self.assertEqual([coach.basic(x) for x in (0.01,.02,.05,.10,.20)],
                         ["excellent","good","inaccuracy","mistake","blunder"])
        self.assertGreater(coach.expected(100,2200),coach.expected(100,1100))

    def test_tricky(self):
        # Saved SF19 MultiPV output. Sicilian, 7...h6 puts pressure on the bishop.
        fixture=json.loads(Path(__file__).with_name("tricky.json").read_text())
        b=chess.Board()
        for u in fixture["record"]["moves"]:
            b.push_uci(u)
        m=b.parse_uci(fixture["move"])
        pre,post=fixture["pre"],fixture["post"]
        mark=coach.classify(b,m,pre,post,1500)
        self.assertEqual(mark["kind"],"tricky")
        self.assertTrue(.02<=mark["loss"]<.10)
        self.assertIn("Bxf6",mark["why"])
        easy=copy.deepcopy(post)
        easy["lines"][1]["cp"]=easy["lines"][0]["cp"]
        self.assertEqual(coach.classify(b,m,pre,easy,1500)["kind"],"good")
        # At a higher rating a simple tempo attack alone is insufficient.
        self.assertNotEqual(coach.classify(b,m,pre,post,2200)["kind"],"tricky")
        # If the very same tactical motif is also present in the best line, exclude it.
        pre=copy.deepcopy(pre)
        pre["lines"][0]["uci"]=["e7e5"]
        original=coach.threats
        try:
            coach.threats=lambda *a: {"双重攻击"}
            self.assertNotEqual(coach.classify(b,m,pre,post,1500)["kind"],"tricky")
        finally:
            coach.threats=original

    def test_sacrifice_and_export(self):
        g=json.loads((coach.ROOT/"book/demo.json").read_text(encoding="utf-8"))
        b=coach.replay(dict(g,moves=g["moves"][:18]),False)
        r=g["report"]
        self.assertEqual(coach.classify(b,b.parse_san("Nxb5"),r["evals"][18],r["evals"][19],1500)["kind"],"brilliant")
        pgn=coach.export_game(g)
        self.assertIn("$3",pgn)
        self.assertIn("[%eval",pgn)
        self.assertEqual(coach.parse_games(pgn)[0]["moves"],g["moves"])

    def test_rules(self):
        g=coach.parse_games("1.e4 (1. d4 d5) c5 2.e5 d5 3.exd6 *")[0]
        self.assertEqual(g["moves"][-1],"e5d6")
        self.assertIn("B",coach.position(chess.Board())["fen"])
        self.assertEqual(coach.parse_games("1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.O-O *")[0]["moves"][-1],"e1g1")
        with self.assertRaises(ValueError):
            coach.parse_games("8/8/8/8/8/8/8/8 w - - 0 1")
        with self.assertRaises(ValueError):
            coach.parse_games("not a chess game")
        b=chess.Board()
        for u in ["g1f3","g8f6","f3g1","f6g8"]*4:
            b.push_uci(u)
        self.assertEqual(coach.evaluate(None,b,100)["cp"],0)

    def test_offline_library(self):
        original=studio.DATA
        try:
            with tempfile.TemporaryDirectory() as d:
                studio.DATA=Path(d)
                studio.init()
                count=len(studio.api("home",{})["games"])
                text='[White "用户"]\n\n1. e4 e5 *\n\n[White "二"]\n\n1. d4 d5 *'
                first=studio.api('import',{'text':text})
                self.assertEqual(first["count"],2)
                self.assertEqual(studio.api('game',first)["white"],"用户")
                studio.api('delete',first)
                self.assertEqual(len(studio.api("home",{})["games"]),count+1)
        finally:
            studio.DATA=original

    def test_engine(self):
        g=coach.parse_games("1. f3 e5 2. g4 Qh4# 0-1")[0]
        for report in coach.review(g,dict(threads=2,ms=150,hash=32)):
            pass
        self.assertEqual(report["marks"][3]["kind"],"blunder")
        self.assertEqual(report["evals"][-1]["cp"],-10000)
        self.assertEqual(report["evals"][3]["mate"],-1)
        self.assertIn("$4",coach.export_game(dict(g,report=report)))
        with self.assertRaises(InterruptedError):
            next(coach.review(g,dict(ms=3000,threads=1,hash=32),lambda: True))


if __name__=="__main__":
    unittest.main()
