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


def test_latest_share_count_and_stale_report():
    from sources import yahoo
    point = lambda d, n: {"asOfDate": d, "reportedValue": {"raw": n}}
    data = {"timeseries": {"result": [{"meta": {}, "annualOrdinarySharesNumber": [point("2025-12-31", 5)]},
                                      {"meta": {}, "quarterlyOrdinarySharesNumber": [None, point("2026-06-30", 7)]}]}}
    assert yahoo.parse_shares(data, dt.date(2026, 12, 1)) == 7
    assert yahoo.parse_shares(data, dt.date(2029, 1, 1)) is None
