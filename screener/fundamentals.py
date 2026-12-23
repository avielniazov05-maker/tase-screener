"""מכפילים מהדוחות. כל הסכומים בש"ח. None = חסר נתון או שהמכפיל חסר משמעות (הפסד, הון שלילי)."""
import datetime as dt


def ratios(facts, rates, dividends, price, day):
    """facts: {"income": [סכום, מטבע], ...}. price באגורות, dividends: [[תאריך, אגורות למניה]]."""
    def ils(name):
        item = (facts or {}).get(name)
        return item[0] * rates[item[1]] if item and item[1] in rates else None

    shares = (facts or {}).get("shares")
    cap = shares[0] * price / 100 if shares and shares[0] else None
    income, equity, debt = ils("income"), ils("equity"), ils("debt")
    good_equity = equity is not None and equity > 0
    year_ago = (dt.date.fromisoformat(day) - dt.timedelta(days=365)).isoformat()
    paid = sum(amount for date, amount in dividends or [] if year_ago < date <= day)
    return {
        "marketCap": cap, "income": income, "revenue": ils("revenue"),
        "pe": cap / income if cap and income is not None and income > 0 else None,
        "pb": cap / equity if cap and good_equity else None,
        "roe": income / equity * 100 if good_equity and income is not None else None,
        "debtEq": debt / equity if good_equity and debt is not None else None,
        "divYield": paid / price * 100 if paid else None,
    }
