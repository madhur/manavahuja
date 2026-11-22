import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import weekly_sync as w

def game(url, opp="rival", res="W"):
    return {"platform": "lichess", "url": url, "date": "2026-11-22T10:00:00Z", "opponent": opp,
            "opponent_rating": 1000, "color": "white", "result": res, "time_class": "rapid", "opening": None}

def data(rating=1100, win=1, recent=(), updated="t1"):
    return {"platforms": {"lichess": {"profile_url": "u",
                                      "ratings": [{"mode": "rapid", "rating": rating, "games": 5, "provisional": False}],
                                      "record": {"win": win, "loss": 0, "draw": 0}}},
            "recent": list(recent), "updated": updated}

class T(unittest.TestCase):
    def test_rating_change_and_new_games(self):
        old = data(1100, 1, [game("a")])
        new = data(1120, 2, [game("b"), game("a")])
        r = w.diff_report(old, new)
        self.assertTrue(r["changed"])
        self.assertEqual(r["rating_changes"], [{"platform": "lichess", "mode": "rapid", "old": 1100, "new": 1120}])
        self.assertEqual([g["url"] for g in r["new_games"]], ["b"])
        self.assertEqual(r["record_delta"]["lichess"], {"win": 1, "loss": 0, "draw": 0})

    def test_unchanged_ignores_updated(self):
        old = data(updated="t1", recent=[game("a")])
        new = data(updated="t2", recent=[game("a")])
        self.assertFalse(w.diff_report(old, new)["changed"])

    def test_empty_old(self):
        r = w.diff_report({}, data(recent=[game("a")]))
        self.assertTrue(r["changed"])
        self.assertEqual(len(r["new_games"]), 1)

    def test_render(self):
        rep = w.diff_report(data(1100, 1, []), data(1120, 2, [game("b", opp="<b>x</b>")]))
        subj, html = w.render_report(rep)
        self.assertEqual(subj, "Manav chess weekly: 1 new games, 1 rating changes")
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)

if __name__ == "__main__":
    unittest.main()
