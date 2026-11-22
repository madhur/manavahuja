# tests/test_sync.py
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import sync

LI = {"id": "abc", "createdAt": 1700000000000, "speed": "rapid", "winner": "white",
      "status": "mate", "opening": {"name": "Italian Game"},
      "players": {"white": {"user": {"name": "Manav_ahuja"}, "rating": 1160},
                  "black": {"user": {"name": "rival"}, "rating": 1200}}}
CC = {"url": "https://www.chess.com/game/live/1", "end_time": 1700000000, "time_class": "rapid",
      "white": {"username": "manavahuja25", "result": "checkmated", "rating": 1100},
      "black": {"username": "foe", "result": "win", "rating": 1120},
      "pgn": '[ECOUrl "https://www.chess.com/openings/Sicilian-Defense-Open"]'}

class T(unittest.TestCase):
    def test_lichess_loss_and_win(self):
        g = sync.norm_lichess_game(LI, "manav_ahuja")
        self.assertEqual((g["result"], g["color"], g["opponent"]), ("W", "white", "rival"))
        self.assertEqual(g["url"], "https://lichess.org/abc")
        self.assertEqual(g["opening"], "Italian Game")
        LI2 = dict(LI, winner="black")
        self.assertEqual(sync.norm_lichess_game(LI2, "manav_ahuja")["result"], "L")
        LI3 = {k: v for k, v in LI.items() if k != "winner"}
        self.assertEqual(sync.norm_lichess_game(LI3, "manav_ahuja")["result"], "D")

    def test_chesscom(self):
        g = sync.norm_chesscom_game(CC, "manavahuja25")
        self.assertEqual((g["result"], g["color"], g["opponent"]), ("L", "white", "foe"))
        self.assertEqual(g["opening"], "Sicilian Defense Open")
        self.assertTrue(g["date"].startswith("2023-11-14"))

    def test_merge(self):
        a = [{"date": "2024-01-02T00:00:00Z"}, {"date": "2024-01-01T00:00:00Z"}]
        b = [{"date": "2024-01-03T00:00:00Z"}]
        m = sync.merge_recent(a, b, limit=2)
        self.assertEqual([x["date"][:10] for x in m], ["2024-01-03", "2024-01-02"])

    def test_lichess_summary_hides_profile(self):
        u = {"username": "Manav_ahuja", "url": "https://lichess.org/@/Manav_ahuja",
             "perfs": {"rapid": {"games": 20, "rating": 1161, "prov": False},
                       "blitz": {"games": 0, "rating": 1500, "prov": True}},
             "count": {"win": 31, "loss": 33, "draw": 1},
             "profile": {"location": "secret"}}
        s = sync.lichess_summary(u)
        self.assertEqual(s["ratings"], [{"mode": "rapid", "rating": 1161, "games": 20, "provisional": False}])
        self.assertNotIn("secret", str(s))
        self.assertEqual(s["record"], {"win": 31, "loss": 33, "draw": 1})

    def test_chesscom_summary(self):
        st = {"chess_rapid": {"last": {"rating": 1117}, "record": {"win": 5, "loss": 4, "draw": 1}},
              "chess_daily": {"last": {"rating": 889}, "record": {"win": 21, "loss": 25, "draw": 1}},
              "tactics": {"highest": {"rating": 1500}}}
        s = sync.chesscom_summary(st)
        self.assertEqual({r["mode"] for r in s["ratings"]}, {"rapid", "daily"})
        self.assertEqual(s["record"], {"win": 26, "loss": 29, "draw": 2})
        daily = next(r for r in s["ratings"] if r["mode"] == "daily")
        self.assertEqual(daily["games"], 47)
        st["chess_daily"]["record"].update({"time_per_move": 82139, "timeout_percent": 25})
        daily = next(r for r in sync.chesscom_summary(st)["ratings"] if r["mode"] == "daily")
        self.assertEqual(daily["games"], 47)

if __name__ == "__main__":
    unittest.main()
