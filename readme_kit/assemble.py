"""Paso 5: inserta las escenas en el README, entre marcas, sin tocar el resto."""

import re
from html import escape, unescape
from pathlib import Path

from .collect import END, FOLDER, START
from .scenes import aria

ORDER = ["hero", "tour", "code", "terminal", "flow", "metrics", "history", "limits"]


def block(files, links=()):
    """La portada lleva al primer enlace si es una web; debajo van todos, porque dentro de un SVG no se puede pulsar."""
    parts = [START]
    home = next((link["url"] for link in links[:1] if link["url"].startswith("https://")), None)
    for name in [file.removesuffix(".svg") for file in files if not file.endswith("-mobile.svg")]:
        if name in ORDER:
            alt = escape(unescape(aria(files[f"{name}.svg"])), quote=True)
            picture = (
                f'<picture>\n  <source media="(max-width: 600px)" srcset="./{FOLDER}/{name}-mobile.svg" />\n'
                f'  <img src="./{FOLDER}/{name}.svg" width="100%" alt="{alt}" />\n</picture>'
            )
            if name == "hero" and home:
                picture = f'<a href="{escape(home)}">\n{picture}\n</a>'
            parts.append(picture + "\n")
            if name == "hero" and links:
                row = " · ".join(f'<a href="{escape(link["url"])}">{escape(link["text"])}</a>' for link in links)
                parts.append(f'<p align="center">{row}</p>\n')
    return "\n".join(parts) + END


def insert(readme, files, links=()):
    """Reemplaza el bloque anterior; si no hay, lo pone bajo el primer título."""
    new = block(files, links)
    if START in readme and END in readme:
        before, rest = readme.split(START, 1)
        return before + new + rest.split(END, 1)[1]
    title = re.search(r"\A\s*(?:<!--.*?-->\s*)*# [^\n]*\n", readme, re.S)
    at = title.end() if title else 0
    return f"{readme[:at]}\n{new}\n\n{readme[at:].lstrip(chr(10))}"


def write(target, readme_name, readme, files, links=()):
    target = Path(target)
    folder = target / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for name in ORDER:
        for suffix in ("", "-mobile"):
            (folder / f"{name}{suffix}.svg").unlink(missing_ok=True)
    for name, svg in files.items():
        (folder / name).write_text(svg, encoding="utf-8")
    (target / readme_name).write_text(insert(readme, files, links), encoding="utf-8")
