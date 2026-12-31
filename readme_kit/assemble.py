"""Paso 5: reparte las escenas por el README, cada una entre marcas, sin tocar el resto."""

import hashlib
import json
import os
import re
from html import escape, unescape
from pathlib import Path

from .collect import END, FOLDER, START, blocks
from .place import sections
from .scenes import aria

MANIFEST = "source/manifest.json"


def block(files, links=(), scene=None):
    """La portada lleva al primer enlace si es una web; debajo van todos, porque dentro de un SVG no se puede pulsar."""
    start, end = (f"{mark[:-4]} {scene} -->" if scene else mark for mark in (START, END))
    parts = [start]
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
    return "\n".join(parts) + end


def lf(data):
    """Windows puede descargar los archivos con CRLF: eso no es una edición."""
    return data.replace(b"\r\n", b"\n")


def insert(readme, files, links=(), places=None):
    """La portada reemplaza a la anterior o va bajo el primer título. Cada escena de `places` va bajo el título de su sección."""
    if readme.startswith("\ufeff"):
        return "\ufeff" + insert(readme[1:], files, links, places)
    eol, places = "\r\n" if "\r\n" in readme else "\n", places or {}
    for name, start, end in reversed(blocks(readme)):
        if name:
            readme = join(readme[:start], readme[end:], eol)
    top = {file: svg for file, svg in files.items() if scene_of(file) not in places}
    new, old = block(top, links).replace("\n", eol), blocks(readme)
    if old:
        readme = readme[: old[0][1]] + new + readme[old[0][2] :]
    else:
        title = re.search(r"\A\s*(?:<!--.*?-->\s*)*# [^\n]*(?:\n|\Z)", readme, re.S)
        head, rest = (readme[: title.end()].rstrip("\r\n") + eol * 2, readme[title.end() :]) if title else ("", readme)
        rest = rest.lstrip("\r\n")
        readme = f"{head}{new}{eol}{eol + rest if rest else ''}"
    parts = sections(readme)
    # De abajo arriba, para que lo insertado no mueva las posiciones que faltan.
    for spot in sorted(set(places.values()), reverse=True):
        after = readme[parts[spot][1] :]
        for scene in reversed([scene_of(file) for file in files if not file.endswith("-mobile.svg") and places.get(scene_of(file)) == spot]):
            own = {file: svg for file, svg in files.items() if scene_of(file) == scene}
            after = join(block(own, scene=scene).replace("\n", eol), after, eol)
        readme = join(readme[: parts[spot][1]], after, eol)
    return readme


def scene_of(file):
    return file.removesuffix(".svg").removesuffix("-mobile")


def join(before, after, eol):
    """Une con una línea en blanco: así quitar un bloque y volver a ponerlo deja el mismo texto."""
    after = after.lstrip("\r\n")
    return before.rstrip("\r\n") + (eol * 2 + after if after else eol)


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


def write(target, readme_name, readme, files, links=(), source=None, places=None):
    """Si algo falla a mitad, deja todo como estaba. Solo reemplaza o borra lo que el kit generó y nadie ha tocado después."""
    target = Path(target).resolve()
    final = insert(readme, files, links, places)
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
        if path.exists() and lf(path.read_bytes()) != wanted.get(name):
            if known.get(name) != digest(lf(path.read_bytes())):
                foreign.append(f"{FOLDER}/{name}")
            elif name not in wanted:
                stale.append(path)
    if foreign:
        raise ValueError(f"estos archivos no los generó el kit o los cambió alguien: {', '.join(foreign)}. Si los hizo una versión anterior del kit, bórralos y repite; si son tuyos, muévelos")
    wanted[MANIFEST] = (json.dumps({name: digest(data) for name, data in sorted(wanted.items())}, indent=2) + "\n").encode()
    outputs = {inside(target, f"{FOLDER}/{name}"): data for name, data in wanted.items()}
    outputs[inside(target, readme_name)] = final.encode()
    pending, before = [], {path: path.read_bytes() if path.exists() else None for path in [*outputs, *stale]}
    try:
        for path, data in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f".{path.name}.tmp")
            pending.append((temporary, path))
            temporary.write_bytes(data)
        for temporary, path in pending:
            os.replace(temporary, path)
        for path in stale:
            path.unlink()
    except BaseException:
        for path, data in before.items():
            if data is None:
                path.unlink(missing_ok=True)
            elif not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        raise
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)
