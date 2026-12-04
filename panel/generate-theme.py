#!/usr/bin/env python3
import argparse
from math import hypot
from pathlib import Path

HEIGHT = 28
BORDER = 2
BUTTON = 22
RADIUS = 7.0
SAMPLES = 4
THICKNESS = 1.5
CORNER = 10

ACTIVE_TITLE = (32, 38, 42)
ACTIVE_LINE = (57, 66, 74)
INACTIVE_TITLE = (25, 29, 34)
INACTIVE_LINE = (42, 48, 54)
INACTIVE_BUTTON = (72, 81, 90)

COLORS = {
    "close": (255, 95, 87),
    "hide": (254, 188, 46),
    "maximize": (181, 126, 220),
    "maximize-toggled": (181, 126, 220),
    "shade": (86, 182, 194),
    "shade-toggled": (86, 182, 194),
    "stick": (122, 162, 247),
    "stick-toggled": (122, 162, 247),
}

GLYPHS = {
    "close": [((-2.6, -2.6), (2.6, 2.6)), ((-2.6, 2.6), (2.6, -2.6))],
    "hide": [((-3.0, 0.0), (3.0, 0.0))],
    "maximize": [((-3.0, 0.0), (3.0, 0.0)), ((0.0, -3.0), (0.0, 3.0))],
    "maximize-toggled": [((-2.2, -2.2), (2.2, -2.2)), ((2.2, -2.2), (2.2, 2.2)), ((2.2, 2.2), (-2.2, 2.2)), ((-2.2, 2.2), (-2.2, -2.2))],
    "shade": [((-3.0, -2.0), (3.0, -2.0))],
    "shade-toggled": [((-3.0, 2.0), (3.0, 2.0))],
    "stick": [((0.0, 0.0), (0.01, 0.0))],
    "stick-toggled": [((0.0, 0.0), (0.01, 0.0))],
}

MENU_GLYPH = [((-3.5, -1.5), (0.0, 2.0)), ((0.0, 2.0), (3.5, -1.5))]
MENU_COLORS = {"active": (184, 190, 196), "inactive": (126, 137, 149), "prelight": (255, 255, 255), "pressed": (255, 98, 102)}
STATES = ("active", "inactive", "prelight", "pressed")

THEMERC = """active_text_color=#e6e7e8
inactive_text_color=#7e8995
active_text_shadow_color=#191d22
inactive_text_shadow_color=#191d22
active_color_1=#20262a
active_color_2=#20262a
inactive_color_1=#191d22
inactive_color_2=#191d22
button_offset=8
button_spacing=2
full_width_title=true
maximized_offset=0
show_app_icon=false
title_horizontal_offset=0
title_shadow_active=false
title_shadow_inactive=false
title_vertical_offset_active=0
title_vertical_offset_inactive=0
"""


def distance(px, py, segment):
    (ax, ay), (bx, by) = segment
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def render(width, height, paint, background):
    count = SAMPLES * SAMPLES
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            total = [0, 0, 0]
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    color = paint(x + (sx + 0.5) / SAMPLES, y + (sy + 0.5) / SAMPLES) or background
                    for index in range(3):
                        total[index] += color[index]
            row.append(tuple(round(value / count) for value in total))
        rows.append(row)
    return rows


def scale(color, factor):
    return tuple(max(0, min(255, round(value * factor))) for value in color)


def lighten(color, amount):
    return tuple(round(value + (255 - value) * amount) for value in color)


def button_pixels(name, state):
    background = INACTIVE_TITLE if state == "inactive" else ACTIVE_TITLE
    center = BUTTON / 2.0
    if name == "menu":
        glyph = MENU_GLYPH
        glyph_color = MENU_COLORS[state]

        def paint(x, y):
            for segment in glyph:
                if distance(x - center, y - center, segment) <= THICKNESS / 2:
                    return glyph_color
            return None

        return render(BUTTON, BUTTON, paint, background)
    base = COLORS[name]
    if state == "inactive":
        fill, mark = INACTIVE_BUTTON, None
    elif state == "prelight":
        fill, mark = lighten(base, 0.18), scale(base, 0.22)
    elif state == "pressed":
        fill, mark = scale(base, 0.78), scale(base, 0.18)
    else:
        fill, mark = base, None
    glyph = GLYPHS[name]

    def paint(x, y):
        if mark is not None:
            for segment in glyph:
                if distance(x - center, y - center, segment) <= THICKNESS / 2:
                    return mark
        if hypot(x - center, y - center) <= RADIUS:
            return fill
        return None

    return render(BUTTON, BUTTON, paint, background)


def flat(width, height, title, line, top=True, left=False, right=False, bottom=False):
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            edge = (top and y == 0) or (left and x == 0) or (right and x == width - 1) or (bottom and y == height - 1)
            row.append(line if edge else title)
        rows.append(row)
    return rows


def frame_images(title, line):
    images = {}
    images["title-1"] = flat(3, HEIGHT, title, line, left=True)
    for index in (2, 3, 4):
        images["title-%d" % index] = flat(1, HEIGHT, title, line)
    images["title-5"] = flat(3, HEIGHT, title, line, right=True)
    images["top-left"] = flat(3, HEIGHT, title, line, left=True)
    images["top-right"] = flat(3, HEIGHT, title, line, right=True)
    images["left"] = flat(BORDER, 1, title, line, top=False, left=True)
    images["right"] = flat(BORDER, 1, title, line, top=False, right=True)
    images["bottom"] = flat(1, BORDER, title, line, top=False, bottom=True)
    images["bottom-left"] = flat(CORNER, BORDER, title, line, top=False, left=True, bottom=True)
    images["bottom-right"] = flat(CORNER, BORDER, title, line, top=False, right=True, bottom=True)
    return images


def xpm(name, pixels):
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-*/=#@%&$!?"
    codes = [first + second for first in alphabet for second in alphabet]
    palette = {}
    for row in pixels:
        for color in row:
            if color not in palette:
                palette[color] = codes[len(palette)]
    height, width = len(pixels), len(pixels[0])
    lines = ["/* XPM */", "static char *%s[] = {" % name.replace("-", "_"), '"%d %d %d 2",' % (width, height, len(palette))]
    for color, code in palette.items():
        lines.append('"%s c #%02x%02x%02x",' % ((code,) + color))
    for index, row in enumerate(pixels):
        lines.append('"' + "".join(palette[color] for color in row) + '"' + ("," if index < height - 1 else ""))
    lines.append("};")
    return "\n".join(lines) + "\n"


def generate(output):
    output.mkdir(parents=True, exist_ok=True)
    written = []

    def save(filename, pixels):
        path = output / (filename + ".xpm")
        path.write_text(xpm(filename, pixels), encoding="ascii")
        written.append(path)

    for state, (title, line) in (("active", (ACTIVE_TITLE, ACTIVE_LINE)), ("inactive", (INACTIVE_TITLE, INACTIVE_LINE))):
        for name, pixels in frame_images(title, line).items():
            save(name + "-" + state, pixels)
    for name in list(COLORS) + ["menu"]:
        for state in STATES:
            save(name + "-" + state, button_pixels(name, state))
    (output / "themerc").write_text(THEMERC, encoding="ascii")
    return written


def main():
    parser = argparse.ArgumentParser()
    root = Path(__file__).resolve().parent.parent
    parser.add_argument("--output", type=Path, default=root / "share/themes/SventOS/xfwm4")
    options = parser.parse_args()
    generate(options.output)


if __name__ == "__main__":
    main()
