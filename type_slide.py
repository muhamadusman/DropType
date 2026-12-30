"""Read the blood group from your own slide photos.

    python type_slide.py slide.jpg
    python type_slide.py slide.jpg --order A B D       # three drops, as in the paper
    python type_slide.py slide.jpg --order D AB B A    # slide photographed the other way round
"""
import argparse

from droptype import GRAIN, ORDER, blood_group, load, process

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photos", nargs="+")
    ap.add_argument("--order", nargs="+", default=list(ORDER), choices=ORDER, help="reagents from left to right")
    ap.add_argument("--grain", type=float, default=GRAIN, help="drops with at least this grain count as clumped")
    a = ap.parse_args()
    if len(set(a.order)) != len(a.order) or not {"A", "B", "D"} <= set(a.order):
        ap.error("--order needs A, B and D, each once, and optionally AB")
    for path in a.photos:
        try:
            _, _, drops = process(load(path), drops=len(a.order))
        except ValueError as e:
            print(f"{path}: not read, {e}")
            continue
        clumped = {k: d.grain >= a.grain for k, d in zip(a.order, drops)}
        name, agrees = blood_group(clumped)
        print(f"{path}: {name}" + ("" if agrees else "  (Anti-A,B drop disagrees, repeat the test)"))
        for k, d in zip(a.order, drops):
            print(f"  Anti-{'A,B' if k == 'AB' else k:4}{'clumped' if clumped[k] else 'smooth':8} grain {d.grain:5.1f}")
