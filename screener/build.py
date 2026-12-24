"""בונה את קובצי האתר מתוך מקור נתונים: public/data/screener.json + public/data/stocks/ID.json."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil
from zoneinfo import ZoneInfo

from . import indicators

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHART_BARS = 500  # כל ההיסטוריה, להרחקה בגרף


def clean(bars):
    """זורק נרות חסרים או לא הגיוניים (יש כאלה במקורות חינמיים)."""
    good = {}
    for b in bars:
        d, o, h, l, c, v = b
        if None in (o, h, l, c) or min(o, h, l, c) <= 0:
            continue
        good[d] = [d, o, max(o, h, c), min(o, l, c), c, v or 0]
    return fix_units([good[d] for d in sorted(good)])


def fix_units(bars):
    """Yahoo מדווח לפעמים בשקלים במקום באגורות (פי 100). מתקנים לאחור מהנר האחרון;
    תנועה אמיתית של פי 10 ביום לא קורית."""
    out, ref = [], bars[-1][4] if bars else None
    for d, *ohlc, v in reversed(bars):
        ohlc = [x * 100 if x * 10 < ref else x / 100 if x > ref * 10 else x for x in ohlc]
        o, h, l, c = ohlc
        out.append([d, o, max(o, h, c), min(o, l, c), c, v])
        ref = c
    return out[::-1]


def copy_web(out):
    """מעתיק את דפי האתר. לכתובת של כל קובץ JS/CSS נוספת גרסה לפי תוכנו, כדי שהדפדפן לא יציג קובץ ישן."""
    files = {f.name: f.read_bytes() for f in (ROOT / "web").iterdir()}
    for name, content in files.items():
        if name.endswith(".html"):
            text = content.decode()
            for asset, body in files.items():
                if asset.endswith((".js", ".css")):
                    text = text.replace(f'"{asset}"', f'"{asset}?v={hashlib.sha256(body).hexdigest()[:8]}"')
            content = text.encode()
        (out / name).write_bytes(content)


def build(stocks, out=ROOT / "public", source="", total=None, day_part=(None, 1.0)):
    """stocks: איטרטור של {"symbol", "name", "sector", "bars", "ratios"}."""
    out = pathlib.Path(out)
    shutil.rmtree(out, ignore_errors=True)
    (out / "data" / "stocks").mkdir(parents=True)
    copy_web(out)
    rows, skipped = [], []
    for s in stocks:
        bars = clean(s.get("bars") or [])
        if len(bars) < 2:
            skipped.append(s["symbol"])
            continue
        data, found = indicators.row(bars)
        if s.get("today") and s.get("prevClose") and bars[-1][0] == s["today"][0]:
            data["change"] = (data["price"] / s["prevClose"] - 1) * 100  # מול הסגירה הרשמית, גם אם חסר נר
        at = str(s.get("at") or "")
        data["time"] = at[11:16] if at[:10] == data["date"] else None  # שעת העסקה האחרונה בגלובס, שעון ישראל
        data["unreliable"] = bool(s.get("unreliable"))
        if data["unreliable"]:  # הקווים נשענים על היסטוריה שגויה
            data.update(onSupport=None, onSupportDist=None, onSupportHigh=None)
        if s.get("avgVolume"):  # ממוצע רבעוני מגלובס, אמין יותר מההיסטוריה החינמית
            data.update(avgVolume=s["avgVolume"], relVolume=data["volume"] / s["avgVolume"],
                        turnover=s["avgVolume"] * data["price"] / 100)
        if data["date"] == day_part[0] and data["relVolume"] is not None:
            data["relVolume"] /= day_part[1]  # באמצע היום משווים לחלק היחסי של היום, לא ליום מלא
        meta = {"symbol": s["symbol"], "name": s.get("name") or s["symbol"], "number": s.get("number"),
                "nameHe": s.get("nameHe"), "sector": s.get("sector"), "marketCap": None, **(s.get("ratios") or {})}
        rows.append({**meta, **data})
        offset = len(bars) - len(bars[-CHART_BARS:])
        for group in found.values():
            for ln in group:
                ln["start"] = max(0, ln["start"] - offset)
        name = re.sub(r"[^A-Za-z0-9.\-]", "_", s["symbol"])
        (out / "data" / "stocks" / f"{name}.json").write_text(
            json.dumps({**meta, **data, "lines": found, "bars": bars[-CHART_BARS:]}))
    now = dt.datetime.now(ZoneInfo("Asia/Jerusalem")).strftime("%Y-%m-%d %H:%M")
    (out / "data" / "screener.json").write_text(json.dumps(
        {"updated": now, "pricesAt": max((f"{r['date']} {r['time']}" for r in rows if r["time"]), default=None), "source": source, "total": total or len(rows) + len(skipped),
         "skipped": len(skipped), "rows": rows}, ensure_ascii=False))
    return rows, skipped
