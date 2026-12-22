# League choice (Softcore / Hardcore) with stubbed tkinter and no network. Run: python tests/smoke_league.py
import os, json, tempfile
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

NOW = ["Conquerors of Wraeclast", "HC Conquerors of Wraeclast", "Standard", "Hardcore"]
tmp = tempfile.mkdtemp()
real_cfg, real_book = m.CONFIG_FILE, m.PR.PriceBook
m.CONFIG_FILE = os.path.join(tmp, "cfg.json")
fetched = []
m.AX.fetch_leagues = lambda: list(NOW)
m.AX.fetch_prices = lambda lg, *x: (fetched.append(lg), {"chaos orb": 0.1, "divine orb": 1.0, "exalted orb": 0.004})[1]
m.AX.fetch_rates = lambda lg: (10.0, 25.0)
class SyncThread:
    def __init__(self, target=None, daemon=None, args=()): self.t, self.a = target, args
    def start(self): self.t(*self.a)
m.threading.Thread = SyncThread

def app(cfg, cache=None):
    with open(m.CONFIG_FILE, "w") as f:
        json.dump(cfg, f)
    path = os.path.join(tmp, "prices.json")
    if cache:
        with open(path, "w") as f:
            json.dump(cache, f)
    elif os.path.exists(path):
        os.remove(path)
    m.PR.PriceBook = lambda _p, *x, **k: real_book(path, *x, **k)
    a = m.App()
    a.after = lambda ms, fn=None, *x: fn() if fn else None
    return a

# an old hand-picked HC league becomes Hardcore; anything else Softcore
a = app({"league": "HC Conquerors of Wraeclast", "league_manual": True})
check(a.vars["league_mode"].get() == "Hardcore", "old HC pick -> Hardcore")
check(a._league_now() == "HC Conquerors of Wraeclast", "Hardcore prices in the current HC league")
check(app({"league": "Standard", "league_manual": True}).vars["league_mode"].get() == "Softcore", "Standard -> Softcore")
check(app({}).vars["league_mode"].get() == "Softcore", "new player: Softcore")
check(app({"league": "", "league_mode": "Hardcore"}).vars["league_mode"].get() == "Hardcore", "saved choice kept")

# softcore prices cached from last time don't count while on Hardcore
sc_cache = {"league": "Conquerors of Wraeclast", "prices": {"chaos orb": 0.1}, "cpd": 10.0, "epc": 25.0,
            "when": m.time.time()}
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Hardcore"}, sc_cache)
check(a.book.league == "" and not a.book.prices, "other league's cached prices dropped at start")
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"}, sc_cache)
check(a.book.league == "Conquerors of Wraeclast", "same league's cached prices kept")

# switching: the other league's prices are forgotten, then fetched for the new one
a.vars["orb_prices"].set(json.dumps({"divine orb": 1.0, "omen of light": 3.0}))
fetched.clear()
a.vars["league_mode"].set("Hardcore")
a._league_changed()
check(a.vars["league"].get() == "HC Conquerors of Wraeclast", "league name follows the choice")
check(a.book.league == "HC Conquerors of Wraeclast", "price book fetched for HC")
check("omen of light" not in json.loads(a.vars["orb_prices"].get()), "softcore orb prices gone")
check(fetched and set(fetched) == {"HC Conquerors of Wraeclast"}, ("fetched only HC", fetched))
check(m.json.load(open(m.CONFIG_FILE)).get("league_mode") == "Hardcore", "choice saved")

# offline switch: no softcore prices left behind, nothing counts as free
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"}, sc_cache)
a.vars["orb_prices"].set(json.dumps({"omen of light": 3.0}))
def down(*x): raise OSError("offline")
m.AX.fetch_leagues = down
a.vars["league_mode"].set("Hardcore")
a._league_changed()
check(a.vars["league"].get() == "HC Conquerors of Wraeclast", "offline guess of the HC name")
check(a.book.league == "" and json.loads(a.vars["orb_prices"].get() or "{}") == {}, "offline: old prices gone")
# the typed softcore rates aren't used to convert Hardcore listings: unknown, not 2 Divine = 23.8 Chaos
check(a._rates() == (None, None) and a._conv()({"amount": 2, "currency": "divine"}) is None, "offline: rates unknown")
m.AX.fetch_leagues = lambda: list(NOW)

# a softcore answer that arrives after switching to Hardcore is dropped, not saved into Hardcore (numbers check)
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"})
a.pl_note = a.g_status = mock.MagicMock()
for start in (a._pl_fetch_prices, a._g_load_prices):
    a.vars["orb_prices"].set("{}")
    later = []
    a.after = lambda ms, fn=None, *x: later.append(fn) if fn else None
    start()                                               # the softcore answer is on its way...
    a.vars["league_mode"].set("Hardcore")
    a._league_changed()                                   # ...the player switches (its own answer not in yet)...
    later[0]()                                            # ...and the softcore answer lands
    check(a.vars["league"].get() == "HC Conquerors of Wraeclast" and a.vars["orb_prices"].get() == "{}",
          ("late softcore answer dropped", start.__name__, a.vars["league"].get()))
    a.after = lambda ms, fn=None, *x: fn() if fn else None
    a.vars["league_mode"].set("Softcore"); a._league_changed()

# net worth: a unique with no price found stays unpriced (not 0), and unique prices are forgotten on a switch
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"})
UNI = "Item Class: Rings\nRarity: Unique\nDoom Loop\nSapphire Ring\n--------\n"
snap = m.PR.nw_total([{"text": UNI}], m.PR.PriceBook(None), {"Doom Loop": None})
check(snap["priced"] == 0 and snap["unique_div"] == 0.0, "unique without a price isn't counted as priced")
a.nw_uniques = {"Doom Loop": 4.0}
a.vars["league_mode"].set("Hardcore"); a._league_changed()
check(a.nw_uniques == {}, "unique prices forgotten on a switch")
# a price book left from the other league isn't listed on the Prices page or used by My shop
a.book.league, a.book.prices = "Conquerors of Wraeclast", {"omen of light": 3.0}
check(not a._book_ok() and a._conv()({"amount": 1, "currency": "omen of light"}) is None, "other league's book unused")

# planner "Get live prices" and the trade search use the chosen league
a = app({"league": "", "league_mode": "Hardcore"})
fetched.clear()
a.pl_note = mock.MagicMock()
a._pl_fetch_prices()
check(fetched == ["HC Conquerors of Wraeclast"], ("planner prices from HC", fetched))
opened = []
import webbrowser
webbrowser.open = lambda u: opened.append(u)
a._trade_note = lambda *x: None
m.TR.load_stats = lambda *x: {"result": []}
m.TR.StatIndex = lambda *x: None
m.TR.build_query = lambda *x: ({"query": {}}, ["x"], [])
a.price_check([BASE + ROLLS[0]])
check(opened and "HC%20Conquerors%20of%20Wraeclast" in opened[0], ("trade search in HC", opened))

# a buyer whispering from the other league offers a switch; it never switches by itself
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"})
a.sales, a.sl_tree, a.sl_note, a.tabs = [], mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
a.vars["sale_alert"].set(False)
buy = {"item": "Doom Loop", "amount": "5", "currency": "divine", "league": "HC Conquerors of Wraeclast",
       "tab": "", "left": None, "top": None, "bulk": False}
a._log_event({"type": "whisper_in", "who": "Bob", "time": "2026/12/22 10:00:00", "buy": buy})
check(a.league_offer == "Hardcore" and a.vars["league_mode"].get() == "Softcore", "offer shown, no switch")
a._league_take_offer()
check(a.vars["league_mode"].get() == "Hardcore" and a.league_offer is None, "one click switches")
a._log_event({"type": "whisper_in", "who": "Bob", "time": "2026/12/22 10:01:00", "buy": buy})
check(a.league_offer is None, "same league: no offer")
a.vars["league_mode"].set("Softcore"); a._league_changed()
a._log_event({"type": "whisper_in", "who": "Bob", "time": "2026/12/22 10:02:00", "buy": buy})
a._league_skip_offer()
a._log_event({"type": "whisper_in", "who": "Bob", "time": "2026/12/22 10:03:00", "buy": buy})
check(a.league_offer is None and a.vars["league_mode"].get() == "Softcore", "not asked again after No")

# the Home banner (1 Divine = ..., League) is redrawn on a switch and shows the new league (owner's report 2026-12-22)
m.AX.fetch_rates = lambda lg: (20.0, 5.0) if lg.startswith("HC") else (10.0, 25.0)
m.AX.fetch_prices = lambda lg, *x: ({"chaos orb": 0.05, "divine orb": 1.0, "exalted orb": 0.01} if lg.startswith("HC")
                                    else {"chaos orb": 0.1, "divine orb": 1.0, "exalted orb": 0.004})
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore"}, sc_cache)
hero = mock.MagicMock(); hero.winfo_width.return_value = 1000; hero.cget.return_value = "150"
a.home_hero = hero
def chip_texts():
    return [c.kwargs.get("text") for c in hero.create_text.call_args_list]
a._home_hero()
check("Conquerors of Wraeclast" in chip_texts() and "250 Ex" in chip_texts(), ("softcore banner", chip_texts()))
hero.reset_mock(); hero.winfo_width.return_value = 1000; hero.cget.return_value = "150"
a.vars["league_mode"].set("Hardcore"); a._league_changed()
t = chip_texts()[-6:]                                     # the last drawing
check("HC Conquerors of Wraeclast" in t and "Conquerors of Wraeclast" not in t and "100 Ex" in t, ("HC banner", t))
# offline switch: the banner says unknown, not softcore's rate
a = app({"league": "Conquerors of Wraeclast", "league_mode": "Softcore", "prices_league": "Conquerors of Wraeclast"})
hero = mock.MagicMock(); hero.winfo_width.return_value = 1000; hero.cget.return_value = "150"
a.home_hero = hero
m.AX.fetch_leagues = down
a.vars["league_mode"].set("Hardcore"); a._league_changed()
t = [c.kwargs.get("text") for c in hero.create_text.call_args_list][-6:]
check("unknown" in t and "HC Conquerors of Wraeclast" in t and "298 Ex" not in t, ("offline banner", t))
m.AX.fetch_leagues = lambda: list(NOW)

m.CONFIG_FILE, m.PR.PriceBook = real_cfg, real_book
print(f"{ok} checks passed")
