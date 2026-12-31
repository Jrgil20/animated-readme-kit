"""Paso 2: el guion. Todo lo que se afirma lleva archivo y cita textual.

`draft` lo deduce del README sin IA. Un agente puede mejorarlo (ver SKILL.md):
el verificador exige lo mismo a los dos.
"""

import re
import zlib
from html import unescape

from .collect import markdown_lines

ACCENTS = ["blue", "cyan", "violet", "amber", "green"]
MOTIFS = ["orbita", "senal", "blueprint"]
SCENES = ["hero", "tour", "code", "terminal", "flow", "metrics", "history", "limits"]
DEMOS = ["code", "terminal", "tour"]
MOST_SCENES = 4
# Para qué es la imagen: decide el tamaño por defecto, y la IA que escribe y dibuja lo recibe tal cual.
# `title` y `text` en píxeles; `art`, en % del dibujo.
USES = {
    "repo": {
        "sizes": {"title": 44, "text": 19, "art": 110},
        "context": (
            "Es la portada del README de su propio repositorio. Va sola, a todo el ancho, justo debajo del título del README, "
            "que GitHub escribe a 32 px, y encima del primer párrafo. Quien la ve ya está en el repositorio y acaba de leer el nombre: "
            "la imagen debe añadir qué hace el proyecto, no repetir el título. El dibujo se ve a unos 350 px de ancho, y a unos 290 en el teléfono."
        ),
    },
    "grid": {
        "sizes": {"title": 28, "text": 17, "art": 100},
        "context": (
            "Es una tarjeta entre otras de distintos proyectos, por ejemplo en un perfil de GitHub, bajo un título de sección de 24 px. "
            "Quien la ve aún no conoce el proyecto y compara varias de un vistazo: debe entenderse sola, sin el README al lado. "
            "El dibujo se ve a unos 280 px de ancho: una sola idea, pocas piezas y grandes, sin detalles finos."
        ),
    },
}
LIMITS = {"title": (20, 56), "text": (14, 22), "art": (70, 115)}
IMAGE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)[^)]*\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.I)
NOT_A_SCREENSHOT = re.compile(r"logo|icon|badge|shield|banner|avatar|favicon", re.I)
SPANISH = re.compile(r"\b(el|la|los|las|que|para|una|con|del|por)\b", re.I)
ENGLISH = re.compile(r"\b(the|and|that|for|with|this|from|is|of|to)\b", re.I)


def plain(text):
    """Quita el marcado de Markdown y deja el texto que se lee."""
    text = IMAGE.sub("", text)
    text = re.sub(r"!\[[^\]]*\](?:\[[^\]]*\])?", "", text)
    text = re.sub(r"^ {0,3}\[(?!\^)[^\]]+\]:\s*\S+.*$", "", text, flags=re.M)  # destinos de enlaces por referencia
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[*`]|(?<!\w)_+|_+(?!\w)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def without_code(markdown):
    return "".join(line for line, code in markdown_lines(markdown) if not code)


def available(brief):
    return [name for name in SCENES if name == "hero" or brief.get(name) not in (None, [])]


def use(brief):
    return (brief.get("cover") or {}).get("for", "repo")


def cover(brief):
    """Medidas de la portada: las del guion y, donde no diga nada, las propias de su uso."""
    return {**USES[use(brief)]["sizes"], **{key: value for key, value in (brief.get("cover") or {}).items() if key != "for"}}


def clean_path(src):
    return re.sub(r"^\./|^/", "", src.split("?")[0])


def images(markdown):
    """(texto alternativo, destino) de lo que el README enseña: ![a](b), ![a][ref], ![ref] y <img>."""
    text = without_code(markdown)
    found = IMAGE.findall(text)
    targets = {name.casefold(): src for name, src in reversed(re.findall(r"^ {0,3}\[([^\]]+)\]:\s*<?([^\s>]+)", text, re.M))}  # vale la primera
    for alt, name in re.findall(r"!\[([^\]]*)\](?:\[([^\]]*)\])?(?!\()", text):
        if (name or alt).casefold() in targets:
            found.append((alt, targets[(name or alt).casefold()]))
    for tag in HTML_IMAGE.findall(text):
        attributes = {key.lower(): unescape(value) for key, _, value in re.findall(r"""(?<![\w-])(src|alt)\s*=\s*(["'])(.*?)\2""", tag, re.I | re.S)}
        if "src" in attributes:
            found.append((attributes.get("alt", ""), attributes["src"]))
    return found


def shown_images(markdown):
    return {clean_path(src) for _, src in images(markdown)}


def shorten(text, limit):
    if len(text) <= limit:
        return text
    sentence = re.match(rf"^(.{{20,{limit - 1}}}?[.!?])(\s|$)", text)
    if sentence:
        return sentence.group(1)
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-(") + "…"


def language(markdown):
    text = without_code(markdown)
    spanish, english = len(SPANISH.findall(text)), len(ENGLISH.findall(text))
    if spanish == english:
        return "es" if re.search(r"[áéíóúñ¿¡]", text, re.I) else "en"
    return "es" if spanish > english else "en"


def first_paragraph(markdown):
    for block in re.split(r"\n\s*\n", without_code(markdown)):
        block = block.strip()
        if re.match(r"^(#|\||[-*+] |\d+\. |---|<)", block):
            continue
        text = plain(re.sub(r"^>\s?", "", block, flags=re.M))
        if len(text) >= 40 and " " in text:
            return text
    return ""


def screenshots(markdown, limit=5):
    shots, seen = [], set()
    for alt, src in images(markdown):
        path = clean_path(src)
        if "://" in src or path in seen or NOT_A_SCREENSHOT.search(path):
            continue
        if re.search(r"\.(png|jpe?g|webp)$", path, re.I) and alt.strip():
            seen.add(path)
            shots.append({"image": path, "caption": shorten(plain(alt), 80)})
    return shots[:limit]


def commands(markdown, name, limit=4):
    for block in re.findall(r"^```(?:bash|sh|shell|console)\s*\n(.*?)^```", markdown, re.S | re.M):
        lines = []
        for raw in block.splitlines():
            line = re.sub(r"\s{2,}#.*$", "", raw).strip().removeprefix("$ ")
            if line and not line.startswith("#") and not line.endswith("\\") and len(line) <= 72:
                lines.append({"text": line, "evidence": {"file": name, "quote": line}})
        block_quote = plain(block)
        for item in lines:
            if len(item["text"]) < 4:
                item["evidence"]["quote"] = block_quote
        if len(lines) >= 2:
            return lines[:limit]
    return []


def flow(markdown, name):
    """Una línea del README con la forma «a → b → c»."""
    for raw in markdown.splitlines():
        text = plain(raw.strip().lstrip("-> "))
        parts = [part.strip(" .:;") for part in re.split(r"\s*(?:→|-->|=>)\s*", text)]
        if 3 <= len(parts) <= 5 and all(2 <= len(part) <= 34 for part in parts):
            return [{"title": part, "evidence": {"file": name, "quote": text}} for part in parts]
    return []


def draft(repo):
    seed = zlib.crc32(repo.slug.encode())
    opening = first_paragraph(repo.readme)
    if opening:
        tagline = {"text": shorten(opening, 130), "evidence": {"file": repo.readme_name, "quote": shorten(opening, 130).rstrip("…")}}
    else:
        tagline = {"text": shorten(repo.description or repo.name, 130), "evidence": {"source": "github"}}
    shots = screenshots(repo.readme)
    return {
        "repo": repo.slug,
        "lang": language(repo.readme),
        "accent": ACCENTS[seed % len(ACCENTS)],
        "motif": MOTIFS[seed // 7 % len(MOTIFS)],
        "title": shorten(repo.name, 40),
        "tagline": tagline,
        "tour": shots,
        "terminal": commands(repo.readme, repo.readme_name),
        "flow": flow(without_code(repo.readme), repo.readme_name),
        "metrics": [],
    }
