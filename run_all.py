"""Score the paper's rule and the adapted one on ABO-BTI, and write the tables and figures.

    python run_all.py

Thresholds that are fitted never see the slide they are tested on (leave one slide out).
"""
import csv
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import matplotlib
import numpy as np

from droptype import AREA, OBJECTS, ORDER, blood_group, load, paper_rule, process

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DATA, OUT = Path("data/abo_bti"), Path("results")
SAMPLES = ("A_post_15_1", "A_post_17_2", "AB_neg_10_1", "AB_post_10_1", "B_post_12_2", "O_post_10_1", "A_post_18_2")
GROUPS = ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+")
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 12})


def truth(group):
    return {"A": "A" in group, "B": "B" in group, "AB": group[0] != "O", "D": group[-1] == "+"}


def order(row):
    return ORDER if row["order"] == "left-to-right" else ORDER[::-1]


def fit_paper(drops_by_scale):
    """Threshold level, area and object count with the best balanced accuracy, keeping the form of the paper's rule."""
    best = (-1, None)
    for scale, drops in drops_by_scale.items():
        y = np.array([t for _, t in drops])
        # a drop that was not found counts as wrong for both kinds
        area, objects = np.array([(d.area, d.objects) if d else (np.nan, 0) for d, _ in drops]).T
        for a in np.r_[AREA, np.unique(np.nanquantile(area, np.linspace(0, 1, 40)) + 1)]:
            for n in range(1, 41):
                p = (objects >= n) & (area < a)
                ok = np.where(np.isnan(area), False, p == y)
                best = max(best, (ok[y].mean() + ok[~y].mean(), (scale, float(a), n)), key=lambda b: b[0])
    return best[1]


def fit_grain(drops_by_scale):
    """Middle (on a log scale) of the widest gap with the best balanced accuracy."""
    drops = [d for d in drops_by_scale[1.0] if d[0]]
    y = np.array([t for _, t in drops])
    g = np.array([d.grain for d, _ in drops])
    s = np.unique(np.maximum(g, 0.01))
    mids = np.sqrt(s[1:] * s[:-1])
    acc = np.array([(g[y] >= m).mean() + (g[~y] < m).mean() for m in mids])
    ratio = np.where(np.isclose(acc, acc.max()), s[1:] / s[:-1], 0)
    return 1.0, float(mids[ratio.argmax()])


SCALES = (1.0, 1.1, 1.2, 1.3, 1.4)   # tried by the refitted paper rule
METHODS = {  # name: (channel, fit, rule); fit returns the threshold scale and the settings of the rule
    "paper": ("value", lambda d: (1.0, AREA, OBJECTS), lambda d, *t: paper_rule(d, *t)),
    "paper, refitted": ("value", fit_paper, lambda d, *t: paper_rule(d, *t)),
    "red channel, refitted": ("red", fit_paper, lambda d, *t: paper_rule(d, *t)),
    "DropType": ("red", fit_grain, lambda d, t: d.grain >= t),
}


def wilson(k, n, z=1.96):
    p, c = k / n, z * z / n
    half = z * np.sqrt(p * (1 - p) / n + c / (4 * n)) / (1 + c)
    return [round(float(v), 3) for v in ((p + c / 2) / (1 + c) - half, (p + c / 2) / (1 + c) + half)]


def score(rows, found, fit, rule):
    """Predictions for every photo. A photo whose drops were not found counts as wrong."""
    def labeled(sel):
        return {c: [(d, truth(r["group"])[k]) for r in sel for k, d in zip(order(r), found[c][r["file"]] or [None] * 4)]
                for c in SCALES}

    preds = {}
    for slide in {r["slide"] for r in rows}:
        scale, *t = fit(labeled([r for r in rows if r["slide"] != slide]))
        for r in rows:
            if r["slide"] == slide:
                f = found[scale][r["file"]]
                preds[r["file"]] = None if f is None else [bool(rule(d, *t)) for d in f]
    return preds, fit(labeled(rows))


def summarize(rows, preds, as_filed=False):
    tp = fn = tn = fp = right = flagged = 0
    slides, table = defaultdict(list), defaultdict(int)
    for r in rows:
        want, p, o = truth(r["group"]), preds[r["file"]], ORDER if as_filed else order(r)
        got = dict(zip(o, p)) if p else {k: not v for k, v in want.items()}
        for k, v in want.items():
            tp, fn = tp + (v and got[k]), fn + (v and not got[k])
            tn, fp = tn + (not v and not got[k]), fp + (not v and got[k])
        name, agrees = blood_group(got) if p else ("not read", True)
        right, flagged = right + (name == r["group"]), flagged + (not agrees)
        slides[r["slide"]].append(name == r["group"])
        table[r["group"], name] += 1
    ok = sum(np.mean(v) > 0.5 for v in slides.values())
    return dict(photos=len(rows), not_read=sum(preds[r["file"]] is None for r in rows), photos_correct=right,
                photo_accuracy=round(right / len(rows), 3), slides=len(slides), slides_correct=int(ok),
                slide_accuracy=round(float(ok / len(slides)), 3), slide_ci=wilson(ok, len(slides)),
                drop_sensitivity=round(tp / (tp + fn), 3), drop_specificity=round(tn / (tn + fp), 3),
                drop_accuracy=round((tp + tn) / (tp + tn + fp + fn), 3), disagree_with_anti_ab=flagged), table


def read_all(path):
    """Drops of one photo for both channels and every threshold scale; None where they are not found."""
    img, out = load(path), {}
    for channel in ("value", "red"):
        for k in SCALES:
            try:
                out[channel, k] = process(img, channel=channel, scale=k)[2]
            except ValueError:
                out[channel, k] = None
    return out


def draw(path, img, binary, drops, preds, names, title):
    vis = img[:, :, ::-1].copy()
    fig, ax = plt.subplots(2, 1, figsize=(7, 7.4))
    ax[0].imshow(vis)
    ax[1].imshow(binary, cmap="gray")
    for d, p, n in zip(drops, preds, names):
        x0, y0, x1, y1 = d.box
        for a in ax:
            a.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=1.3, color="#1f4fd8"))
        ax[1].text((x0 + x1) / 2, len(vis) + 12, f"Anti-{'A,B' if n == 'AB' else n}\n{'clumped' if p else 'smooth'}\ngrain {d.grain:.1f}",
                   ha="center", va="top", fontsize=12)
    for a in ax:
        a.axis("off")
    ax[0].set_title(title, fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    everything = list(csv.DictReader(open("labels.csv")))
    rows = [r for r in everything if r["group"]]
    found = {c: {k: {} for k in SCALES} for c in ("value", "red")}
    with ThreadPoolExecutor(4) as pool:
        for r, result in zip(everything, pool.map(read_all, [DATA / r["file"] for r in everything])):
            for (channel, k), drops in result.items():
                found[channel][k][r["file"]] = drops
    red = found["red"][1.0]

    summary, all_preds = {}, {}
    for name, (channel, fit, rule) in METHODS.items():
        all_preds[name], t = score(rows, found[channel], fit, rule)
        summary[name], table = summarize(rows, all_preds[name])
        summary[name]["fitted_on_all_slides"] = t
        print(name, summary[name])
    preds, t = all_preds["DropType"], summary["DropType"]["fitted_on_all_slides"][1]
    summary["DropType, every photo read left to right"] = summarize(rows, preds, as_filed=True)[0]
    summary["slide with two labels, not scored"] = {
        r["file"]: blood_group(dict(zip(order(r), [d.grain >= t for d in red[r["file"]]])))[0]
        for r in everything if not r["group"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    with open(OUT / "metrics.csv", "w", newline="") as f:
        keys = [k for k in summary["paper"] if k not in ("slide_ci", "fitted_on_all_slides")]
        w = csv.writer(f)
        w.writerow(["method"] + keys + ["slide_ci_low", "slide_ci_high"])
        for m in METHODS:
            w.writerow([m] + [summary[m][k] for k in keys] + summary[m]["slide_ci"])
    with open(OUT / "confusion.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["true \\ read as", *GROUPS])
        for g in GROUPS:
            w.writerow([g] + [table[g, h] for h in GROUPS])
    with open(OUT / "per_photo.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "slide", "group", "paper", "droptype"] + [f"{m}_{k}" for k in ORDER for m in ("area", "objects", "grain")])
        for r in rows:
            read = [blood_group(dict(zip(order(r), p)))[0] if p else "not read" for p in (all_preds["paper"][r["file"]], preds[r["file"]])]
            by = dict(zip(order(r), red[r["file"]]))
            w.writerow([r["file"], r["slide"], r["group"], *read] + [v for k in ORDER for v in (by[k].area, by[k].objects, round(by[k].grain, 2))])

    for r in rows:
        stem = Path(r["file"]).stem
        if stem in SAMPLES:
            img = load(DATA / r["file"])
            _, binary, drops = process(img)
            p = preds[r["file"]]
            name = blood_group(dict(zip(order(r), p)))[0]
            draw(OUT / "figures" / f"{stem}.png", img, binary, drops, p, order(r), f"Read as {name}, labeled {r['group']}".replace("-", "\u2212"))
