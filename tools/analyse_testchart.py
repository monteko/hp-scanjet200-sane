#!/usr/bin/env python3
"""Measure a scan of the chart from make_testchart.py.

Finds reference lines A (top) and B (left) and the four crosses, then reports
in millimetres: where lines A/B lie in the scan, the scan's start position
relative to the paper edge (if the ruler measurements of A and B on paper are
given), the scale in X and Y and the skew.
Usage: analyse_testchart.py scan.png [--dpi N] [--paper-a MM] [--paper-b MM]
"""
import argparse
import math

import numpy as np
from PIL import Image

# Chart geometry (make_testchart.py), relative to lines A and B in mm.
A_Y, B_X = 12.0, 12.0
CROSS = [(20.0, 22.0), (200.0, 22.0), (20.0, 272.0), (200.0, 272.0)]


def dark(img):
    """Darkness 0..1 of a greyscale uint8 image."""
    return 1 - img.astype(np.float32) / 255


def peak(profile, lo, hi):
    """Sub-pixel centroid of the strongest dark peak in profile[lo:hi]."""
    lo, hi = max(0, int(lo)), min(len(profile), int(hi))
    seg = profile[lo:hi]
    i = int(seg.argmax())
    a, b = max(0, i - 4), min(len(seg), i + 5)
    w = np.clip(seg[a:b] - np.median(seg), 0, None)
    if w.sum() <= 0:
        raise ValueError('no line found')
    return lo + float((w * np.arange(a, b)).sum() / w.sum())


def line_a(d, px, x0_mm, x1_mm):
    """y (px) of line A measured within columns x0..x1 mm."""
    cols = d[:, int(x0_mm * px):int(x1_mm * px)]
    return peak(cols.mean(axis=1), 0, 40 * px)


def measure(path, dpi):
    img = np.asarray(Image.open(path).convert('L'))
    px = dpi / 25.4
    d = dark(img)
    # Line A between the rulers (avoid ticks); left and right part give skew.
    ya_l, ya_r = line_a(d, px, 40, 95), line_a(d, px, 115, 165)
    ya = (ya_l + ya_r) / 2
    skew = math.degrees(math.atan2(ya_r - ya_l, (140 - 67.5) * px))
    # Line B in rows clear of rulers and crosses (100..200 mm below the top).
    rows = d[int(ya + 100 * px):int(ya + 200 * px)]
    xb = peak(rows.mean(axis=0), 0, 40 * px)
    crosses = []
    for cx, cy in CROSS:
        ex, ey = xb + (cx - B_X) * px, ya + (cy - A_Y) * px
        r = int(6 * px)
        win = d[int(ey - r):int(ey + r), int(ex - r):int(ex + r)]
        if win.shape != (2 * r, 2 * r):
            crosses.append(None)
            continue
        # The arms are the strongest row/column in the window.
        yy = peak(win.mean(axis=1), 0, 2 * r) + int(ey - r)
        xx = peak(win.mean(axis=0), 0, 2 * r) + int(ex - r)
        crosses.append((xx, yy))
    return img.shape, px, ya, xb, skew, crosses


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scan')
    p.add_argument('--dpi', type=float, help='default: from the PNG metadata')
    p.add_argument('--paper-a', type=float, help='ruler: paper top edge to line A, mm')
    p.add_argument('--paper-b', type=float, help='ruler: paper left edge to line B, mm')
    a = p.parse_args()
    dpi = a.dpi or round(Image.open(a.scan).info.get('dpi', (300, 300))[0])
    shape, px, ya, xb, skew, crosses = measure(a.scan, dpi)
    print('%s: %dx%d px at %g dpi' % (a.scan, shape[1], shape[0], dpi))
    print('line A at y = %.2f mm, line B at x = %.2f mm, skew %.3f deg' % (ya / px, xb / px, skew))
    if a.paper_a is not None:
        print('scan starts %.2f mm %s the paper top edge'
              % (abs(a.paper_a - ya / px), 'below' if a.paper_a > ya / px else 'above'))
    if a.paper_b is not None:
        print('scan starts %.2f mm %s the paper left edge'
              % (abs(a.paper_b - xb / px), 'right of' if a.paper_b > xb / px else 'left of'))
    if all(crosses[:2]):
        dx = (crosses[1][0] - crosses[0][0]) / px
        print('crosses top, horizontal: %.2f mm (chart 180)' % dx)
    if crosses[0] and crosses[2]:
        dy = (crosses[2][1] - crosses[0][1]) / px
        print('crosses left, vertical:  %.2f mm (chart 250)' % dy)
    for (cx, cy), c in zip(CROSS, crosses):
        if c:
            print('  cross %3g/%3g mm: at %.2f / %.2f mm (relative to B/A: %+.2f / %+.2f)'
                  % (cx, cy, c[0] / px, c[1] / px, c[0] / px - xb / px, c[1] / px - ya / px))
        else:
            print('  cross %3g/%3g mm: outside the scan' % (cx, cy))


if __name__ == '__main__':
    main()
