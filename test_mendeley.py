"""Outside test on the Mendeley blood group slides. Nothing is fitted here: all settings come from ABO-BTI.

    python test_mendeley.py "data/mendeley/Blood group slide image dataset"

The folder is the unpacked download of https://data.mendeley.com/datasets/8m548j9m76/2,
with "Original Dataset.zip" and "labels.zip" unpacked next to the zip files.
"""
import csv
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from droptype import AREA, GRAIN, OBJECTS, blood_group, load, paper_rule, process
from run_all import GROUPS, OUT, wilson

ORDER = ("A", "B", "D")
REFIT = json.loads((OUT / "summary.json").read_text())["paper, refitted"]["fitted_on_all_slides"]
METHODS = {  # name: (channel, threshold scale, rule, photo with everything outside the labeled drops blanked)
    "paper": ("value", 1.0, lambda d: paper_rule(d, AREA, OBJECTS), False),
    "paper, refitted": ("value", REFIT[0], lambda d: paper_rule(d, *REFIT[1:]), False),
    "paper, drops given": ("value", 1.0, lambda d: paper_rule(d, AREA, OBJECTS), True),
    "paper, refitted, drops given": ("value", REFIT[0], lambda d: paper_rule(d, *REFIT[1:]), True),
    "DropType": ("red", 1.0, lambda d: d.grain >= GRAIN, False),
}


def label_file(path):
    return path.parents[3] / "labels" / "labels" / path.parent.name / (path.stem + ".txt")


def blank(img, boxes, margin=5):
    """Paint everything outside the labeled boxes in the color of the plate, so that the dark floor is gone."""
    h, w = img.shape[:2]
    keep = np.zeros((h, w), bool)
    for x0, y0, x1, y1 in boxes:
        keep[max(int(y0 * h) - margin, 0):int(y1 * h) + margin, max(int(x0 * w) - margin, 0):int(x1 * w) + margin] = True
    bright = img[img.min(2) > np.percentile(img.min(2), 60)]
    out = img.copy()
    out[~keep] = np.median(bright, axis=0)
    return out


def read(path):
    """Clumped or not per reagent for every method, and the boxes and grain found by DropType."""
    cv2.setNumThreads(1)
    img, out, boxes, grain = load(path), {}, None, None
    only_drops = blank(img, true_boxes(label_file(path)))
    for name, (channel, scale, rule, given) in METHODS.items():
        try:
            drops = process(only_drops if given else img, drops=3, channel=channel, scale=scale)[2]
        except ValueError:
            out[name] = None
            continue
        out[name] = {k: bool(rule(d)) for k, d in zip(ORDER, drops)}
        if name == "DropType":
            h, w = img.shape[:2]
            boxes = [(d.box[0] / w, d.box[1] / h, d.box[2] / w, d.box[3] / h) for d in drops]
            grain = [round(d.grain, 2) for d in drops]
    return out, boxes, grain


def true_boxes(path):
    """LabelImg text file: class (0 Anti-A, 1 Anti-B, 2 Anti-D), center and size as fractions of the photo."""
    rows = sorted([float(v) for v in line.split()] for line in path.read_text().splitlines() if line.strip())
    assert [r[0] for r in rows] == [0, 1, 2] and rows[0][1] < rows[1][1] < rows[2][1], path
    return [(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for _, x, y, w, h in rows]


def overlap(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    inter = max(w, 0) * max(h, 0)
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    files = sorted((root / "Original Dataset" / "Original Dataset").glob("*/*.jpg"))
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(read, files, chunksize=8))
    labels = [f.parent.name.replace("_Positive", "+").replace("_Negative", "-") for f in files]

    summary = {}
    for name in METHODS:
        count, per_group, table = defaultdict(int), {g: [0, 0] for g in GROUPS}, defaultdict(int)
        for g, (out, _, _) in zip(labels, results):
            want = {"A": "A" in g, "B": "B" in g, "D": g[-1] == "+"}
            got = out[name] or {k: not v for k, v in want.items()}   # not read counts as wrong
            said = blood_group(got)[0] if out[name] else "not read"
            for k in ORDER:
                count[want[k], got[k]] += 1
            per_group[g][0] += said == g
            per_group[g][1] += 1
            table[g, said] += 1
        right = sum(v[0] for v in per_group.values())
        summary[name] = dict(
            photos=len(files), not_read=sum(r[0][name] is None for r in results), photos_correct=right,
            photo_accuracy=round(right / len(files), 3), photo_ci=wilson(right, len(files)),
            drop_sensitivity=round(count[True, True] / (count[True, True] + count[True, False]), 3),
            drop_specificity=round(count[False, False] / (count[False, False] + count[False, True]), 3),
            per_group={g: f"{a}/{b}" for g, (a, b) in per_group.items()})
        print(name, summary[name])

    ious = [overlap(a, b) for f, (_, boxes, _) in zip(files, results) if boxes
            for a, b in zip(boxes, true_boxes(label_file(f)))]
    summary["DropType"]["drops_with_box_overlap_over_half"] = round(sum(i > 0.5 for i in ious) / (3 * len(files)), 3)
    (OUT / "mendeley_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with open(OUT / "mendeley_confusion.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["true \\ read as", *GROUPS, "not read"])
        for g in GROUPS:
            w.writerow([g] + [table[g, h] for h in (*GROUPS, "not read")])
    with open(OUT / "mendeley_per_photo.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "group", *METHODS, "grain_A", "grain_B", "grain_D"])
        for p, g, (out, _, grain) in zip(files, labels, results):
            w.writerow([f"{p.parent.name}/{p.name}", g] + [blood_group(out[m])[0] if out[m] else "not read" for m in METHODS] + (grain or ["", "", ""]))
    print("box overlap over half:", summary["DropType"]["drops_with_box_overlap_over_half"])
