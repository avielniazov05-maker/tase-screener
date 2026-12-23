"""מניה שיושבת על תמיכה: תנאי הנגיעה והפסילה שהמשתמש הגדיר.
מחזיר (סוג הקו, מרחק המחיר מאותו קו באחוזים, ציון הביטחון שלו) או None."""
from .lines import O, H, L, C


def touches(bar, s):
    """Low עד 1% מעל הקו או עד 3% מתחתיו, וסגירה לא יותר מ-2% מתחתיו."""
    return s > 0 and s * 0.97 <= bar[L] <= s * 1.01 and bar[C] >= s * 0.98


def is_flat(bars):
    last = bars[-20:]
    return sum((b[H] - b[L]) / b[O] for b in last) / len(last) < 0.006


def qualifies(bars, line):
    n, start = len(bars), line["start"]
    value = lambda i: line["end"] - line["slope"] * (n - 1 - i)
    b, s = bars[-1], line["end"]
    if not touches(b, s) or n - start < 60:
        return False
    if not any(touches(bars[i], value(i)) for i in range(start, n - 8)):  # נגיעה קודמת
        return False
    below = sum(bars[i][C] < value(i) for i in range(max(start, n - 15), n))
    if below >= 3 and b[C] <= s:
        return False
    return not is_flat(bars)


def kind(line, resistance, close):
    slope = line["slope"] / close
    if abs(slope) < 0.0002:
        return "horizontal"
    if any(abs(slope - r["slope"] / close) < 0.0005 for r in resistance):
        return "channel"
    return "rising" if slope > 0 else "falling"


def on_support(bars, support, resistance):
    good = [ln for ln in support if qualifies(bars, ln)]
    if not good:
        return None
    line = max(good, key=lambda ln: ln.get("confidence", 0))
    close = bars[-1][C]
    return kind(line, resistance, close), (close / line["end"] - 1) * 100, line.get("confidence")
