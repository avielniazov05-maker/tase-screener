"""קווי תמיכה והתנגדות אוטומטיים, בהשראת Finviz (לא הנוסחה שלהם, היא לא פורסמה).

bar = [date, open, high, low, close, volume]
"""
O, H, L, C, V = 1, 2, 3, 4, 5

# כוונון מול Finviz על חצי מהמדגם; בחצי השני: 65% מהקווים שלהם נמצאו, 57% מהקו הראשון שלנו תואם.
PARAMS = {"window": 200, "pivot": 3, "tol": 0.3, "max_break": 0.01, "recent": 0.3,
          "len_w": 0.5, "touch_w": 2.0, "min_gap": 10}


def atr(bars, n=14):
    tr = [max(b[H] - b[L], abs(b[H] - p[C]), abs(b[L] - p[C]))
          for p, b in zip(bars[-n - 1:-1], bars[-n:])]
    return sum(tr) / len(tr) if tr else 0.0


def pivots(bars, k, side):
    """side=1 שפלים, side=-1 שיאים. נר אחרון לא יכול להיות נקודת מפנה מאושרת."""
    col = L if side == 1 else H
    v = [side * b[col] for b in bars]
    return [i for i in range(len(bars) - 2)
            if v[i] <= min(v[max(0, i - k):i + k + 1])]


def status(close, value, a, side):
    """כמו ה-status של Finviz (גבולות משוערים מהמדידה): 2 רחוק, 1 קרוב, 0 על הקו, -1/-2 שבור."""
    d = side * (close - value) / a if a else 0
    if d > 3:
        return 2
    if d > 0.65:
        return 1
    if d >= -0.65:
        return 0
    return -1 if d >= -3 else -2


def find(bars, side, p=PARAMS):
    """הקו הטוב ביותר (side=1 תמיכה, -1 התנגדות) ועד קו שני שונה ממנו."""
    w = bars[-p["window"]:]
    off, n = len(bars) - len(w), len(w)
    a = atr(bars)
    if n < 60 or not a:
        return []
    col = L if side == 1 else H
    pv = pivots(w, p["pivot"], side)
    tol = p["tol"] * a
    found = []
    for x, i in enumerate(pv):
        for j in pv[x + 1:]:
            if j - i < p["min_gap"]:
                continue
            m = (w[j][col] - w[i][col]) / (j - i)
            at = lambda t: w[i][col] + m * (t - i)
            end = at(n - 1)
            if end <= 0:
                continue
            broken = sum(side * (w[t][C] - at(t)) < -tol for t in range(i, n - 10))
            if broken > p["max_break"] * (n - i):
                continue
            touches, last = [], -99
            for t in pv:
                if t >= i and abs(w[t][col] - at(t)) <= tol:
                    if t - last >= p["min_gap"]:
                        touches.append(t)
                    last = t
            if len(touches) < 2:
                continue
            dist = abs(w[-1][C] - end) / a
            score = (len(touches) ** p["touch_w"]) * ((n - i) ** p["len_w"]) / (1 + p["recent"] * dist)
            found.append((score, i, m, end, len(touches)))
    found.sort(reverse=True)
    out = []
    for score, i, m, end, t in found:
        if any(abs(end - o["end"]) < 1.5 * a for o in out):
            continue
        out.append({"start": off + i, "slope": m, "end": end, "touches": t,
                    "status": status(w[-1][C], end, a, side)})
        if len(out) == 2:
            break
    return out


def value(line, bars_len, i):
    return line["end"] - line["slope"] * (bars_len - 1 - i)
