"""Paso 5: inserta las escenas en el README, entre marcas, sin tocar el resto."""

import hashlib
import json
import os
import re
from html import escape, unescape
from pathlib import Path

from .collect import END, FOLDER, START, split_block
from .scenes import aria

MANIFEST = "source/manifest.json"


def block(files, links=()):
    """La portada lleva al primer enlace si es una web; debajo van todos, porque dentro de un SVG no se puede pulsar."""
    parts = [START]
    home = next((link["url"] for link in links[:1] if link["url"].startswith("https://")), None)
    for name in [file.removesuffix(".svg") for file in files if not file.endswith("-mobile.svg")]:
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
    new, parts = block(files, links), split_block(readme)
    if parts:
        return parts[0] + new + parts[1]
    title = re.search(r"\A\s*(?:<!--.*?-->\s*)*# [^\n]*(?:\n|\Z)", readme, re.S)
    head, rest = (readme[: title.end()].rstrip("\n") + "\n\n", readme[title.end() :]) if title else ("", readme)
    return f"{head}{new}\n\n{rest.lstrip(chr(10))}"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inside(root, relative):
    """Ruta de escritura sin enlaces simbólicos: un repositorio ajeno no decide dónde se escribe."""
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"{path} es un enlace simbólico; no se escribe a través de él")
    return path


def write(target, readme_name, readme, files, links=(), source=None):
    """Escribe todo o nada. Solo reemplaza o borra lo que el kit generó y nadie ha tocado después."""
    target = Path(target).resolve()
    final = insert(readme, files, links)
    wanted = {name: svg.encode() for name, svg in files.items()}
    wanted |= {f"source/{name}": text.encode() for name, text in (source or {}).items()}
    manifest = inside(target, f"{FOLDER}/{MANIFEST}")
    try:
        known = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    except ValueError:
        raise ValueError(f"{manifest} está dañado; recupéralo de git") from None
    if not isinstance(known, dict) or any(".." in Path(name).parts or Path(name).is_absolute() for name in known):
        raise ValueError(f"{manifest} está dañado; recupéralo de git")
    foreign, stale = [], []
    for name in sorted(set(wanted) | set(known)):
        path = inside(target, f"{FOLDER}/{name}")
        if path.exists() and path.read_bytes() != wanted.get(name):
            if known.get(name) != digest(path.read_bytes()):
                foreign.append(f"{FOLDER}/{name}")
            elif name not in wanted:
                stale.append(path)
    if foreign:
        raise ValueError(f"estos archivos no los generó el kit o los cambió alguien: {', '.join(foreign)}. Muévelos o bórralos y repite")
    wanted[MANIFEST] = (json.dumps({name: digest(data) for name, data in sorted(wanted.items())}, indent=2) + "\n").encode()
    outputs = {inside(target, f"{FOLDER}/{name}"): data for name, data in wanted.items()}
    outputs[inside(target, readme_name)] = final.encode()
    pending = []
    try:
        for path, data in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f".{path.name}.tmp")
            temporary.write_bytes(data)
            pending.append((temporary, path))
        for temporary, path in pending:
            os.replace(temporary, path)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)
    for path in stale:
        path.unlink()
