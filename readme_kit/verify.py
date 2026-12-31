"""Paso 4: los controles. La IA propone; esto decide si pasa.

- Cada afirmación apunta a un archivo del repositorio y a una cita que existe allí.
- Cada número que se muestra aparece en su cita.
- El SVG solo usa elementos, atributos, propiedades y funciones de una lista permitida.
"""

import re
import xml.etree.ElementTree as ET
from decimal import Decimal

from .brief import ACCENTS, DEMOS, LIMITS, MOST_SCENES, MOTIFS, SCENES, USES, available, plain
from .collect import safe_file, without_block
from .evidence import contains, contains_code, figures, matched, read_source, readings, values_in
from .links import anchors, urls
from .place import TOP, named, sections

SVG_NS = "{http://www.w3.org/2000/svg}"
MAX_ART, MAX_FILE = 40_000, 2_500_000
ELEMENTS = set(
    "svg g path rect circle ellipse line polyline polygon text tspan defs linearGradient radialGradient stop "
    "clipPath mask use switch style title animate animateTransform animateMotion mpath set pattern".split()
)
ATTRIBUTES = set(
    "id class style d x y x1 y1 x2 y2 cx cy r rx ry fx fy width height points viewBox transform fill stroke opacity offset "
    "fill-opacity stroke-opacity stroke-width stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset fill-rule clip-rule "
    "clip-path mask stop-color stop-opacity gradientUnits gradientTransform spreadMethod maskUnits clipPathUnits patternUnits patternTransform "
    "font-size font-weight font-family letter-spacing text-anchor dominant-baseline href pathLength transform-origin color display "
    "attributeName attributeType type from to by values keyTimes keySplines calcMode dur begin end repeatCount additive accumulate path rotate keyPoints "
    "systemLanguage vector-effect paint-order visibility preserveAspectRatio".split()
)
FORBIDDEN_CSS = re.compile(r"@import|@font-face|expression\s*\(|javascript:|\\|behavior\s*:|-moz-binding|<", re.I)
FUNCTIONS = set("url var calc translate translatex translatey scale scalex scaley rotate skewx skewy matrix cubic-bezier steps rgb rgba hsl hsla".split())
PROPERTIES = set(
    "transform transform-origin transform-box opacity fill stroke fill-opacity stroke-opacity stroke-width stroke-linecap stroke-linejoin "
    "stroke-dasharray stroke-dashoffset stop-color stop-opacity visibility display color animation animation-name animation-duration "
    "animation-delay animation-timing-function animation-iteration-count animation-direction animation-fill-mode".split()
)
URL = re.compile(r"url\s*\(\s*['\"]?\s*([^)'\"\s]*)", re.I)


class Rejected(ValueError):
    """Lista de problemas redactada para que la IA pueda corregirlos."""

    def __init__(self, problems):
        self.problems = problems
        super().__init__("\n".join(f"- {problem}" for problem in problems))


# ------------------------------- GUION --------------------------------
CLAIM = {"text": str, "evidence": dict}
SIDE = {"label": str, "value": (int, float)}
FRAGMENT = {"label": str, "file": str, "code": str, "mark": list}
SHAPE = {
    "repo": str, "lang": str, "accent": str, "motif": str, "title": str, "scenes": [str], "tagline": CLAIM, "badge": CLAIM,
    "tour": [{"image": str, "caption": str, "evidence": dict}],
    "links": [{"text": str, "url": str}],
    "terminal": [CLAIM],
    "flow": [{"title": str, "detail": str, "evidence": dict}],
    "limits": [{"title": str, "detail": str, "evidence": dict}],
    "metrics": [{"label": str, "value": (int, float, str), "before": SIDE, "after": SIDE, "max": (int, float), "unit": str, "note": str, "evidence": dict, "note_evidence": dict}],
    "code": {"title": str, "note": str, "evidence": dict, "before": FRAGMENT, "after": FRAGMENT},
    "history": {"title": str}, "places": dict, "cover": dict, "translations": dict,
}
OPTIONAL = {"evidence", "note_evidence", "detail", "note", "unit", "max", "value", "before", "after", "mark", "title"}
TOP_REQUIRED = {"repo", "lang", "accent", "motif", "title", "tagline"}


def check_shape(value, shape, where, problems):
    """Tipos y campos. Un `null` en un campo opcional equivale a no ponerlo."""
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            problems.append(f"{where}: debe ser un objeto")
            return
        for key in [key for key, item in value.items() if item is None]:
            del value[key]
        for key in sorted(set(map(str, value)) - set(shape)):
            problems.append(f"{where}: campo desconocido `{key}`")
        for key, kind in shape.items():
            path = f"{where}.{key}" if where != "guion" else key
            if key in value:
                check_shape(value[key], kind, path, problems)
            elif (where == "guion" and key in TOP_REQUIRED) or (where != "guion" and (shape is SIDE or key not in OPTIONAL)):
                problems.append(f"{where}: falta `{key}`")
    elif isinstance(shape, list):
        if not isinstance(value, list):
            problems.append(f"{where}: debe ser una lista")
            return
        for i, item in enumerate(value):
            check_shape(item, shape[0], f"{where}[{i}]", problems)
    elif shape is dict or shape is list:
        if not isinstance(value, shape):
            problems.append(f"{where}: debe ser {'un objeto' if shape is dict else 'una lista'}")
    elif not isinstance(value, shape) or isinstance(value, bool) or value != value or value in (float("inf"), float("-inf")):
        problems.append(f"{where}: debe ser {'texto' if shape is str else 'un número'}")
    elif isinstance(value, str) and (not value.strip() or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value)):
        problems.append(f"{where}: está vacío o lleva caracteres de control")


def check_claim(problems, repo, where, shown, evidence, values=(), image=None):
    if not evidence:
        problems.append(f"{where}: falta `evidence` con `file` y `quote`")
        return
    if evidence.get("source") == "github":
        # Solo sirve la descripción del repositorio, y solo para repetirla.
        text = plain(shown).rstrip("…")
        if where != "tagline" or text != plain(repo.name) and not contains(plain(repo.description), text, opening=True):
            problems.append(f"{where}: `source: github` solo sirve en `tagline` para copiar la descripción del repositorio")
        return
    quote, name = evidence.get("quote"), evidence.get("file")
    if not isinstance(quote, str) or not isinstance(name, str):
        problems.append(f"{where}: `evidence` necesita `file` y `quote`")
        return
    source, trouble = read_source(repo, name)
    if trouble:
        problems.append(f"{where}: {trouble}")
        return
    # El texto alternativo describe una imagen: solo respalda la leyenda de esa imagen.
    seen = matched(source, quote, image)
    if seen is None:
        problems.append(f"{where}: la cita no aparece en {name}, o tiene menos de 4 caracteres legibles: «{quote}»")
        return
    known = values_in(seen)
    # El propio nombre del proyecto puede llevar cifras, como «mus3o».
    for token in figures(re.sub(re.escape(repo.name), "", shown, flags=re.I)):
        if not readings(token) & known:
            problems.append(f"{where}: el número {token} no está en la cita «{quote}»")
    for value in values:
        if Decimal(str(value)) not in known:
            problems.append(f"{where}: el número {value} no está en la cita «{quote}»")


def check_name(problems, repo, where, text):
    """Nombres y rótulos sin cita propia: si traen cifras, deben estar escritos así en el README."""
    rest = re.sub(re.escape(repo.name), "", text, flags=re.I)
    if figures(rest) and not contains(plain(without_block(repo.readme)), plain(text)):
        problems.append(f"{where}: «{text}» lleva una cifra y no aparece así en el README")


def check_brief(brief, repo, gallery=False):
    """`gallery` levanta el tope de escenas para generar el muestrario completo."""
    problems = []
    check_shape(brief, SHAPE, "guion", problems)
    if problems:
        raise Rejected(problems)
    if brief["repo"].casefold() != repo.slug.casefold():
        problems.append(f"`repo` debe ser {repo.slug}")
    for key, options in (("lang", ["es", "en"]), ("accent", ACCENTS), ("motif", MOTIFS)):
        if brief[key] not in options:
            problems.append(f"`{key}` debe ser uno de {options}")
    if len(brief["title"]) > 40:
        problems.append("`title` debe tener entre 1 y 40 caracteres")
    check_name(problems, repo, "title", brief["title"])
    for key in ("tagline", "badge"):
        if key in brief:
            check_claim(problems, repo, key, brief[key]["text"], brief[key].get("evidence"))
    for key, most in {"tour": 7, "terminal": 5, "flow": 5, "metrics": 6, "limits": 6, "links": 5}.items():
        if len(brief.get(key, [])) > most:
            problems.append(f"`{key}` admite hasta {most} elementos")
    if 0 < len(brief.get("flow", [])) < 3:
        problems.append("`flow` necesita entre 3 y 5 pasos, o ninguno")
    for i, item in enumerate(brief.get("tour", [])):
        where, path = f"tour[{i}]", safe_file(repo.path, item["image"])
        if path is None:
            problems.append(f"{where}: no existe la imagen {item['image']}")
        elif path.read_bytes()[:40].startswith(b"version https://git-lfs"):
            problems.append(f"{where}: {item['image']} está en Git LFS y no se descargó; elige otra")
        # La leyenda describe una imagen, pero si trae cifras deben tener fuente.
        if item.get("evidence") or figures(item["caption"]):
            check_claim(problems, repo, where, item["caption"], item.get("evidence") or {"file": repo.readme_name, "quote": item["caption"]}, image=item["image"])
    for key, field in (("terminal", "text"), ("flow", "title"), ("limits", "title")):
        for i, item in enumerate(brief.get(key, [])):
            if field not in item:
                problems.append(f"{key}[{i}]: falta `{field}`")
            else:
                check_claim(problems, repo, f"{key}[{i}]", f"{item[field]} {item.get('detail', '')}", item.get("evidence"))
    for i, item in enumerate(brief.get("metrics", [])):
        check_metric(problems, repo, f"metrics[{i}]", item)
    for i, item in enumerate(brief.get("links", [])):
        where, url = f"links[{i}]", item["url"]
        if len(item["text"]) > 24:
            problems.append(f"{where}: el texto del enlace pasa de 24 caracteres")
        check_name(problems, repo, where, item["text"])
        own = without_block(repo.readme)
        if url.startswith("#"):
            if url[1:] not in anchors(own):
                problems.append(f"{where}: ningún título del README produce {url}")
        elif url not in urls(own):
            problems.append(f"{where}: {url} no es un enlace https del README")
    check_places(problems, repo, brief.get("places", {}))
    check_cover(problems, brief.get("cover", {}))
    check_translations(problems, brief)
    if "scenes" in brief:
        check_scenes(problems, brief, gallery)
    if figures(brief.get("history", {}).get("title", "")):
        problems.append("`history.title` no lleva cifras: las calcula el código a partir de git")
    if "code" in brief:
        check_code(problems, repo, brief["code"])
    if problems:
        raise Rejected(problems)


def check_places(problems, repo, places):
    own = without_block(repo.readme)
    for scene, title in places.items():
        if scene not in SCENES[1:] or not isinstance(title, str):
            problems.append(f"places.{scene}: usa el nombre de una escena, sin `hero`, y el título de su sección")
        elif title != TOP and (trouble := named(own, title)[1]):
            problems.append(f"places.{scene}: {trouble}: «{title}». Hay: {', '.join(name for name, _, _ in sections(own))}")


def check_translations(problems, brief):
    """Una traducción no tiene cita propia: se exige completa, con la misma forma y con las mismas cifras que el original."""
    for lang, texts in brief.get("translations", {}).items():
        where = f"translations.{lang}"
        if lang not in ("es", "en") or lang == brief["lang"]:
            problems.append(f"{where}: usa `es` o `en`, distinto de `lang`")
        elif not isinstance(texts, dict):
            problems.append(f"{where}: debe ser un objeto")
        else:
            own = {key: brief[key] for key in TRANSLATED if brief.get(key)}
            _same(problems, where, {key: _texts(value) for key, value in own.items()}, texts)


TRANSLATED = ("tagline", "badge", "flow", "metrics", "limits", "code")


def _texts(value):
    """Solo lo que se lee: sin citas, valores, código ni archivos."""
    if isinstance(value, list):
        return [_texts(item) for item in value]
    if isinstance(value, dict) and ("text" in value or ("label" in value and ("code" in value or set(value) == {"label", "value"}))):
        return value.get("text", value.get("label"))
    if isinstance(value, dict):
        return {key: _texts(item) for key, item in value.items() if key in ("title", "detail", "label", "note", "unit", "before", "after") and item not in (None, "")}
    return value


def _same(problems, where, own, other):
    if isinstance(own, str):
        if not isinstance(other, str) or not other.strip():
            problems.append(f"{where}: falta la traducción de «{own}»")
            return
        left = figures(other)
        for token in figures(own):
            match = next((item for item in left if readings(item) & readings(token)), None)
            if match is None:
                problems.append(f"{where}: falta el número {token} del original «{own}»")
            else:
                left.remove(match)
        problems += [f"{where}: el número {token} no está en el original «{own}»" for token in left]
    elif isinstance(own, list):
        if not isinstance(other, list) or len(other) != len(own):
            problems.append(f"{where}: debe tener {len(own)} elementos, como el original")
            return
        for i, (one, two) in enumerate(zip(own, other)):
            _same(problems, f"{where}[{i}]", one, two)
    elif not isinstance(other, dict):
        problems.append(f"{where}: debe ser un objeto con {', '.join(own)}")
    else:
        problems += [f"{where}: sobra `{key}`; se traducen {', '.join(own)}" for key in other if key not in own]
        for key, value in own.items():
            _same(problems, f"{where}.{key}", value, other.get(key))


def check_cover(problems, sizes):
    for key, value in sizes.items():
        if key == "for":
            if value not in list(USES):
                problems.append(f"cover.for: debe ser uno de {list(USES)}")
        elif key not in LIMITS:
            problems.append(f"cover: campo desconocido `{key}`; hay: for, {', '.join(LIMITS)}")
        elif type(value) is not int or not LIMITS[key][0] <= value <= LIMITS[key][1]:
            problems.append(f"cover.{key}: debe ser un entero entre {LIMITS[key][0]} y {LIMITS[key][1]}")


def check_scenes(problems, brief, gallery):
    scenes, have = brief["scenes"], available(brief)
    if not scenes or scenes[0] != "hero" or len(set(scenes)) != len(scenes):
        problems.append("`scenes` es una lista sin repetir que empieza por `hero`")
    problems += [f"`scenes` pide {name}, pero el guion no la tiene; hay: {', '.join(have)}" for name in scenes if name not in have]
    demos = [name for name in scenes if name in DEMOS]
    if not gallery and len(scenes) > MOST_SCENES:
        problems.append(f"`scenes` admite hasta {MOST_SCENES}: elige las que mejor expliquen el proyecto")
    if not gallery and len(demos) > 1:
        problems.append(f"`scenes` lleva una sola demostración; elige entre {', '.join(demos)}")


def check_metric(problems, repo, where, item):
    if ("value" in item) == ("before" in item or "after" in item):
        problems.append(f"{where}: usa `value`, o bien `before` y `after`, no ambos")
        return
    values, named = [], [item.get("unit", "")]
    if "value" in item:
        if isinstance(item["value"], str):
            named.append(item["value"])
        else:
            values.append(item["value"])
        if "max" in item:
            problems.append(f"{where}: `max` solo vale con `before` y `after`")
    elif "before" not in item or "after" not in item:
        problems.append(f"{where}: faltan `before` o `after`")
        return
    else:
        values = [item[side]["value"] for side in ("before", "after")]
        named += [item[side]["label"] for side in ("before", "after")]
        if min(values) < 0 or item.get("max", max(values)) < max(values) or item.get("max", max(values)) <= 0:
            problems.append(f"{where}: los valores van de 0 a `max`")
        if "max" in item:
            values.append(item["max"])
    note = item.get("note", "")
    if note and item.get("note_evidence"):
        check_claim(problems, repo, f"{where}.note", note, item["note_evidence"])
        note = ""
    check_claim(problems, repo, where, " ".join([item["label"], note, *named]), item.get("evidence"), values)


def check_code(problems, repo, item):
    if "title" not in item or "before" not in item or "after" not in item:
        problems.append("code: necesita `title`, `before` y `after`")
        return
    labels = " ".join(item[side]["label"] for side in ("before", "after"))
    check_claim(problems, repo, "code", f"{item['title']} {item.get('note', '')} {labels}", item.get("evidence"))
    for side in ("before", "after"):
        where, block = f"code.{side}", item[side]
        lines = block["code"].split("\n")
        if len(lines) > 16:
            problems.append(f"{where}: máximo 16 líneas; elige un fragmento más corto")
        if not all(type(n) is int and 1 <= n <= len(lines) for n in block.get("mark", [])):
            problems.append(f"{where}: `mark` lleva números de línea del fragmento")
        source, trouble = read_source(repo, block["file"])
        if trouble:
            problems.append(f"{where}: {trouble}")
        elif not contains_code(source, block["file"], block["code"]):
            problems.append(f"{where}: el fragmento no está tal cual en {block['file']}")


# -------------------------------- SVG ---------------------------------
def _css(problems, text, where):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for name in sorted({name.lower() for name in re.findall(r"([\w-]+)\(", text)} - FUNCTIONS):
        problems.append(f"{where}: función CSS no permitida: {name}()")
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
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    declared = css + "{" + ";".join(node.get("style", "") for node in root.iter()) + "}"
    used = {name.lower() for body in re.findall(r"\{([^{}]*)\}", declared) for name in re.findall(r"(?:^|;)\s*([\w-]+)\s*:", body)}
    if used - PROPERTIES:
        problems.append(f"Propiedades CSS no permitidas: {', '.join(sorted(used - PROPERTIES)[:8])}")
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
        if not selector.strip().startswith("@") and any(not re.fullmatch(r"\s*[.#]art-[\w-]+\s*", part) for part in selector.split(",")):
            problems.append(f"Usa selectores de una sola clase `.art-…`: {selector.strip()[:60]}")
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
