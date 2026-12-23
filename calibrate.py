"""מדידה ואימון מול הקווים ש-Finviz צייר על מניות אמריקאיות.
python calibrate.py test.jsonl                      מדידת המודל הקיים
python calibrate.py test.jsonl train1.jsonl ...     אימון על שאר הקבצים, מדידה ושמירה (דורש scikit-learn)
שורה לכל מניה: {"t", "bars", "p"}. פענוח הקווים בפרויקט finviz-scanner (FINVIZ_SCANNER)."""
import json
import math
import os
import pathlib
import sys

import numpy as np

sys.path.insert(0, os.environ.get("FINVIZ_SCANNER", "/home/user/finviz-scanner"))
from scanner import finviz
from scanner.engine import Bar

from screener import lines

MODEL = pathlib.Path("screener/line_model.json")


def load(*paths):
    for path in paths:
        for row in open(path):
            d = json.loads(row)
            bars = d["bars"]
            n = len(bars)
            if n < 200:
                continue
            lo, hi = finviz.chart_range([Bar(*b) for b in bars])
            px, ref = (hi - lo) / 300, {1: [], -1: []}
            for p in d["p"]:
                if p["kind"] in (2, 3) and p["x2"] == 600 and p["x1"] < 597:
                    y1, y2 = hi - p["y1"] * px, hi - p["y2"] * px
                    m = (y2 - y1) / ((600 - p["x1"]) / 3)
                    ref[1 if p["kind"] == 3 else -1].append((y2 - m * 0.5, m))
            yield bars, ref


def measure(data, model=None):
    found = total = first = sides = 0
    for bars, ref in data:
        a = lines.atr(bars)
        for side in (1, -1):
            got = lines.find(bars, side, model)
            same = lambda r, g: abs(r[0] - g["end"]) <= a and abs(r[1] - g["slope"]) <= 0.05 * a
            total += len(ref[side])
            found += sum(any(same(r, g) for g in got) for r in ref[side])
            sides += 1
            first += bool(got) and any(same(r, got[0]) for r in ref[side])
    return f"נמצאו {found / total:.1%} מהקווים של Finviz; הקו הראשי תואם ב-{first / sides:.1%}"


def export(m):
    trees = [[[-1 if n["is_leaf"] else int(n["feature_idx"]), 0 if n["is_leaf"] else float(n["num_threshold"]),
               int(n["left"]), int(n["right"]), round(float(n["value"]), 7)] for n in p[0].nodes] for p in m._predictors]
    MODEL.write_text(json.dumps({"base": float(np.ravel(m._baseline_prediction)[0]), "trees": trees}, separators=(",", ":")))


def train(data):
    from sklearn.ensemble import HistGradientBoostingRegressor
    x, y = [], []
    for bars, ref in data:
        a = lines.atr(bars)
        for side in (1, -1):
            found, f = lines.candidates(bars, side)
            x.append(f)
            y += [max((math.exp(-((r[0] - c["end"]) / a / 0.5) ** 2 - ((r[1] - c["slope"]) / a / 0.025) ** 2)
                       for r in ref[side]), default=0) for c in found]
    return HistGradientBoostingRegressor(max_iter=250, learning_rate=0.06, max_leaf_nodes=15,
                                         l2_regularization=5, min_samples_leaf=60).fit(np.vstack(x), y)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        export(train(load(*sys.argv[2:])))
    print(measure(load(sys.argv[1])))
