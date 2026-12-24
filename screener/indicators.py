"""הנתונים שמוצגים ומסוננים בטבלה. None = אין מספיק היסטוריה, לא ממציאים."""
from . import lines, support
from .lines import O, H, L, C, V


def sma(bars, n):
    return sum(b[C] for b in bars[-n:]) / n if len(bars) >= n else None


def rsi(bars, n=14):
    """RSI בהחלקת Wilder."""
    if len(bars) <= n:
        return None
    d = [b[C] - a[C] for a, b in zip(bars, bars[1:])]
    up = sum(max(x, 0) for x in d[:n]) / n
    down = sum(max(-x, 0) for x in d[:n]) / n
    for x in d[n:]:
        up = (up * (n - 1) + max(x, 0)) / n
        down = (down * (n - 1) + max(-x, 0)) / n
    return 100.0 if not down else 100 - 100 / (1 + up / down)


def pct(new, old):
    return (new / old - 1) * 100 if new is not None and old else None


def candles(bars):
    if len(bars) < 2:
        return []
    p, b = bars[-2], bars[-1]
    body, rng = abs(b[C] - b[O]), b[H] - b[L]
    low, up = min(b[O], b[C]) - b[L], b[H] - max(b[O], b[C])
    out = []
    if rng > 0:
        if low > 0 and low >= 2 * body and up <= max(body, 0.1 * rng):
            out.append("Hammer")
        if up > 0 and up >= 2 * body and low <= max(body, 0.1 * rng):
            out.append("Inverted Hammer")
        if body <= 0.1 * rng:
            out.append("Doji")
    if p[C] < p[O] and b[C] > b[O] and b[C] >= p[O] and b[O] <= p[C]:
        out.append("Bullish Engulfing")
    if p[C] > p[O] and b[C] < b[O] and b[O] >= p[C] and b[C] <= p[O]:
        out.append("Bearish Engulfing")
    return out


def patterns(support, resistance, a):
    """לפי ההגדרות בעמוד העזרה של Finviz (שיפוע תמיכה מול שיפוע התנגדות)."""
    if not (support and resistance and a):
        return []
    s, r = support[0]["slope"] / a, resistance[0]["slope"] / a
    flat = lambda x: abs(x) <= 0.02
    if abs(s - r) <= 0.02:
        return ["Channel" if flat(s) else "Channel Up" if s > 0 else "Channel Down"]
    if s < r:  # הקווים מתרחקים: לא תבנית
        return []
    if flat(r) and s > 0:
        return ["Triangle Ascending"]
    if flat(s) and r < 0:
        return ["Triangle Descending"]
    if s > 0 and r > 0:
        return ["Wedge Up"]
    if s < 0 and r < 0:
        return ["Wedge Down"]
    return ["Wedge"] if s > 0 > r else []


def row(bars):
    """שורה אחת בטבלה + הקווים לגרף."""
    b, prev = bars[-1], bars[-2] if len(bars) > 1 else None
    a = lines.atr(bars)
    sup, res = lines.find(bars, 1), lines.find(bars, -1)
    avg = sum(x[V] for x in bars[-63:]) / len(bars[-63:])
    year = bars[-252:]
    hi, lo = max(x[H] for x in year), min(x[L] for x in year)
    close_ago = lambda n: bars[-n - 1][C] if len(bars) > n else None
    data = {
        "date": b[0], "price": b[C],
        "change": pct(b[C], prev[C]) if prev else None,
        "volume": b[V], "avgVolume": avg, "relVolume": b[V] / avg if avg else None,
        "turnover": avg * b[C] / 100,  # מחזור כספי ממוצע בש"ח (המחיר באגורות)
        "sma20": pct(b[C], sma(bars, 20)), "sma50": pct(b[C], sma(bars, 50)),
        "sma100": pct(b[C], sma(bars, 100)), "sma200": pct(b[C], sma(bars, 200)), "rsi": rsi(bars),
        "high52": pct(b[C], hi), "low52": pct(b[C], lo),
        "perfWeek": pct(b[C], close_ago(5)), "perfMonth": pct(b[C], close_ago(21)),
        "perfYear": pct(b[C], close_ago(251)),
        "atr": a, "green": b[C] > b[O], "candles": candles(bars), "patterns": patterns(sup, res, a),
    }
    kind, dist, confidence = support.on_support(bars, sup, res) or (None, None, None)
    data.update(onSupport=kind, onSupportDist=dist,
                # המודל נבחן רק על מניות עם 200 ימי מסחר ומעלה
                onSupportHigh=(len(bars) >= lines.WINDOW and confidence >= lines.HIGH_CONFIDENCE)
                if confidence is not None else None)
    for name, found in (("support", sup), ("resistance", res)):
        near = min(found, key=lambda ln: abs(b[C] - ln["end"])) if found else None  # הקו הקרוב למחיר
        data[name + "Dist"] = pct(b[C], near["end"]) if near else None
        data[name + "Status"] = near["status"] if near else None
    return data, {"support": sup, "resistance": res}
