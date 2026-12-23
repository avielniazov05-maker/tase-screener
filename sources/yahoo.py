"""היסטוריה יומית מ-Yahoo, והתאמה ממספר נייר (ISIN) לסימול Yahoo."""
import datetime as dt
import json
import pathlib
import time
from zoneinfo import ZoneInfo

IL = ZoneInfo("Asia/Jerusalem")
UA = {"User-Agent": "Mozilla/5.0"}
MAP = pathlib.Path(__file__).with_name("symbols.json")


class Blocked(Exception):
    pass


def isin(number):
    """IL + מספר הנייר ב-9 ספרות + ספרת ביקורת."""
    body = "IL" + str(number).zfill(9)
    digits = "".join(str(int(c, 36)) for c in body)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 == 0 else 1)
        total += n // 10 + n % 10
    return body + str((10 - total % 10) % 10)


def _get(session, url, delay=1.0, **params):
    for attempt in range(3):
        time.sleep(delay + 20 * attempt)
        r = session.get(url, params=params, headers=UA, timeout=30)
        if r.status_code != 429:
            return r
    raise Blocked("Yahoo החזיר 429")


def find_symbol(session, number, name):
    """סימול ת"א (XXX.TA) או None. לניירות דואליים החיפוש מחזיר את ארה"ב, אז מנסים את אותו סימול עם .TA."""
    r = _get(session, "https://query2.finance.yahoo.com/v1/finance/search",
             q=isin(number), quotesCount=6, newsCount=0)
    r.raise_for_status()
    quotes = r.json().get("quotes", [])
    for q in quotes:
        if q.get("symbol", "").endswith(".TA"):
            return q["symbol"]
    for q in quotes:
        guess = q["symbol"].split(".")[0] + ".TA"
        if history(session, guess):
            return guess
    return None


def parse(payload):
    res = payload["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    return [[dt.datetime.fromtimestamp(t, IL).date().isoformat(), *row]
            for t, *row in zip(res.get("timestamp", []), q.get("open", []), q.get("high", []),
                               q.get("low", []), q.get("close", []), q.get("volume", []))]


def history(session, symbol):
    r = _get(session, f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
             range="2y", interval="1d")
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return parse(r.json())


def load_map():
    return json.loads(MAP.read_text()) if MAP.exists() else {}


def save_map(m):
    MAP.write_text(json.dumps(m, indent=0, sort_keys=True))
