import json
import re
import datetime as dt
import math

from screener import build, indicators, lines


def day(i):
    return (dt.date(2025, 1, 1) + dt.timedelta(days=i)).isoformat()


def wave(n=220, slope=0.2):
    """מחיר שעולה ונוגע כל 30 ימים בקו תמיכה 100 + slope*i."""
    out = []
    for i in range(n):
        low = 100 + slope * i + 6 * abs(math.sin(math.pi * i / 30))
        out.append([day(i), low + 1, low + 2, low, low + 1.5, 1000])
    return out


def test_support_line_is_found():
    best = lines.find(wave(), 1)[0]
    assert abs(best["slope"] - 0.2) < 0.02 and abs(best["end"] - (100 + 0.2 * 219)) < 2


def test_resistance_above_support():
    assert lines.find(wave(), -1)[0]["end"] > lines.find(wave(), 1)[0]["end"]


def test_short_history_has_no_line_and_no_sma200():
    data, found = indicators.row(wave(40))
    assert found == {"support": [], "resistance": []} and data["sma200"] is None


def test_status():
    assert [lines.status(100 + x, 100, 1, 1) for x in (5, 2, 0, -2, -5)] == [2, 1, 0, -1, -2]


def test_hammer():
    assert "Hammer" in indicators.candles([[day(0), 10, 11, 9, 10, 1], [day(1), 10, 10.25, 9, 10.2, 1]])


def test_clean_drops_empty_candles():
    assert len(build.clean([[day(0), None, 1, 1, 1, 0], [day(1), 1, 2, 1, 2, None]])) == 1


def test_build_writes_site(tmp_path):
    rows, skipped = build.build([{"symbol": "AAA", "bars": wave()}, {"symbol": "BBB", "bars": []}], tmp_path / "p")
    assert len(rows) == 1 and skipped == ["BBB"]
    assert (tmp_path / "p" / "data" / "stocks" / "AAA.json").exists() and (tmp_path / "p" / "index.html").exists()


def test_isin():
    from sources import yahoo
    assert yahoo.isin("604611") == "IL0006046119" and yahoo.isin("629014") == "IL0006290147"


def test_today_candle_replaces_yahoo_and_mismatch_is_rejected():
    import run
    history = [["2026-12-22", 10, 11, 9, 10, 1], ["2026-12-23", 1, 1, 1, 1, 1]]
    meta = {"today": ["2026-12-23", 10, 12, 10, 11, 5], "prevClose": 10}
    assert run.merge(history, meta)[-1] == meta["today"]
    assert run.merge(history, {**meta, "prevClose": 1000}) is None


def test_shekel_days_are_converted_to_agorot():
    bars = [[day(0), 9.9, 10, 9.8, 9.9, 1], [day(1), 1000, 1010, 990, 1000, 1], [day(2), 10.1, 10.2, 10, 10.1, 1],
            [day(3), 1020, 1030, 1000, 1020, 1]]
    assert [round(b[4]) for b in build.clean(bars)] == [990, 1000, 1010, 1020]


def test_on_support():
    from screener import support
    bars = [[day(i), 106, 108, 104, 106, 1000] for i in range(100)]
    bars[50] = [day(50), 102, 103, 100.2, 102, 1000]
    bars[-1] = [day(99), 100.4, 101, 99, 100.9, 1000]
    line = {"start": 0, "slope": 0.0, "end": 100.0}
    kind, dist, _ = support.on_support(bars, [line], [])
    assert kind == "horizontal" and round(dist, 1) == 0.9
    other = {"start": 80, "slope": 0.0, "end": 120.0}  # קו אחר שלא עומד בתנאים לא משפיע על המרחק
    assert support.on_support(bars, [other, line], [])[1] == dist
    assert support.on_support(bars, [{**line, "start": 60}], []) is None  # קצר מ-60
    bars[-1] = [day(99), 106, 108, 104, 107, 1000]
    assert support.on_support(bars, [line], []) is None


def test_line_follows_bodies_not_wicks():
    bars = wave()
    for i in (45, 100, 160):
        bars[i][3] -= 15  # פתיל ארוך לא מזיז את הקו
    assert abs(lines.find(bars, 1)[0]["end"] - lines.find(wave(), 1)[0]["end"]) < 1


def test_flat_and_illiquid_stock_does_not_break():
    assert lines.find([[day(i), 10, 10, 10, 10, 0] for i in range(220)], 1) == []
    lines.find([[day(i), 10, 10 + (i % 50 == 0), 10, 10, 0] for i in range(220)], 1)


def test_nearest_support_line_is_reported(monkeypatch):
    far, near = ({"start": 0, "slope": 0, "end": e, "touches": 2, "status": st, "confidence": c}
                 for e, st, c in ((60, 2, 0.9), (143, 1, 0.3)))
    monkeypatch.setattr(lines, "find", lambda bars, side: [far, near] if side == 1 else [])
    data, _ = indicators.row(wave())
    assert data["supportStatus"] == 1 and abs(data["supportDist"]) < 6


def test_relative_volume_midday(tmp_path):
    bars = wave()
    stock = {"symbol": "AAA", "bars": bars, "avgVolume": 2000}
    half = build.build([stock], tmp_path / "a", day_part=(bars[-1][0], 0.5))[0][0]
    old = build.build([stock], tmp_path / "b", day_part=("2030-01-01", 0.5))[0][0]
    assert half["relVolume"] == 1 and old["relVolume"] == 0.5


def test_day_part():
    from sources import globes
    part = lambda *a: globes.day_part([{"at": dt.datetime(2026, 12, *a)}, {"at": None}])[1]
    assert part(23, 17, 25) == 1 and part(25, 14, 0) == 1 and 0.49 < part(23, 13, 42) < 0.51


def test_latest_report_wins_and_stale_is_dropped():
    from sources import yahoo
    point = lambda d, n, c="USD": {"asOfDate": d, "currencyCode": c, "reportedValue": {"raw": n}}
    data = {"timeseries": {"result": [
        {"meta": {}, "timestamp": [1], "annualNetIncomeCommonStockholders": [point("2025-12-31", 5)]},
        {"trailingNetIncomeCommonStockholders": [None, point("2025-12-31", 6)]},
        {"quarterlyOrdinarySharesNumber": [point("2026-06-30", 7)], "annualOrdinarySharesNumber": [point("2025-12-31", 1)]}]}}
    facts = yahoo.parse_facts(data, dt.date(2026, 12, 1))
    assert facts["income"] == [6, "USD"] and facts["shares"][0] == 7 and facts["debt"] is None
    assert yahoo.parse_facts(data, dt.date(2029, 1, 1))["shares"] is None


def test_ratios_convert_currency():
    from screener import fundamentals
    facts = {"shares": [1000, "ILS"], "income": [100, "USD"], "equity": [500, "USD"], "debt": [250, "USD"], "revenue": None}
    r = fundamentals.ratios(facts, {"USD": 3.0, "ILS": 1.0}, [["2026-06-01", 30], ["2025-01-01", 99]], 600, "2026-12-23")
    assert (r["marketCap"], r["pe"], r["pb"], r["roe"], r["debtEq"], r["divYield"]) == (6000, 20, 4, 20, 0.5, 5)
    loss = fundamentals.ratios({**facts, "income": [-1, "USD"], "equity": [-5, "USD"]}, {"USD": 3.0}, [], 600, "2026-12-23")
    assert loss["pe"] is loss["pb"] is loss["roe"] is loss["divYield"] is None
    assert fundamentals.ratios(facts, {}, [], 600, "2026-12-23")["pe"] is None  # אין שער חליפין


def test_second_run_of_the_day_uses_cache(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "CACHE", tmp_path)
    monkeypatch.setattr(run.yahoo, "load_map", lambda: {"1": "A.TA"})
    monkeypatch.setattr(run.yahoo, "save_map", lambda m: None)
    calls = []
    monkeypatch.setattr(run.yahoo, "chart", lambda *a, **k: calls.append(1) or (wave(5), {"name": "A", "dividends": []}))
    listed = [{"number": "1", "name": "A"}]
    for today in ("2026-12-23", "2026-12-23", "2026-12-24"):
        run.update_history(None, listed, today)
    assert len(calls) == 2


def test_next_update():
    from next_run import wait
    at = lambda d, h, m: dt.datetime(2026, 12, d, h, m)
    assert wait(at(24, 12, 0)) == 13 * 60 + 1 and wait(at(24, 12, 0), ok=False) == 45 * 60 + 1
    assert wait(at(24, 8, 20)) == 2 * 3600 + 1        # לפני הפתיחה: עד 10:20
    assert wait(at(24, 17, 45)) == 5 * 60 + 1         # עדכון אחרון עם מחירי הסגירה
    assert wait(at(24, 17, 51)) is None and wait(at(25, 14, 30)) is None
    assert wait(at(26, 12, 0)) is None and wait(at(24, 5, 0)) is None


def test_missing_previous_day_is_found_and_filled():
    import run
    bar = lambda d, c: [d, c, c, c, c, 10]
    history = {n: {"symbol": "A.TA", "bars": [bar("2026-12-21", 99), bar("2026-12-22", 100)], "tries": run.RETRIES} for n in ("1", "2")}
    meta = lambda n, prev: {"number": n, "prevClose": prev, "today": bar("2026-12-24", 104)}
    listed = [meta("1", 103), meta("2", 100)]  # 2 כבר נבדקה שוב ולא נסחרה אתמול
    assert run.missing_day(listed, history, {}, "2026-12-24", "2026-12-23") == ["1"]
    saved = {"1": {"2026-12-23": bar("2026-12-23", 103)}}
    assert run.missing_day(listed, history, saved, "2026-12-24", "2026-12-23") == []
    assert [b[0][-2:] for b in run.merge(history["1"]["bars"], listed[0], saved["1"])] == ["21", "22", "23", "24"]


def test_change_uses_official_previous_close(tmp_path):
    bars = wave()
    stock = {"symbol": "AAA", "bars": bars, "today": bars[-1], "prevClose": bars[-1][4] / 1.02}
    assert abs(build.build([stock], tmp_path / "a")[0][0]["change"] - 2) < 1e-9


def test_candles_are_kept_for_ten_days(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "CACHE", tmp_path)
    for i in range(12):
        saved = run.save_candles([{"number": "1", "today": [day(i), 1, 1, 1, 1, 1]}])
    assert sorted(saved["1"]) == [day(i) for i in range(2, 12)]


def test_candle_time_is_shown_only_for_its_own_day(tmp_path):
    bars = wave()
    stock = lambda name, day_: {"symbol": name, "bars": bars, "at": f"{day_} 15:07:00"}
    rows, _ = build.build([stock("A", bars[-1][0]), stock("B", "2030-01-01")], tmp_path / "a")
    assert [r["time"] for r in rows] == ["15:07", None]
    assert json.loads((tmp_path / "a/data/screener.json").read_text())["pricesAt"] == bars[-1][0] + " 15:07"


def test_pages_load_versioned_files(tmp_path):
    build.copy_web(tmp_path)
    for page in ("index.html", "stock.html"):
        links = re.findall(r'(?:src|href)="([\w.]+\.(?:js|css))(\?v=\w{8})?"', (tmp_path / page).read_text())
        assert len(links) >= 3 and all(version for _, version in links)


def test_shekel_series_without_trade_today_becomes_agorot():
    import run
    history = [["2026-12-22", 5.2, 5.3, 5.1, 5.2, 0], ["2026-12-23", 5.29, 5.29, 5.29, 5.292, 0]]
    bars = run.merge(history, {"today": None, "prevClose": 529.2})
    assert abs(bars[-1][4] - 529.2) < 0.01 and abs(bars[0][4] - 520) < 0.01


def test_small_move_is_still_noticed_as_missing_day():
    import run
    h = {"1": {"symbol": "A.TA", "bars": [["2026-12-22", 756, 757, 755, 756.3, 9]]}}
    listed = [{"number": "1", "prevClose": 756.1, "today": None}]
    assert run.missing_day(listed, h, {}, "2026-12-24", "2026-12-23") == ["1"]
    h["1"]["tries"] = run.RETRIES
    assert run.missing_day(listed, h, {}, "2026-12-24", "2026-12-23") == []


def test_wrong_history_is_flagged_but_dividend_is_not(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "CACHE", tmp_path)
    bar = lambda d, c: [d, c, c, c, c, 9]
    h = {"1": {"symbol": "A", "bars": [bar("2026-12-23", 622.8)]},
         "2": {"symbol": "B", "bars": [bar("2026-12-23", 1000)], "dividends": [["2026-12-24", 80.0]]}}
    listed = [{"number": "1", "prevClose": 769.1, "today": None}, {"number": "2", "prevClose": 920, "today": None}]
    assert list(run.find_unreliable(listed, h, {}, "2026-12-24", "2026-12-23")) == ["1"]
    later = [{"number": "1", "prevClose": 758, "today": None}]
    h["1"]["bars"].append(bar("2026-12-24", 758))
    assert list(run.find_unreliable(later, h, {}, "2026-12-25", "2026-12-24")) == ["1"]  # הקטע השגוי עדיין שם
    h["1"]["bars"][0] = bar("2026-12-23", 769)
    assert run.find_unreliable(later, h, {}, "2026-12-25", "2026-12-24") == {}


def test_corrected_symbol_is_fetched_again_the_same_day(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "CACHE", tmp_path)
    monkeypatch.setattr(run.yahoo, "load_map", lambda: {"1": "ORA.TA", "2": None})
    monkeypatch.setattr(run.yahoo, "save_map", lambda m: None)
    asked = []
    monkeypatch.setattr(run.yahoo, "chart", lambda s, symbol, events="": asked.append(symbol) or ([[1]], {}))
    run.write("history.json", {"day": "d", "stocks": {n: {"symbol": None, "bars": []} for n in "12"}})
    run.update_history(None, [{"number": "1", "name": "a"}, {"number": "2", "name": "b"}], "d")
    assert asked == ["ORA.TA"]
