#!/usr/bin/env python3
"""Printable A4 test chart (PDF) for scanner geometry and resolution checks.

Printers do not print at the paper edge and may offset the page slightly, so
the chart carries reference lines A (top) and B (left) whose distance to the
paper edge is measured once with a ruler. Everything else is found in the
scan relative to these lines:
  - start position (top/left offset) of the scan,
  - scale in both directions (crosses 180 mm / 250 mm apart),
  - skew (rulers left, centre and right),
  - resolution (line pair groups, Siemens star), grey and colour patches.
Requires pycairo. Usage: make_testchart.py [output.pdf]
"""
import math
import sys

import cairo

MM = 72 / 25.4          # PDF points per millimetre
W, H = 210.0, 297.0     # A4
A_Y = 12.0              # reference line A, mm from the top edge (nominal)
B_X = 12.0              # reference line B, mm from the left edge (nominal)
CROSS = [(20.0, 22.0), (200.0, 22.0), (20.0, 272.0), (200.0, 272.0)]  # 180 x 250 mm


def text(c, x, y, s, size=2.6, bold=False, align='left'):
    c.select_font_face('Sans', cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    ext = c.text_extents(s)
    dx = {'left': 0, 'center': -ext.width / 2, 'right': -ext.width}[align]
    c.move_to(x + dx, y)
    c.show_text(s)


def line(c, x0, y0, x1, y1, w=0.15):
    c.set_line_width(w)
    c.move_to(x0, y0)
    c.line_to(x1, y1)
    c.stroke()


def cross(c, x, y):
    line(c, x - 4, y, x + 4, y, .2)
    line(c, x, y - 4, x, y + 4, .2)
    c.arc(x, y, 2, 0, 2 * math.pi)
    c.set_line_width(.15)
    c.stroke()


def vruler(c, x, y0, y1, label=True):
    """Vertical ruler; ticks counted in mm from reference line A."""
    line(c, x, y0, x, y1, .15)
    for i in range(int(round(y1 - y0)) + 1):
        y = y0 + i
        d = round(y - A_Y)
        n = 3 if d % 10 == 0 else 2 if d % 5 == 0 else 1.2
        line(c, x, y, x + n, y, .12)
        if label and d % 10 == 0 and d:
            text(c, x + 3.5, y + .9, 'A%+d' % d, 2.2)


def hruler(c, y, x0, x1):
    """Horizontal ruler; ticks counted in mm from reference line B."""
    line(c, x0, y, x1, y, .15)
    for i in range(int(round(x1 - x0)) + 1):
        x = x0 + i
        d = round(x - B_X)
        n = 3 if d % 10 == 0 else 2 if d % 5 == 0 else 1.2
        line(c, x, y, x, y + n, .12)
        if d % 20 == 0 and d:
            text(c, x, y + 5.5, 'B%+d' % d, 2.2, align='center')


def line_pairs(c, x, y, lpmm, w=8.0, h=8.0):
    """Vertical and horizontal bar groups with lpmm line pairs per mm."""
    p = 1 / lpmm
    n = int(w / p)
    for i in range(n):  # vertical bars (horizontal resolution)
        c.rectangle(x + i * p, y, p / 2, h)
    for i in range(n):  # horizontal bars (vertical resolution)
        c.rectangle(x + w + 2, y + i * p, w, p / 2)
    c.fill()
    text(c, x + w + 1, y + h + 3, '%g lp/mm' % lpmm, 2.2, align='center')


def siemens_star(c, x, y, r, spokes=72):
    for i in range(spokes):
        a0 = 2 * math.pi * i / spokes
        if i % 2:
            continue
        c.move_to(x, y)
        c.arc(x, y, r, a0, a0 + 2 * math.pi / spokes)
        c.close_path()
    c.fill()
    c.arc(x, y, r, 0, 2 * math.pi)
    c.set_line_width(.15)
    c.stroke()


def main(path):
    surf = cairo.PDFSurface(path, W * MM, H * MM)
    c = cairo.Context(surf)
    c.scale(MM, MM)
    c.set_source_rgb(0, 0, 0)

    # Reference lines A and B
    line(c, B_X, A_Y, 200, A_Y, .4)
    line(c, B_X, A_Y, B_X, 285, .4)
    text(c, 60, A_Y - 1.5, 'Bezugslinie A', 2.6, True)
    text(c, B_X + 1.5, 150, 'B', 3, True)

    # Rulers: left, centre and right for skew; horizontal ruler below line A
    for x in (30.0, 105.0, 176.0):
        vruler(c, x, 4.0, 62.0)
    hruler(c, 66.0, B_X, 198.0)

    for x, y in CROSS:
        cross(c, x, y)

    # Instructions and measurement form
    y = 80
    text(c, 25, y, 'Testblatt HP Scanjet 200 – Geometrie und Auflösung', 4.2, True)
    lines = [
        'Drucken: A4, Größe 100 % / „Tatsächliche Größe“, NICHT „An Seite anpassen“.',
        'Nicht falten. Blatt flach und bündig in die Ecke an der Anschlagmarke legen, Deckel schließen.',
        'Mit dem Lineal nachmessen und notieren:',
    ]
    for i, s in enumerate(lines):
        text(c, 25, y + 7 + i * 5, s, 3)
    form = [
        'A: obere Papierkante bis Mitte Bezugslinie A  ______ mm   (Soll %g)' % A_Y,
        'B: linke Papierkante bis Mitte Bezugslinie B  ______ mm   (Soll %g)' % B_X,
        'Kreuze oben, Mitte zu Mitte (waagrecht)       ______ mm   (Soll 180)',
        'Kreuze links, Mitte zu Mitte (senkrecht)      ______ mm   (Soll 250)',
    ]
    for i, s in enumerate(form):
        text(c, 30, y + 24 + i * 6, s, 3)

    # Resolution: line pairs and Siemens stars
    y = 132
    text(c, 25, y, 'Auflösung (Linienpaare pro mm; Grenze bei 300 dpi ca. 5,9 / 600 dpi ca. 11,8 lp/mm)', 3, True)
    for i, lp in enumerate((1, 2, 3, 4, 5, 6, 8, 10)):
        line_pairs(c, 25 + (i % 4) * 42, y + 5 + (i // 4) * 16, lp)
    siemens_star(c, 50, y + 60, 18)
    siemens_star(c, 105, y + 60, 18, 144)
    siemens_star(c, 160, y + 60, 18, 36)

    # Grey wedge and colour patches
    y = 218
    text(c, 25, y, 'Graustufen (0–100 % Schwarz) und Farben', 3, True)
    for i in range(11):
        g = 1 - i / 10
        c.set_source_rgb(g, g, g)
        c.rectangle(25 + i * 14, y + 3, 14, 12)
        c.fill()
        c.set_source_rgb(0, 0, 0)
        text(c, 32 + i * 14, y + 19, '%d' % (i * 10), 2.2, align='center')
    c.rectangle(25, y + 3, 154, 12)
    c.set_line_width(.15)
    c.stroke()
    colours = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 0)]
    names = ['Rot', 'Grün', 'Blau', 'Cyan', 'Magenta', 'Gelb']
    for i, (rgb, n) in enumerate(zip(colours, names)):
        c.set_source_rgb(*rgb)
        c.rectangle(25 + i * 26, y + 25, 22, 12)
        c.fill()
        c.set_source_rgb(0, 0, 0)
        text(c, 36 + i * 26, y + 41, n, 2.4, align='center')

    # Bottom: horizontal ruler for the end of the page
    hruler(c, 281.0, B_X, 198.0)
    text(c, 105, 292, 'tools/make_testchart.py – Maße in mm ab Bezugslinie A (senkrecht) bzw. B (waagrecht)',
         2.2, align='center')
    surf.finish()


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'testblatt.pdf')
