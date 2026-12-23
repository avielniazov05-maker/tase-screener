"""רשימת כל המניות בת"א ונתוני היום, משירות הנתונים הפתוח של גלובס (financial.asmx)."""
import datetime as dt
import time
import xml.etree.ElementTree as ET

URL = "https://www.globes.co.il/data/webservices/financial.asmx"
NS = "{http://financial.globes.co.il/}"

SECTORS = {
    'נדל"ן ובינוי': "Real Estate & Construction", "תוכנה ואינטרנט": "Software & Internet", "מסחר": "Retail & Trade",
    "שרותים": "Services", "ביטחוניות": "Defense", "מסחר ושרותים": "Trade & Services",
    "חיפושי נפט וגז": "Oil & Gas Exploration", "השקעה ואחזקות": "Holdings", "ביוטכנולוגיה": "Biotech",
    "כימיה, גומי ופלסטיק": "Chemicals & Plastics", "מזון": "Food", "שירותים פיננסיים": "Financial Services",
    "אנרגיה מתחדשת": "Renewable Energy", "מתכת": "Metals", "מימון והלואות": "Credit & Lending",
    "אלקטרוניקה ואופטיקה": "Electronics & Optics", "קלינטק": "Cleantech", "חברות מעטפת": "Shell Companies",
    "שרותי מידע": "Information Services", "השקעות בהייטק": "Tech Investments", "אנרגיה": "Energy",
    "ביטוח": "Insurance", "השקעות במדעי החיים": "Life Science Investments", "מלונאות ותיירות": "Hotels & Tourism",
    "רובוטיקה ותלת מימד": "Robotics & 3D", "בנקים": "Banks", "עץ, נייר ודפוס": "Wood, Paper & Print",
    "פודטק": "Foodtech", "מכשור רפואי": "Medical Devices", "חברות תקשורת ומדיה": "Media & Communications",
    "מוליכים למחצה": "Semiconductors", "חשמל": "Electricity", "פארמה": "Pharma",
    "ציוד תקשורת": "Communication Equipment", "אופנה והלבשה": "Fashion & Apparel", "קנאביס": "Cannabis",
}


def _get(session, path, **params):
    time.sleep(1.0)
    r = session.get(f"{URL}/{path}", params=params, headers={"User-Agent": "Mozilla/5.0"}, timeout=90)
    r.raise_for_status()
    return ET.fromstring(r.content)


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse(e):
    f = {c.tag.replace(NS, ""): (c.text or "").strip() for c in e}
    sector = f.get("industry_sector") or None
    try:
        at = dt.datetime.strptime(f.get("timestamp", ""), "%b %d %Y %I:%M%p")
        day = at.date().isoformat()
    except ValueError:
        at = day = None
    o, h, l, c = (number(f.get(k)) for k in ("openPrice", "high", "low", "last"))
    volume = number(f.get("totVol")) or 0
    return {
        "number": f["symbol"], "name": " ".join(f.get("name_en", "").split()) or f["symbol"],
        "nameHe": f.get("name_he"), "sector": SECTORS.get(sector, sector),
        "avgVolume": number(f.get("AverageQuarterTotVol")),
        "prevClose": number(f.get("prevClose")), "last": c, "at": at,
        # נר של היום רק אם היה מסחר
        "today": [day, o, h, l, c, volume] if day and volume and None not in (o, h, l, c) else None,
    }


def day_part(listed):
    """(תאריך, איזה חלק מיום המסחר עבר), לפי העסקה המאוחרת ביותר ולכן כולל את העיכוב של המקור.
    מסחר מ-10:00 עד 17:25, ובשישי עד 14:00. לא מדויק בימים מקוצרים אחרים."""
    at = max((s["at"] for s in listed if s["at"]), default=None)
    if not at:
        return None, 1.0
    end = 14 * 60 if at.weekday() == 4 else 17 * 60 + 25
    return at.date().isoformat(), min(1.0, max(0.05, (at.hour * 60 + at.minute - 600) / (end - 600)))


def stocks(session):
    """כל המניות עם מחיר. חוזים ופריטים בלי מסחר מסוננים."""
    numbers = [e.findtext(NS + "symbol") for e in _get(session, "listByType", exchange="tase", type="stock")]
    out = []
    for i in range(0, len(numbers), 50):
        for e in _get(session, "listBySymbol", exchange="tase", symbols=",".join(numbers[i:i + 50])):
            s = parse(e)
            if s["last"] and not (s["sector"] or "").startswith('ת"א'):
                out.append(s)
    return out
