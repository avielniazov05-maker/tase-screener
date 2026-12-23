"""קווי תמיכה והתנגדות אוטומטיים, קרובים ככל האפשר לאלה של Finviz.

הנוסחה של Finviz לא פורסמה. מה שנמצא ממדידה: הקו עובר דרך גוף הנר (פתיחה/סגירה) ולא דרך הפתיל,
ומתחיל בנקודת מפנה. בונים את כל הקווים האפשריים, ומודל (line_model.json) שלמד מקווי Finviz
על מניות אמריקאיות נותן לכל קו ציון ביטחון. אימון ומדידה: calibrate.py

bar = [date, open, high, low, close, volume]
"""
import json
import pathlib

import numpy as np

O, H, L, C, V = 1, 2, 3, 4, 5
WINDOW = 200
MIN_BARS = 60
SECOND_LINE = 0.2       # ציון מינימלי לקו שני
HIGH_CONFIDENCE = 0.5
MAX_SWINGS = 70         # מניות דלילות עם מחיר קבוע יוצרות מאות נקודות מפנה
_model = None


def atr(bars, n=14):
    tr = [max(b[H] - b[L], abs(b[H] - p[C]), abs(b[L] - p[C]))
          for p, b in zip(bars[-n - 1:-1], bars[-n:])]
    return sum(tr) / len(tr) if tr else 0.0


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


def candidates(bars, side):
    """כל הקווים האפשריים ב-200 הנרות האחרונים, והמאפיינים של כל אחד (סדר המאפיינים קבוע במודל).
    side=1 תמיכה, -1 התנגדות. הכול מוכפל ב-side, כך שהתנגדות מטופלת כתמיכה הפוכה."""
    a = np.array([b[1:5] for b in bars[-WINDOW:]], float)
    n, unit = len(a), atr(bars)
    if n < MIN_BARS or unit <= 0:
        return [], np.empty((0, 25))
    op, cl = a[:, 0], a[:, 3]
    body = side * (np.minimum(op, cl) if side == 1 else np.maximum(op, cl))
    last = side * cl[-1]
    spread = (a[:, 1].max() - a[:, 2].min()) / unit

    width = np.zeros(n, int)  # כמה ימים מכל צד הגוף הזה הוא הקיצוני ביותר
    for i in range(n):
        w = 0
        while (w < 40 and (i - w - 1 >= 0 or i + w + 1 < n)
               and body[i] <= body[max(0, i - w - 1):i + w + 2].min()):
            w += 1
        width[i] = w
    swings = [i for i in range(n - 1) if width[i] >= 2]
    if len(swings) > MAX_SWINGS:
        swings = sorted(sorted(swings, key=lambda i: -width[i])[:MAX_SWINGS])
    if len(swings) < 2:
        return [], np.empty((0, 25))
    points, t = np.array(swings), np.arange(n)
    seen, found, features = set(), [], []

    def add(m, c, start, fitted):
        end = c + m * (n - 1)
        key = (round(end / unit * 8), round(m / unit * 400), start // 3)
        if key in seen:
            return
        seen.add(key)
        dev = (body - (c + m * t)) / unit
        after, size = dev[start:], n - start
        near = [int(x) for x in points if x >= start and abs(dev[x]) <= 0.45]
        events = []
        for x in near:
            if not events or x - events[-1] >= 5:
                events.append(x)
        if len(events) < 2:
            return
        old = after[:-8] if size > 16 else after
        dist = float((last - end) / unit)
        found.append({"start": start, "slope": float(side * m), "end": float(side * end), "touches": len(events)})
        features.append([
            len(events), sum(abs(dev[x]) <= 0.2 for x in events), size, events[-1] - start, n - 1 - events[-1],
            max(y - x for x, y in zip(events, events[1:])) / size,
            float(np.sqrt(np.mean([dev[x] ** 2 for x in events]))),
            float(-min(after.min(), 0)), float((after < -0.3).sum()), float(-np.minimum(after, 0).sum()),
            float(-min(old.min(), 0)), float((old < -0.3).sum()), dist, abs(dist), m / unit, abs(m / unit),
            int(width[start]), int(max(width[x] for x in events[1:])), float(np.mean(events) - start) / size, spread,
            float((np.abs(after) < 0.5).mean()),
            float(body[max(0, start - 15):start].min() - c - m * start) / unit if start > 3 else 9.0,
            len(events) / max(1, sum(x >= start for x in swings)), fitted,
            sum(abs(dev[x]) <= 0.12 for x in near)])

    for k, i in enumerate(swings):
        if width[i] < 3:
            continue
        for j in swings[k + 1:]:
            if j - i < 6:
                continue
            m = (body[j] - body[i]) / (j - i)
            c = body[i] - m * i
            if abs(c + m * (n - 1) - last) > 25 * unit:
                continue
            dev = (body - (c + m * t)) / unit
            if dev[i:].min() < -6:
                continue
            add(m, c, i, 0)
            near = [x for x in swings if x >= i and abs(dev[x]) <= 0.6]
            if len(near) > 2:  # קו ממוצע בין כל נקודות הנגיעה
                fit = np.polyfit(near, body[near], 1)
                add(float(fit[0]), float(fit[1]), i, 1)
    return found, np.array(features, float).reshape(len(found), 25)


def predict(x, model=None):
    """ציון לכל קו: סכום עצי ההחלטה מהקובץ. node = [feature, threshold, left, right, value]; feature=-1 עלה."""
    global _model
    if model is None:
        if _model is None:
            raw = json.loads(pathlib.Path(__file__).with_name("line_model.json").read_text())
            _model = raw["base"], [np.array(t, float) for t in raw["trees"]]
        model = _model
    base, trees = model
    total, rows = np.full(len(x), base), np.arange(len(x))
    for tree in trees:
        at = np.zeros(len(x), int)
        while True:
            f = tree[at, 0].astype(int)
            inner = f >= 0
            if not inner.any():
                break
            left = x[rows, np.maximum(f, 0)] <= tree[at, 1]
            at = np.where(inner, np.where(left, tree[at, 2], tree[at, 3]).astype(int), at)
        total += tree[at, 4]
    return total


def find(bars, side, model=None):
    """הקו הסביר ביותר (side=1 תמיכה, -1 התנגדות), ועד קו שני שונה ממנו."""
    found, x = candidates(bars, side)
    if not found:
        return []
    score, unit, offset = predict(x, model), atr(bars), len(bars) - len(bars[-WINDOW:])
    out = []
    for i in np.argsort(-score):
        ln = found[i]
        if ln["end"] <= 0:
            continue
        if out and score[i] < SECOND_LINE:
            break
        if any(abs(ln["end"] - o["end"]) < unit and abs(ln["slope"] - o["slope"]) < 0.05 * unit for o in out):
            continue
        out.append({**ln, "start": offset + ln["start"], "confidence": round(float(score[i]), 2),
                    "status": status(bars[-1][C], ln["end"], unit, side)})
        if len(out) == 2:
            break
    return out
