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


def lf(data):
    """Windows puede descargar los archivos con CRLF: eso no es una edición."""
    return data.replace(b"\r\n", b"\n")


def insert(readme, files, links=()):
    """Reemplaza el bloque anterior; si no hay, lo pone bajo el primer título."""
    if readme.startswith("\ufeff"):
        return "\ufeff" + insert(readme[1:], files, links)
    new, parts = block(files, links), split_block(readme)
    eol = "\r\n" if "\r\n" in readme else "\n"
    new = new.replace("\n", eol)
    if parts:
        return parts[0] + new + parts[1]
    title = re.search(r"\A\s*(?:<!--.*?-->\s*)*# [^\n]*(?:\n|\Z)", readme, re.S)
    head, rest = (readme[: title.end()].rstrip("\r\n") + eol * 2, readme[title.end() :]) if title else ("", readme)
    rest = rest.lstrip("\r\n")
    return f"{head}{new}{eol}{eol + rest if rest else ''}"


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
    """Si algo falla a mitad, deja todo como estaba. Solo reemplaza o borra lo que el kit generó y nadie ha tocado después."""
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
