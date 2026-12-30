"""Read a slide blood typing test: one photo with one drop of blood per reagent.

Follows Yamin, Imran, Akbar and Tanvir, C-CODE 2017: complement, value channel, global threshold, opening,
vertical histogram, derivative, one crop per drop, white area and number of objects. METHOD.md lists the changes.
"""
from dataclasses import dataclass

import cv2
import numpy as np

WIDTH = 1280                        # working width in pixels
AREA, OBJECTS = 13000, 5            # thresholds given in the paper
GRAIN = 2.8                         # fitted on all slides of ABO-BTI, see run_all.py
ORDER = ("A", "B", "AB", "D")       # reagents from left to right
MIN_DROP = 40                       # narrower column ranges are splashes, not drops


@dataclass
class Drop:
    box: tuple            # x0, y0, x1, y1 in the resized photo
    binary: np.ndarray    # thresholded crop
    area: int             # white pixels
    objects: int          # connected white regions
    grain: float          # fine contrast inside the drop


def load(path):
    img = cv2.imread(str(path))
    if img is None:
        raise ValueError(f"cannot read {path}")
    h, w = img.shape[:2]
    shrink = cv2.INTER_AREA if w > WIDTH else cv2.INTER_LINEAR
    return cv2.resize(img, (WIDTH, round(h * WIDTH / w)), interpolation=shrink)


def value_channel(img):
    """V of the complemented photo, as in the paper: blood is bright, the white plate is dark."""
    return cv2.cvtColor(255 - img, cv2.COLOR_BGR2HSV)[:, :, 2]


def red_channel(img):
    """Red minus green: blood is bright; shadows, black borders and the reagent dyes stay dark."""
    return cv2.subtract(img[:, :, 2], img[:, :, 1])


CHANNELS = {"value": value_channel, "red": red_channel}


def binarize(gray, scale=1.0, min_size=10):
    """Global threshold (Otsu, times scale), opening with a small disk, and removal of tiny objects."""
    level = scale * cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    binary = (gray > level).astype(np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    _, lab, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    keep = stats[:, cv2.CC_STAT_AREA] >= min_size
    keep[0] = False
    return level, keep[lab].astype(np.uint8)


def histogram(binary, smooth):
    """White pixels per column, the same smoothed by dilation, and the derivative of where it is not zero."""
    hist = binary.sum(0).astype(np.float32)
    wide = cv2.dilate(hist[None], np.ones((1, smooth), np.uint8))[0]
    return hist, wide, np.diff(np.r_[0, (wide > 0).astype(int), 0])


def find_columns(binary, drops):
    """Column range of each drop: from a rise of the histogram to the next fall.

    Less smoothing is tried only when neighboring drops run into each other."""
    for smooth in (31, 21, 11, 1):
        _, _, step = histogram(binary, smooth)
        spans = [(int(a), int(b)) for a, b in zip(np.where(step == 1)[0], np.where(step == -1)[0]) if b - a >= MIN_DROP]
        if len(spans) >= drops:
            return sorted(sorted(spans, key=lambda s: s[0] - s[1])[:drops]), smooth
    raise ValueError(f"found {len(spans)} separate drops, expected {drops}")


def outline(crop):
    """Convex hull of the blood in a crop, without splashes, shrunk by 8 px to stay clear of the rim."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(crop, np.ones((25, 25), np.uint8)))
    main = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    ys, xs = np.where((lab == main) & (crop > 0))
    hull = np.zeros_like(crop)
    cv2.fillConvexPoly(hull, cv2.convexHull(np.stack([xs, ys], 1).astype(np.int32)), 1)
    return cv2.erode(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)), borderValue=0)


def fine_detail(value):
    v = value.astype(np.float32)
    return np.abs(v - cv2.GaussianBlur(v, (0, 0), 4))


def process(img, drops=4, channel="red", scale=1.0):
    """Return the gray image, the binary image and one Drop per reagent, from left to right."""
    gray = CHANNELS[channel](img)
    _, binary = binarize(gray, scale)
    fine = fine_detail(value_channel(img))
    out = []
    for x0, x1 in find_columns(binary, drops)[0]:
        rows = np.where(binary[:, x0:x1].any(1))[0]
        y0, y1 = max(int(rows[0]) - 15, 0), min(int(rows[-1]) + 16, len(binary))
        crop = binary[y0:y1, x0:x1]
        inside = fine[y0:y1, x0:x1][outline(crop) > 0]
        out.append(Drop((x0, y0, x1, y1), crop, int(crop.sum()), cv2.connectedComponents(crop)[0] - 1,
                        float(np.percentile(inside, 75)) if len(inside) else 0.0))
    return gray, binary, out


def paper_rule(drop, area=AREA, objects=OBJECTS):
    """Algorithm 2 of the paper: a drop has clumped if it has many objects and little white area."""
    return drop.objects >= objects and drop.area < area


def blood_group(clumped):
    """Blood group from a dict reagent -> bool, and whether the Anti-A,B drop (if any) agrees."""
    a, b = clumped["A"], clumped["B"]
    name = {(0, 0): "O", (1, 0): "A", (0, 1): "B", (1, 1): "AB"}[int(a), int(b)] + ("+" if clumped["D"] else "-")
    return name, clumped.get("AB", a or b) == (a or b)
