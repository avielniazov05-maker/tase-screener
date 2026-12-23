"""משווה את הקווים שלנו לקווים ש-Finviz צייר על מניות אמריקאיות.
python calibrate.py sample.jsonl   (שורה לכל מניה: {"t", "bars", "p"})"""
import itertools
import json
import sys

sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else "/home/user/finviz-scanner")
from scanner import finviz
from scanner.engine import Bar

from screener import lines


def load(path):
    out = []
    for row in open(path):
        d = json.loads(row)
        bars = d["bars"]
        objs = [Bar(*b) for b in bars]
        lo, hi = finviz.chart_range(objs)
        ref = {1: [], -1: []}
        for p in d["p"]:
            if p["kind"] not in (2, 3):
                continue
            ln = finviz.to_line(objs, p, lo, hi)
            if ln:
                i1 = next(i for i, b in enumerate(objs) if b.date == ln.date1)
                slope = (ln.price2 - ln.price1) / (len(bars) - 1 - i1)
                ref[1 if p["kind"] == 3 else -1].append((ln.price2, slope))
        out.append((bars, ref))
    return out


def score(data, params):
    """recall: כמה מקווי Finviz יש אצלנו קו תואם. precision: כמה מהקו הראשון שלנו תואם."""
    hit = total = ok = mine = 0
    for bars, ref in data:
        a = lines.atr(bars)
        for side in (1, -1):
            got = lines.find(bars, side, params)
            same = lambda r, g: abs(r[0] - g["end"]) <= a and abs(r[1] - g["slope"]) <= 0.05 * a
            total += len(ref[side])
            hit += sum(any(same(r, g) for g in got) for r in ref[side])
            if got and ref[side]:
                mine += 1
                ok += any(same(r, got[0]) for r in ref[side])
    return hit / total, ok / mine


if __name__ == "__main__":
    data = load(sys.argv[1])
    train, test = data[::2], data[1::2]
    grid = {"pivot": [3, 5, 8], "tol": [0.3, 0.5, 0.8], "max_break": [0.01, 0.03, 0.08],
            "len_w": [0.5, 1.0, 2.0], "recent": [0.0, 0.3]}
    print("ברירת מחדל (test):", score(test, lines.PARAMS))
    best = max((dict(lines.PARAMS, **dict(zip(grid, v))) for v in itertools.product(*grid.values())),
               key=lambda p: sum(score(train, p)))
    print("הטוב ביותר:", best)
    print("train:", score(train, best), "test:", score(test, best))
