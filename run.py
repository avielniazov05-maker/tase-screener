"""python run.py        -> מוריד נתונים ובונה את האתר ב-public/
python run.py 20     -> רק 20 המניות הראשונות (לבדיקה)"""
import sys

import requests

from screener import build
from sources import globes, yahoo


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


def market_cap(session, symbol, price, shares):
    """בש"ח: מספר המניות מהדוח האחרון כפול המחיר (באגורות). None אם אין דוח.
    מספרי המניות בגלובס לא בשימוש: רבים מהם לא עודכנו מאז 2019."""
    if symbol not in shares:
        try:
            shares[symbol] = yahoo.shares(session, symbol)
        except yahoo.Blocked:
            raise
        except Exception as e:
            print(f"{symbol} shares: {e}", flush=True)
            return None
    return shares[symbol] * price / 100 if shares[symbol] else None


def collect(session, listed, report):
    mapping, shares = yahoo.load_map(), yahoo.load_shares()
    try:
        for n, meta in enumerate(listed, 1):
            num = meta["number"]
            try:
                if num not in mapping:
                    mapping[num] = yahoo.find_symbol(session, num, meta["name"])
                symbol = mapping[num]
                history, name = yahoo.chart(session, symbol) if symbol else ([], None)
                bars = merge(history, meta) if symbol else []
                if name:
                    meta = {**meta, "name": name}  # בגלובס השמות קטועים
                if bars:
                    meta = {**meta, "marketCap": market_cap(session, symbol, bars[-1][4], shares)}
            except yahoo.Blocked:
                raise
            except Exception as e:
                print(f"{num} {meta['name']}: {e}", flush=True)
                symbol, bars = None, []
            if bars is None:
                report["mismatch"].append(meta["name"])
                bars = []
            if n % 50 == 0:
                print(f"{n}/{len(listed)}", flush=True)
                yahoo.save_map(mapping)
            yield {**meta, "symbol": symbol[:-3] if symbol else num, "bars": bars}
    finally:
        yahoo.save_map(mapping)
        yahoo.save_shares(shares)


def main(limit=None):
    session = requests.Session()
    listed = globes.stocks(session)[:limit]
    report = {"mismatch": []}
    rows, skipped = build.build(collect(session, listed, report), day_part=globes.day_part(listed), source="Globes, Yahoo Finance", total=len(listed))
    print(f"בבורסה: {len(listed)} | באתר: {len(rows)} | בלי נתונים: {len(skipped)} | "
          f"אי-התאמה בין מקורות: {len(report['mismatch'])} {report['mismatch'][:10]}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
