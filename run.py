"""python run.py        -> מוריד נתונים ובונה את האתר ב-public/
python run.py 20     -> רק 20 המניות הראשונות (לבדיקה)

ההרצה הראשונה בכל יום מורידה היסטוריה ודוחות מ-Yahoo (ארוכה). ההרצות הבאות באותו יום
משתמשות בהם מ-cache/ ומורידות רק את המחירים מגלובס (קצרות)."""
import datetime as dt
import json
import pathlib
import sys
import time

import requests

from screener import build, fundamentals
from sources import globes, yahoo

CACHE = pathlib.Path(__file__).resolve().parent / "cache"
FACTS_DAYS = 7


def merge(history, meta):
    """היסטוריה מ-Yahoo + הנר של היום מגלובס. None אם שני המקורות לא מסכימים על המחיר."""
    bars = build.clean(history)
    if not meta["today"]:
        return bars
    day = meta["today"][0]
    past = [b for b in bars if b[0] < day]
    prev = meta["prevClose"]
    if past and prev and abs(past[-1][4] / prev - 1) > 0.25:
        return None
    return past + [meta["today"]]


def read(name, default):
    path = CACHE / name
    return json.loads(path.read_text()) if path.exists() else default


def write(name, data):
    CACHE.mkdir(exist_ok=True)
    (CACHE / name).write_text(json.dumps(data))


def update_history(session, listed, today):
    """{מספר נייר: {"symbol", "bars", "name", "dividends"}}, פעם אחת ביום לכל מניה. כישלון לא נשמר, וינוסה שוב."""
    saved = read("history.json", {})
    stocks = saved["stocks"] if saved.get("day") == today else {}
    mapping = yahoo.load_map()
    todo = [m for m in listed if m["number"] not in stocks]
    try:
        for n, meta in enumerate(todo, 1):
            num = meta["number"]
            try:
                if num not in mapping:
                    mapping[num] = yahoo.find_symbol(session, num, meta["name"])
                symbol = mapping[num]
                bars, extra = yahoo.chart(session, symbol, events="div") if symbol else ([], {})
                stocks[num] = {"symbol": symbol, "bars": bars, **extra}
            except yahoo.Blocked:
                raise
            except Exception as e:
                print(f"{num} {meta['name']}: {e}", flush=True)
            if n % 50 == 0:
                print(f"{n}/{len(todo)}", flush=True)
    finally:
        yahoo.save_map(mapping)
        write("history.json", {"day": today, "stocks": stocks})
    return stocks


def update_facts(session, symbols, today):
    """דוחות מכל חברה, פעם בשבוע."""
    facts = read("facts.json", {})
    old = (dt.date.fromisoformat(today) - dt.timedelta(days=FACTS_DAYS)).isoformat()
    try:
        for symbol in symbols:
            if facts.get(symbol, {}).get("fetched", "") > old:
                continue
            try:
                facts[symbol] = {"fetched": today, **yahoo.facts(session, symbol)}
            except yahoo.Blocked:
                raise
            except Exception as e:
                print(f"{symbol} facts: {e}", flush=True)
    finally:
        write("facts.json", facts)
    return facts


def update_rates(session, facts, today):
    """שערי המטבעות שבהם החברות מדווחות, פעם ביום."""
    saved = read("rates.json", {})
    rates = saved["rates"] if saved.get("day") == today else {}
    needed = {v[1] for f in facts.values() for v in f.values() if isinstance(v, list)}
    for currency in needed - set(rates):
        try:
            rates[currency] = yahoo.rate(session, currency)
        except yahoo.Blocked:
            raise
        except Exception as e:
            print(f"{currency}: {e}", flush=True)
    write("rates.json", {"day": today, "rates": rates})
    return rates


def collect(listed, history, facts, rates, report):
    for meta in listed:
        h = history.get(meta["number"]) or {"symbol": None, "bars": []}
        symbol = h["symbol"]
        bars = merge(h["bars"], meta) if symbol else []
        if bars is None:
            report["mismatch"].append(meta["name"])
            bars = []
        ratios = fundamentals.ratios(facts.get(symbol), rates, h.get("dividends"), bars[-1][4], bars[-1][0]) if bars else {}
        yield {**meta, "name": h.get("name") or meta["name"],  # בגלובס השמות קטועים
               "symbol": symbol[:-3] if symbol else meta["number"], "bars": bars, "ratios": ratios}


def main(limit=None):
    session, started = requests.Session(), time.monotonic()
    today = dt.datetime.now(yahoo.IL).date().isoformat()
    listed = globes.stocks(session)[:limit]
    history = update_history(session, listed, today)
    facts = update_facts(session, [h["symbol"] for h in history.values() if h["symbol"] and h["bars"]], today)
    rates = update_rates(session, facts, today)
    if len(history) < len(listed) * 0.9:
        raise SystemExit(f"רק {len(history)} מתוך {len(listed)} מניות נמשכו; האתר לא מוחלף")
    # אחרי משיכה ארוכה המחירים כבר ישנים, אז מושכים אותם שוב לפני הבנייה
    fresh = globes.stocks(session)[:limit] if time.monotonic() - started > 180 else listed
    report = {"mismatch": []}
    rows, skipped = build.build(collect(fresh, history, facts, rates, report), day_part=globes.day_part(fresh),
                                source="Globes, Yahoo Finance", total=len(fresh))
    print(f"בבורסה: {len(fresh)} | באתר: {len(rows)} | בלי נתונים: {len(skipped)} | "
          f"אי-התאמה בין מקורות: {len(report['mismatch'])} {report['mismatch'][:10]}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
