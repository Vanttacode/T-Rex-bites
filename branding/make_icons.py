#!/usr/bin/env python3
"""Builds panel/static/icons.css from the Lucide icon set (ISC license).

    npm pack lucide-static@0.468.0 && tar xzf lucide-static-0.468.0.tgz
    python3 branding/make_icons.py package/icons

Every icon becomes a class: <i class="ic ic-tv"></i> draws the TV icon in the
color of the text around it. Add a name to ICONS and run it again.
"""
import re
import sys
from pathlib import Path
from urllib.parse import quote

ICONS = """
activity alarm-clock-plus arrow-down arrow-left arrow-right arrow-up bed cable calendar calendar-clock
calendar-days captions chart-column check chevron-down chevron-up circle-check circle-x clapperboard clock
copy copy-plus corner-down-right dices download eraser file-text film folder folder-open
grip-vertical hard-drive hash history hourglass languages layout-template library list
list-ordered lock log-out message-square minus monitor monitor-play moon music palette party-popper pencil pin
play plus power radio-tower redo-2 refresh-cw repeat save search send settings smartphone sparkles
timer trash-2 triangle-alert tv undo-2 upload usb volume-2 volume-x wifi wrench x
""".split()


def main(src):
    src = Path(src)
    out = ["/* Lucide icons (https://lucide.dev, ISC license). Made by branding/make_icons.py */"]
    for name in ICONS:
        svg = (src / f"{name}.svg").read_text()
        svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
        svg = re.sub(r'\s*class="[^"]*"', "", svg)
        svg = re.sub(r'\s*(width|height)="24"', "", svg)
        svg = svg.replace('stroke="currentColor"', 'stroke="#000"')
        svg = re.sub(r"\s+", " ", svg).replace("> <", "><").strip()
        out.append(f'.ic-{name}{{--i:url("data:image/svg+xml,{quote(svg, safe=" =:/;,")}")}}')
    dest = Path(__file__).resolve().parent.parent / "panel" / "static" / "icons.css"
    dest.write_text("\n".join(out) + "\n")
    print(dest, len(ICONS), "icons")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "package/icons")
