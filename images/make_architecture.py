"""Draw the pipeline figure from real intermediate results.

    python images/make_architecture.py "data/abo_bti/A positive/A_post_15_1.jpg"
"""
import sys
from pathlib import Path

import matplotlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from droptype import GRAIN, ORDER, blood_group, find_columns, fine_detail, histogram, load, process, value_channel  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "pdf.fonttype": 42, "axes.linewidth": 0.7})
W, H = 9.0, 3.02                       # inches; all positions below are in inches
PW, PH = 2.76, 1.08
X, Y = [0.03, 3.12, 6.21], [1.92, 0.25]
SIZE = 11.5
NAMES = {"A": "Anti-A", "B": "Anti-B", "AB": "Anti-A,B", "D": "Anti-D"}

img = load(sys.argv[1])
_, binary, drops = process(img)
# show only the part of the photo with the drops, in the shape of a panel
LEFT, RIGHT = max(drops[0].box[0] - 25, 0), min(drops[-1].box[2] + 25, img.shape[1])
MIDDLE = (min(d.box[1] for d in drops) + max(d.box[3] for d in drops)) / 2
TOP = int(max(MIDDLE - (RIGHT - LEFT) * PH / PW / 2, 0))
BOTTOM = int(TOP + (RIGHT - LEFT) * PH / PW)
assert TOP <= min(d.box[1] for d in drops) and BOTTOM >= max(d.box[3] for d in drops)
_, wide, _ = histogram(binary, find_columns(binary, 4)[1])
fine = fine_detail(value_channel(img))
clumped = {k: d.grain >= GRAIN for k, d in zip(ORDER, drops)}
group, agrees = blood_group(clumped)
assert agrees

fig = plt.figure(figsize=(W, H), facecolor="white")
bg = fig.add_axes([0, 0, 1, 1])
bg.set(xlim=(0, W), ylim=(0, H))
bg.axis("off")


def label(x, y, caption):
    bg.text(x, y - 0.03, caption, ha="center", va="top", fontsize=SIZE)


def panel(x, y, im, caption, color=None, **kw):
    ax = fig.add_axes([x / W, y / H, PW / W, PH / H])
    ax.imshow(im[TOP:BOTTOM, LEFT:RIGHT], aspect="auto", extent=(LEFT, RIGHT, BOTTOM, TOP), **kw)
    ax.axis("off")
    for d in drops if color else ():
        x0, y0, x1, y1 = d.box
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, color=color, lw=0.9))
    label(x + PW / 2, y, caption)


def plot(x, y, caption, left=0.3, bottom=0.17):
    ax = fig.add_axes([(x + left) / W, (y + bottom) / H, (PW - left) / W, (PH - bottom) / H])
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=9, width=0.7, length=2.5, pad=2)
    label(x + PW / 2, y, caption)
    return ax


def arrow(*points):
    if len(points) > 2:
        bg.plot(*zip(*points[:-1]), color="black", lw=1, solid_joinstyle="miter")
    bg.annotate("", points[-1], points[-2], arrowprops=dict(
        arrowstyle="->,head_length=0.35,head_width=0.2", shrinkA=0, shrinkB=0, color="black", lw=1))


panel(X[0], Y[0], img[:, :, ::-1], "(a) Photo, one drop per reagent")
panel(X[1], Y[0], binary, "(b) Red minus green, thresholded", cmap="gray")

ax = plot(X[2], Y[0], "(c) White pixels per column, cut into drops")
ax.fill_between(np.arange(len(wide)), wide, color="#bbbbbb", lw=0)
for d in drops:
    for edge in (d.box[0], d.box[2]):
        ax.axvline(edge, color="black", lw=0.8, ls=(0, (4, 2)))
ax.set(xlim=(LEFT, RIGHT), ylim=(0, None), xticks=[200, 400, 600, 800, 1000], yticks=[0, 200])

panel(X[0], Y[1], np.clip(fine, 0, 40), "(d) Fine contrast in each drop", color="white", cmap="gray")

ax = plot(X[1], Y[1], f"(e) Grain, clumped if at least {GRAIN}")
grains = [d.grain for d in drops]
ax.bar(range(4), grains, width=0.55, color=["#333333" if clumped[k] else "#bbbbbb" for k in ORDER])
for i, g in enumerate(grains):
    ax.text(i, max(g, GRAIN) + 0.5, f"{g:.1f}", ha="center", va="bottom", fontsize=9.5)
ax.axhline(GRAIN, color="black", lw=0.8, ls=(0, (4, 2)))
ax.set(ylim=(0, 1.2 * max(grains)), yticks=[0, 20, 40])
ax.set_xticks(range(4), [NAMES[k] for k in ORDER], fontsize=9.5)

tx, tw, row = X[2] + 0.12, 1.62, PH / 4
for y in (Y[1] + PH, Y[1]):
    bg.plot([tx, tx + tw], [y, y], color="black", lw=0.9)
for i, k in enumerate(ORDER):
    y = Y[1] + PH - (i + 0.5) * row
    bg.text(tx + 0.04, y, NAMES[k], fontsize=10.5, va="center")
    bg.text(tx + tw - 0.04, y, "clumped" if clumped[k] else "smooth", fontsize=10.5, va="center", ha="right")
gx, m = tx + tw + 0.34, Y[1] + PH / 2
arrow((tx + tw + 0.07, m), (gx, m))
bg.text(gx + 0.06, m, group.replace("-", "\u2212"), fontsize=24, va="center", ha="left")
label(X[2] + PW / 2, Y[1], "(f) Blood group")

for y in Y:
    m = y + PH / 2
    arrow((X[0] + PW + 0.04, m), (X[1] - 0.04 + (0.04 if y == Y[1] else 0), m))
    arrow((X[1] + PW + 0.04, m), (X[2] + (0.0 if y == Y[0] else 0.08), m))
turn = Y[1] + PH + 0.19
arrow((X[2] + PW / 2, Y[0] - 0.24), (X[2] + PW / 2, turn), (X[0] + PW / 2, turn), (X[0] + PW / 2, Y[1] + PH + 0.02))

out = Path(__file__).resolve().parent / "droptype_architecture"
fig.savefig(out.with_suffix(".png"), dpi=220)
fig.savefig(out.with_suffix(".pdf"), dpi=300)
