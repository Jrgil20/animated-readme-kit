"""Paso 4: los controles. La IA propone; esto decide si pasa.

- Cada afirmación apunta a un archivo del repositorio y a una cita que existe allí.
- Cada número que se muestra aparece en su cita.
- El SVG solo usa elementos y atributos de una lista permitida.
"""

import json
import re
import xml.etree.ElementTree as ET

from .brief import ACCENTS, MOTIFS, plain
from .collect import FOLDER, safe_file, without_block
from .links import anchors, urls

SVG_NS = "{http://www.w3.org/2000/svg}"
MAX_ART, MAX_FILE = 40_000, 2_500_000
ELEMENTS = set(
    "svg g path rect circle ellipse line polyline polygon text tspan defs linearGradient radialGradient stop "
    "clipPath mask use style title animate animateTransform animateMotion mpath set pattern".split()
)
ATTRIBUTES = set(
    "id class style d x y x1 y1 x2 y2 cx cy r rx ry fx fy width height points viewBox transform fill stroke opacity offset "
    "fill-opacity stroke-opacity stroke-width stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset fill-rule clip-rule "
    "clip-path mask stop-color stop-opacity gradientUnits gradientTransform spreadMethod maskUnits clipPathUnits patternUnits patternTransform "
    "font-size font-weight font-family letter-spacing text-anchor dominant-baseline href pathLength transform-origin color display "
    "attributeName attributeType type from to by values keyTimes keySplines calcMode dur begin end repeatCount additive accumulate path rotate keyPoints "
    "vector-effect paint-order visibility preserveAspectRatio".split()
)
FORBIDDEN_CSS = re.compile(r"@import|@font-face|expression\s*\(|javascript:|\\|behavior\s*:|-moz-binding|<", re.I)
URL = re.compile(r"url\s*\(\s*['\"]?\s*([^)'\"\s]*)", re.I)
NAMES = ["hero", "tour", "code", "terminal", "flow", "metrics", "history", "limits"]
NUMBER = re.compile(r"(?<!\d)(?![23]D\b)\d+(?:[.,]\d+)*")  # «2D» y «3D» no son cifras


class Rejected(ValueError):
    """Lista de problemas redactada para que la IA pueda corregirlos."""

    def __init__(self, problems):
        self.problems = problems
        super().__init__("\n".join(f"- {problem}" for problem in problems))


# ------------------------------- GUION --------------------------------
def readings(token):
    """«10.900» puede ser 10900 o 10.9 según el idioma: se aceptan ambas lecturas."""
    values = {float(re.sub(r"[.,]", "", token))}
    for decimal, thousands in ((".", ","), (",", ".")):
        try:
            values.add(float(token.replace(thousands, "").replace(decimal, ".")))
        except ValueError:
            pass
    return values


def numbers(text):
    return [readings(token) for token in NUMBER.findall(text)]


def normal(text):
    return plain(text).casefold()


def check_claim(problems, repo, where, shown, evidence):
    if not isinstance(evidence, dict):
        problems.append(f"{where}: falta `evidence` con `file` y `quote`")
        return
    if evidence.get("source") == "github":
        return
    quote, name = evidence.get("quote"), evidence.get("file")
    if not isinstance(quote, str) or not isinstance(name, str) or len(quote.strip()) < 4:
        problems.append(f"{where}: `evidence` necesita `file` y una `quote` de 4 caracteres o más")
        return
    path = safe_file(repo.path, name)
    if path is None:
        problems.append(f"{where}: no existe el archivo {name}")
        return
    if path.is_relative_to((repo.path / FOLDER).resolve()):
        problems.append(f"{where}: {FOLDER}/ lo genera este kit y no sirve como fuente")
        return
    source = without_block(path.read_text(encoding="utf-8", errors="replace"))
    # También en crudo: `plain` quita las imágenes y con ellas su texto alternativo.
    if normal(quote) not in normal(source) and " ".join(quote.split()).casefold() not in " ".join(source.split()).casefold():
        problems.append(f"{where}: la cita no aparece en {name}: «{quote}»")
        return
    available = set().union(*numbers(quote)) if numbers(quote) else set()
    # El propio nombre del proyecto puede llevar cifras, como «mus3o».
    shown = re.sub(re.escape(repo.slug.split("/")[1]), "", shown, flags=re.I)
    for token in NUMBER.findall(shown):
        if not readings(token) & available:
            problems.append(f"{where}: el número {token} no está en la cita «{quote}»")


def check_brief(brief, repo):
    problems = []
    if not isinstance(brief, dict):
        raise Rejected(["El guion debe ser un objeto JSON"])
    known = {"repo", "lang", "accent", "motif", "title", "tagline", "badge", "tour", "terminal", "flow", "metrics", "code", "limits", "links", "history", "scenes"}
    for key in sorted(set(brief) - known):
        problems.append(f"Campo desconocido: {key}")
    if brief.get("repo") != repo.slug:
        problems.append(f"`repo` debe ser {repo.slug}")
    for key, options in (("lang", ["es", "en"]), ("accent", ACCENTS), ("motif", MOTIFS)):
        if brief.get(key) not in options:
            problems.append(f"`{key}` debe ser uno de {options}")
    if not isinstance(brief.get("title"), str) or not 1 <= len(brief["title"]) <= 40:
        problems.append("`title` debe tener entre 1 y 40 caracteres")

    def text_of(item, key, where):
        if not isinstance(item, dict) or not isinstance(item.get(key), str) or not item[key].strip():
            problems.append(f"{where}: falta `{key}`")
            return ""
        return item[key]

    for key in ("tagline", "badge"):
        if key in brief or key == "tagline":
            item = brief.get(key)
            shown = text_of(item, "text", key)
            if shown:
                check_claim(problems, repo, key, shown, item.get("evidence"))
    limits = {"tour": (0, 7), "terminal": (0, 5), "flow": (0, 5), "metrics": (0, 6), "limits": (0, 6), "links": (0, 5)}
    lists = {}
    for key, (low, high) in limits.items():
        items = brief.get(key, [])
        if not isinstance(items, list) or not low <= len(items) <= high:
            problems.append(f"`{key}` debe ser una lista de hasta {high} elementos")
            items = []
        lists[key] = items
    if lists["flow"] and len(lists["flow"]) < 3:
        problems.append("`flow` necesita entre 3 y 5 pasos, o ninguno")
    for i, item in enumerate(lists["tour"]):
        where = f"tour[{i}]"
        text_of(item, "caption", where)
        image = text_of(item, "image", where)
        path = safe_file(repo.path, image) if image else None
        if image and path is None:
            problems.append(f"{where}: no existe la imagen {image}")
        elif path and path.read_bytes()[:40].startswith(b"version https://git-lfs"):
            problems.append(f"{where}: {image} está en Git LFS y no se descargó; elige otra")
        # La leyenda describe una imagen, pero si trae cifras deben tener fuente.
        if isinstance(item, dict) and (item.get("evidence") or NUMBER.search(str(item.get("caption", "")))):
            alt = item.get("evidence") or {"file": repo.readme_name, "quote": item.get("caption", "")}
            check_claim(problems, repo, where, str(item.get("caption", "")), alt)
    for key, field in (("terminal", "text"), ("flow", "title"), ("limits", "title")):
        for i, item in enumerate(lists[key]):
            shown = text_of(item, field, f"{key}[{i}]")
            if shown:
                check_claim(problems, repo, f"{key}[{i}]", f"{shown} {item.get('detail', '')}", item.get("evidence"))
    for i, item in enumerate(lists["metrics"]):
        where = f"metrics[{i}]"
        shown = text_of(item, "label", where)
        if not shown:
            continue
        if "value" in item:
            values = [item["value"]]
        elif all(isinstance(item.get(side), dict) for side in ("before", "after")):
            values = [item[side].get("value") for side in ("before", "after")]
            for side in ("before", "after"):
                text_of(item[side], "label", f"{where}.{side}")
            if any(not isinstance(item[side].get("label"), str) for side in ("before", "after")):
                continue
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in values):
                problems.append(f"{where}: `before.value` y `after.value` deben ser números")
                continue
            top = item.get("max") or max(values)
            if not isinstance(top, (int, float)) or top <= 0 or top < max(values):
                problems.append(f"{where}: `max` debe ser mayor o igual que los valores")
                continue
            if item.get("max"):
                values.append(item["max"])
        else:
            problems.append(f"{where}: usa `value`, o bien `before` y `after`")
            continue
        note = item.get("note", "")
        if note and item.get("note_evidence"):
            check_claim(problems, repo, f"{where}.note", note, item["note_evidence"])
            note = ""
        named = [str(item.get("unit", ""))] + [str(item[side]["label"]) for side in ("before", "after") if side in item]
        described = " ".join([shown, note, *named, *(f"{v:g}" if isinstance(v, (int, float)) else str(v) for v in values)])
        check_claim(problems, repo, where, described, item.get("evidence"))
    for i, item in enumerate(lists["links"]):
        where = f"links[{i}]"
        text, url = text_of(item, "text", where), text_of(item, "url", where)
        if len(text) > 24:
            problems.append(f"{where}: el texto del enlace pasa de 24 caracteres")
        if url.startswith("#"):
            if url[1:] not in anchors(repo.readme):
                problems.append(f"{where}: ningún título del README produce {url}")
        elif url and (not url.startswith("https://") or url not in urls(repo.readme)):
            problems.append(f"{where}: {url} no es un enlace https del README")
    scenes = brief.get("scenes")
    if scenes is not None:
        have = [name for name in NAMES if name == "hero" or brief.get(name) not in (None, [])]
        if not isinstance(scenes, list) or not scenes or scenes[0] != "hero" or len(set(map(str, scenes))) != len(scenes):
            problems.append("`scenes` es una lista sin repetir que empieza por `hero`")
        else:
            problems += [f"`scenes` pide {name}, pero el guion no la tiene; hay: {', '.join(have)}" for name in scenes if name not in have]
    story = brief.get("history")
    if story is not None and (not isinstance(story, dict) or set(story) - {"title"} or not isinstance(story.get("title", ""), str)):
        problems.append("`history` es un objeto con `title` opcional; las cifras las calcula el código")
    elif story and NUMBER.search(story.get("title", "")):
        problems.append("`history.title` no lleva cifras: las calcula el código a partir de git")
    if brief.get("code") is not None:
        check_code(problems, repo, brief["code"], text_of)
    if problems:
        raise Rejected(problems)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from strings(child)


def contains_code(path, code):
    """El fragmento debe ser continuo y exacto. En JSON y JSONL se busca en el texto ya decodificado."""
    source = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if code in source:
        return True
    try:
        if path.suffix == ".json":
            return any(code in text for text in strings(json.loads(source)))
        if path.suffix == ".jsonl":
            return any(code in text for line in source.splitlines() if line.strip() for text in strings(json.loads(line)))
    except ValueError:
        pass
    return False


def check_code(problems, repo, item, text_of):
    title = text_of(item, "title", "code")
    if not isinstance(item, dict):
        return
    if title or item.get("note"):
        check_claim(problems, repo, "code", f"{title} {item.get('note', '')}", item.get("evidence"))
    for side in ("before", "after"):
        where, block = f"code.{side}", item.get(side)
        text_of(block, "label", where)
        code, name = text_of(block, "code", where), text_of(block, "file", where)
        if not code or not name:
            continue
        lines = code.split("\n")
        if len(lines) > 16:
            problems.append(f"{where}: máximo 16 líneas; elige un fragmento más corto")
        if not all(isinstance(n, int) and 1 <= n <= len(lines) for n in block.get("mark", [])):
            problems.append(f"{where}: `mark` lleva números de línea del fragmento")
        path = safe_file(repo.path, name)
        if path is None:
            problems.append(f"{where}: no existe el archivo {name}")
        elif not contains_code(path, code):
            problems.append(f"{where}: el fragmento no está tal cual en {name}")


# -------------------------------- SVG ---------------------------------
def _css(problems, text, where):
    if FORBIDDEN_CSS.search(text):
        problems.append(f"{where}: CSS no permitido (@import, @font-face, escapes o JavaScript)")
    for target in URL.findall(text):
        if not target.startswith("#"):
            problems.append(f"{where}: url() solo puede apuntar a un id del propio dibujo")


def parse_svg(text, problems):
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet", text, re.I):
        problems.append("No se permiten DOCTYPE, entidades ni hojas de estilo externas")
        return None
    try:
        return ET.fromstring(text)
    except ET.ParseError as error:
        problems.append(f"El XML no es válido: {error}")
        return None


def check_svg(text, images=False):
    problems = []
    root = parse_svg(text, problems)
    if root is None:
        raise Rejected(problems)
    for node in root.iter():
        name = node.tag.removeprefix(SVG_NS) if isinstance(node.tag, str) else "?"
        allowed = ELEMENTS | ({"image"} if images else set())
        if name not in allowed or (isinstance(node.tag, str) and not node.tag.startswith(SVG_NS)):
            problems.append(f"Elemento no permitido: <{name}>")
            continue
        if name == "style":
            _css(problems, node.text or "", "<style>")
        for key, value in node.attrib.items():
            if images and key in {"role", "aria-label"}:
                continue
            if key not in ATTRIBUTES:
                problems.append(f"Atributo no permitido en <{name}>: {key.split('}')[-1]}")
            elif key == "href" and not value.startswith("#") and not (images and name == "image" and value.startswith("data:image/jpeg;base64,")):
                problems.append(f"<{name}>: href solo puede apuntar a un id del propio dibujo")
            elif key == "attributeName" and value.strip().lower() in {"href", "xlink:href", "style"}:
                problems.append(f"<{name}>: no se puede animar {value}")
            elif key != "href":
                _css(problems, value, f"<{name} {key}>")
    if problems:
        raise Rejected(list(dict.fromkeys(problems)))
    return root


def check_art(text):
    """La ilustración de la IA: 360 x 270, animada, autocontenida y sin colisiones de estilo."""
    problems = []
    if len(text.encode()) > MAX_ART:
        problems.append(f"El dibujo pesa más de {MAX_ART // 1000} KB; simplifícalo")
    root = check_svg(text)
    if root.tag != f"{SVG_NS}svg" or root.get("viewBox") != "0 0 360 270":
        problems.append('La raíz debe ser <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270">')
    css = " ".join(node.text or "" for node in root.iter(f"{SVG_NS}style"))
    if "animation" not in css:
        problems.append("El dibujo no tiene ninguna animación")
    if any(node.tag.removeprefix(SVG_NS) in {"animate", "animateTransform", "animateMotion", "set"} for node in root.iter()):
        problems.append("Anima con CSS @keyframes, no con <animate>: es lo único que se detiene cuando alguien pide menos movimiento")
    if "infinite" not in css:
        problems.append("Al menos una animación debe repetirse sin fin")
    names = [node.get("id") for node in root.iter() if node.get("id")]
    names += [name for node in root.iter() for name in (node.get("class") or "").split()]
    names += re.findall(r"@keyframes\s+([\w-]+)", css)
    names += re.findall(r"[.#]([A-Za-z_][\w-]*)\s*[,{:.\s]", re.sub(r"\{[^{}]*\}", "{}", css))
    wrong = sorted({name for name in names if not name.startswith("art-")})
    if wrong:
        problems.append(f"Ids, clases y keyframes deben empezar por `art-`: {', '.join(wrong[:8])}")
    for selector in re.findall(r"([^{}]+)\{", re.sub(r"@keyframes[^{]+\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)):
        if not selector.strip().startswith("@") and any(not re.match(r"\s*[.#]art-", part) for part in selector.split(",")):
            problems.append(f"Selector demasiado amplio: {selector.strip()[:60]}")
    if problems:
        raise Rejected(problems)
    return root


def check_files(files):
    for name, svg in files.items():
        if len(svg.encode()) > MAX_FILE:
            raise Rejected([f"{name} pesa más de {MAX_FILE / 1e6:g} MB; usa menos capturas"])
        try:
            check_svg(svg, images=True)
        except Rejected as error:
            raise Rejected([f"{name}: {problem}" for problem in error.problems]) from None
