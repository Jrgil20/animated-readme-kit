"""Paso 5: inserta las escenas en el README, entre marcas, sin tocar el resto."""

import re
from html import escape, unescape
from pathlib import Path

from .scenes import aria

START, END = "<!-- animated-readme:start -->", "<!-- animated-readme:end -->"
FOLDER = "assets/readme"
ORDER = ["hero", "tour", "terminal", "flow", "metrics"]


def block(files):
    parts = [START]
    for name in ORDER:
        if f"{name}.svg" in files:
            alt = escape(unescape(aria(files[f"{name}.svg"])), quote=True)
            parts.append(
                f'<picture>\n  <source media="(max-width: 600px)" srcset="./{FOLDER}/{name}-mobile.svg" />\n'
                f'  <img src="./{FOLDER}/{name}.svg" width="100%" alt="{alt}" />\n</picture>\n'
            )
    return "\n".join(parts) + END


def insert(readme, files):
    """Reemplaza el bloque anterior; si no hay, lo pone bajo el primer título."""
    new = block(files)
    if START in readme and END in readme:
        before, rest = readme.split(START, 1)
        return before + new + rest.split(END, 1)[1]
    title = re.search(r"\A\s*(?:<!--.*?-->\s*)*# [^\n]*\n", readme, re.S)
    at = title.end() if title else 0
    return f"{readme[:at]}\n{new}\n\n{readme[at:].lstrip(chr(10))}"


def write(target, readme_name, readme, files):
    target = Path(target)
    folder = target / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for name in ORDER:
        for suffix in ("", "-mobile"):
            (folder / f"{name}{suffix}.svg").unlink(missing_ok=True)
    for name, svg in files.items():
        (folder / name).write_text(svg, encoding="utf-8")
    (target / readme_name).write_text(insert(readme, files), encoding="utf-8")
