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
RETRIES = 2
TOLERANCE = 0.03
BENCHMARK = "LUMI.TA"  # נסחרת בכל יום מסחר


def merge(history, meta, saved=None):
    """היסטוריה מ-Yahoo + הנר של היום מגלובס. None אם שני המקורות לא מסכימים על המחיר.
    saved: נרות שנשמרו מגלובס בימים קודמים, לימים שחסרים ב-Yahoo."""
    bars = build.clean(history)
    if bars and saved:
        have = {b[0] for b in bars}
        bars = sorted(bars + [b for d, b in saved.items() if d not in have and d > bars[0][0]])
    prev = meta["prevClose"]
    if bars and prev:  # כל הסדרה בשקלים במקום באגורות (או להפך): משווים לסגירה בגלובס
        ratio = prev / bars[-1][4]
        scale = 100 if 60 < ratio < 160 else 0.01 if 1 / 160 < ratio < 1 / 60 else 1
        if scale != 1:
            bars = [[d, *(x * scale for x in ohlc), v] for d, *ohlc, v in bars]
    if not meta["today"]:
        return bars
    day = meta["today"][0]
    past = [b for b in bars if b[0] < day]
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
    todo = [m for m in listed if m["number"] not in stocks  # או שהסימול תוקן, או שלא הגיעו נתונים
            or mapping.get(m["number"]) and (stocks[m["number"]]["symbol"] != mapping[m["number"]]
                                             or not stocks[m["number"]]["bars"])]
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


def save_candles(listed):
    """שומר את הנר של היום מגלובס (העדכון האחרון אחרי הסגירה קובע). {מספר נייר: {תאריך: נר}}, 10 ימים."""
    candles = read("candles.json", {})
    for meta in listed:
        if meta["today"]:
            mine = candles.setdefault(meta["number"], {})
            mine[meta["today"][0]] = meta["today"]
            for old in sorted(mine)[:-10]:
                del mine[old]
    write("candles.json", candles)
    return candles


def missing_day(listed, history, candles, market_day, prev_day):
    """מניות שהנר של יום המסחר הקודם חסר להן. אם גם הסגירה זהה לגלובס, אולי פשוט לא היה מסחר,
    ולכן מנסים רק RETRIES פעמים ביום."""
    out = []
    for meta in listed:
        h = history.get(meta["number"])
        if not (h and h["symbol"] and h["bars"] and meta["prevClose"]):
            continue
        past = [b for b in merge(h["bars"], {**meta, "today": None}, candles.get(meta["number"])) if b[0] < market_day]
        if past and past[-1][0] < prev_day and (abs(past[-1][4] / meta["prevClose"] - 1) > 0.0005
                                                or h.get("tries", 0) < RETRIES):
            out.append(meta["number"])
    return out


def explained(close, official, dividends, day):
    """האם הסגירה תואמת לגלובס. ביום האקס גלובס מציג שער בסיס אחרי דיבידנד, וזה תקין."""
    paid = sum(v for d, v in dividends or [] if d == day)
    return any(abs((close - x) / official - 1) <= TOLERANCE for x in (0, paid, paid * 100))


def find_unreliable(listed, history, candles, market_day, prev_day):
    """מניות שההיסטוריה שלהן ב-Yahoo סותרת את הסגירה בגלובס. הסתירה נשמרת, כי הקטע השגוי נשאר
    בהיסטוריה גם בימים הבאים, ונמחקת רק כש-Yahoo מתקן."""
    known = read("mismatch.json", {})
    for meta in listed:
        num, h = meta["number"], history.get(meta["number"])
        if not (h and h["symbol"] and h["bars"]):
            continue
        bars = {b[0]: b[4] for b in merge(h["bars"], {**meta, "today": None}, candles.get(num))}
        fits = lambda day, close, ex: day not in bars or explained(bars[day], close, h.get("dividends"), ex)
        if prev_day in bars and meta["prevClose"] and not fits(prev_day, meta["prevClose"], market_day):
            known[num] = [prev_day, meta["prevClose"], market_day]
        elif num in known and (known[num][0] not in bars or fits(*known[num])):
            del known[num]
    write("mismatch.json", known)
    return known


def repair_history(session, listed, history, candles, today):
    """Yahoo מפרסם לפעמים את יום המסחר הקודם באיחור. בודקים לפי לאומי אם הוא כבר קיים, ומושכים שוב מי שחסר לו."""
    market_day = globes.day_part(listed)[0]
    if not market_day:
        return history, {}
    prev_day = max((b[0] for b in build.clean(yahoo.history(session, BENCHMARK)) if b[0] < market_day), default="")
    todo = missing_day(listed, history, candles, market_day, prev_day)
    if todo:
        print(f"חסר הנר של {prev_day} ב-{len(todo)} מניות, מושך שוב", flush=True)
    try:
        for num in todo:
            try:
                bars, extra = yahoo.chart(session, history[num]["symbol"], events="div")
                if bars:
                    history[num] = {"symbol": history[num]["symbol"], "bars": bars, **extra,
                                    "tries": history[num].get("tries", 0) + 1}
            except yahoo.Blocked:
                raise
            except Exception as e:
                print(f"{num}: {e}", flush=True)
    finally:
        write("history.json", {"day": today, "stocks": history})
    return history, find_unreliable(listed, history, candles, market_day, prev_day)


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


def collect(listed, history, candles, facts, rates, report, unreliable=()):
    for meta in listed:
        h = history.get(meta["number"]) or {"symbol": None, "bars": []}
        symbol = h["symbol"]
        bars = merge(h["bars"], meta, candles.get(meta["number"])) if symbol else []
        if bars is None:
            report["mismatch"].append(meta["name"])
            bars = []
        ratios = fundamentals.ratios(facts.get(symbol), rates, h.get("dividends"), bars[-1][4], bars[-1][0]) if bars else {}
        yield {**meta, "name": h.get("name") or meta["name"],  # בגלובס השמות קטועים
               "symbol": symbol[:-3] if symbol else meta["number"], "bars": bars, "ratios": ratios,
               "unreliable": meta["number"] in unreliable}


def main(limit=None):
    session, started = requests.Session(), time.monotonic()
    today = dt.datetime.now(yahoo.IL).date().isoformat()
    listed = globes.stocks(session)[:limit]
    history = update_history(session, listed, today)
    history, unreliable = repair_history(session, listed, history, save_candles(listed), today)
    facts = update_facts(session, [h["symbol"] for h in history.values() if h["symbol"] and h["bars"]], today)
    rates = update_rates(session, facts, today)
    if len(history) < len(listed) * 0.9:
        raise SystemExit(f"רק {len(history)} מתוך {len(listed)} מניות נמשכו; האתר לא מוחלף")
    # אחרי משיכה ארוכה המחירים כבר ישנים, אז מושכים אותם שוב לפני הבנייה
    fresh = globes.stocks(session)[:limit] if time.monotonic() - started > 180 else listed
    report = {"mismatch": []}
    rows, skipped = build.build(collect(fresh, history, save_candles(fresh), facts, rates, report, unreliable), day_part=globes.day_part(fresh),
                                source="Globes, Yahoo Finance", total=len(fresh))
    print(f"בבורסה: {len(fresh)} | באתר: {len(rows)} | בלי נתונים: {len(skipped)} | "
          f"אי-התאמה בין מקורות: {len(report['mismatch'])} {report['mismatch'][:10]} | היסטוריה לא אמינה: {len(unreliable)}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
