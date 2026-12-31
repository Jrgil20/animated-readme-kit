"""Paso 3: las escenas. SVG con animación CSS, sin JavaScript ni recursos externos.

Regla de diseño: el estado base de cada elemento es el final. Si el visor no anima,
o la persona pidió menos movimiento, la imagen se lee completa.
"""

import base64
import io
import math
import re
import zlib
from decimal import Decimal
from html import escape
from types import SimpleNamespace

from PIL import Image

from .brief import DEMOS, available, cover, shown_images
from .collect import safe_file, without_block
from .history import UNITS, buckets, commit_days, name

BG, INK, MUTED, DIM, LINE = "#08090c", "#f2f5f9", "#98a2b3", "#7d8696", "#232833"
PALETTE = {"blue": "#4c8dff", "cyan": "#22d3ee", "violet": "#a78bfa", "amber": "#f0a44b", "green": "#3ecf8e"}
SANS = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "Consolas,'DejaVu Sans Mono',Menlo,monospace"
WIDE, NARROW = 840, 420
# Tema claro: cada color oscuro tiene su pareja, con contraste para texto sobre blanco.
LIGHT = {
    BG: "#ffffff", INK: "#1f2328", MUTED: "#59636e", DIM: "#656d76", LINE: "#d1d9e0", "#0f1218": "#f6f8fa", "#141926": "#eef3fb",
    "#151922": "#e6eaef", "#475063": "#8c959f", "#6b7588": "#6e7781", "#5b6579": "#aab2bd", "#3a4252": "#c3cad3", "#fff": "#1f2328",
    "#4c8dff": "#1f5fd6", "#22d3ee": "#0e7490", "#a78bfa": "#6d3fd4", "#f0a44b": "#9a5200", "#3ecf8e": "#0f7a4c", "#ff7b72": "#cf222e",
}
LANGUAGE_COLORS = {
    "TypeScript": "#3178c6", "Python": "#3572a5", "JavaScript": "#f1e05a", "Shell": "#89e051", "Go": "#00add8",
    "Rust": "#dea584", "Java": "#b07219", "C": "#8a8a8a", "C++": "#f34b7d", "C#": "#178600", "CSS": "#663399",
    "HTML": "#e34c26", "Jupyter Notebook": "#da5b0b", "Solidity": "#aa6746", "Astro": "#ff5a03", "Dockerfile": "#384d54",
}
WORDS = {"es": {"other": "Otros", "limits": "Lo que conviene saber antes", "history": "Así se construyó"}, "en": {"other": "Other", "limits": "Know before you use it", "history": "How it was built"}}


# ------------------------------- TEXTO --------------------------------
def width(text, size, bold=False):
    """Ancho estimado, algo por encima de las fuentes reales para dejar margen."""
    total = 0.0
    for ch in text:
        if ch in "iljI.,:;|!'·()[] ":
            total += 0.32
        elif ch in "mwMW@—…%":
            total += 0.92
        elif ch.isupper():
            total += 0.70
        else:
            total += 0.57
    return total * size * (1.07 if bold else 1.0)


def wrap(text, size, limit, lines, bold=False, split=False):
    """Parte en líneas que caben. Si no entra, falla: recortar cambiaría lo que se afirma. `split` parte palabras más anchas que la línea."""
    rows, current = [], ""
    for word in text.split():
        while split and width(word, size, bold) > limit:
            fits = next(n for n in range(len(word), 0, -1) if width(word[:n], size, bold) <= limit)
            rows += [current] if current else []
            rows.append(word[:fits])
            current, word = "", word[fits:]
        candidate = f"{current} {word}".strip()
        if current and width(candidate, size, bold) > limit:
            rows.append(current)
            current = word
        else:
            current = candidate
    rows.append(current)
    if len(rows) > lines or any(width(row, size, bold) > limit for row in rows):
        raise ValueError(f"El texto no cabe en {lines} línea(s): «{text}»")
    return rows


def fit(text, size, limit, bold=False, floor=12):
    while size > floor and width(text, size, bold) > limit:
        size -= 1
    if width(text, size, bold) > limit:
        raise ValueError(f"El texto es demasiado largo: «{text}»")
    return size


def headline(text, size, limit, floor=20):
    """(tamaño, líneas) de un nombre. Si no cabe en una línea, se parte tras un espacio o un guion; nunca se recorta."""
    if width(text, floor, True) <= limit:
        return fit(text, size, limit, bold=True, floor=floor), [text]
    for lines, size in [(lines, n) for lines in (2, 3) for n in range(min(size, 30), floor - 1, -1)]:
        rows = [""]
        for part in re.findall(r"[^\s\-_.]+[\s\-_.]*|[\s\-_.]+", text):
            # Un trozo sin guiones más ancho que la línea se parte por letras.
            for piece in [part] if width(part.rstrip(), size, True) <= limit else part:
                if width((rows[-1] + piece).rstrip(), size, True) > limit:
                    rows.append("")
                rows[-1] += piece
        if len(rows) <= lines:
            return size, [row.rstrip() for row in rows]
    raise ValueError(f"El título no cabe en 3 líneas: «{text}»")


def label(x, y, text, size=15, fill=INK, cls="", anchor="", weight="", mono=False):
    extra = "".join(
        f' {key}="{value}"'
        for key, value in (("class", cls), ("text-anchor", anchor), ("font-weight", weight), ("font-family", MONO if mono else ""))
        if value
    )
    return f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{fill}"{extra}>{escape(text)}</text>'


def light(style, body):
    """Reglas para `prefers-color-scheme: light`. Los atributos oscuros quedan como respaldo si el visor no las entiende."""
    rules = [
        f'.ui [{kind}="{dark}"]{{{kind}:{pale}}}'
        for dark, pale in LIGHT.items()
        for kind in ("fill", "stroke")
        if f'{kind}="{dark}"' in body
    ]
    # Los colores escritos en el CSS de la escena, incluidos los de @keyframes, se repiten ya traducidos.
    blocks = re.findall(r"(?:@keyframes [\w-]+\{(?:[^{}]*\{[^{}]*\})*\}|\.[\w-]+\{[^{}]*\})", style)
    for block in blocks:
        if any(dark in block for dark in LIGHT):
            rules.append(re.sub(r"#[0-9a-f]{3,6}\b", lambda found: LIGHT.get(found[0], found[0]), block))
    return "@media (prefers-color-scheme:light){" + "".join(rules) + "}\n" if rules else ""


class Drawing(str):
    """El SVG terminado, con sus piezas a mano para juntar varios idiomas en un archivo."""


def document(w, h, title, style, body, picture="", themed=True):
    """`picture` es la ilustración de la IA: trae sus propios colores y no se traduce."""
    return compose({None: SimpleNamespace(w=w, h=h, title=title, style=style, body=body, picture=picture, themed=themed)})


def compose(parts):
    """Un SVG con lo de `parts`: {idioma: piezas}, con el original primero. Con un solo idioma no hay nada que elegir.

    El navegador escoge con `<switch>` y `systemLanguage`, que también funcionan cuando el SVG es una imagen.
    """
    lang, main = next(iter(parts.items()))
    w, h = main.w, max(part.h for part in parts.values())
    frame = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1:g}" rx="10" fill="{BG}" stroke="{LINE}"/>'
    style = "\n".join(part.style + "\n" + (light(part.style, frame + part.body) if part.themed else "") for part in parts.values())
    body = main.body
    if len(parts) > 1:
        # Chrome muestra la primera opción que la persona entienda, no la que prefiere: el español va delante
        # porque muchos hispanohablantes tienen también el inglés en su lista, y al revés es raro.
        order = sorted(parts, key=lambda name: name != "es")
        options = [f'<g systemLanguage="{name}">\n{parts[name].body}\n</g>' for name in order]
        # Sin coincidencia, o si el visor no entiende la condición, queda el idioma original.
        options.append(f"<g>\n{main.body}\n</g>")
        if order[-1] == lang:
            del options[-2]
        body = "<switch>\n" + "\n".join(options) + "\n</switch>"
    body = f'{frame}\n{body}'
    drawing = Drawing(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:g}" viewBox="0 0 {w} {h:g}" role="img" aria-label="{escape(main.title)}">\n'
        f"<title>{escape(main.title)}</title>\n<style>\nsvg{{font-family:{SANS}}}\n{style}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}\n</style>\n"
        f'<g class="ui">\n{body}\n</g>\n{main.picture}</svg>\n'
    )
    drawing.parts = main
    return drawing


def renamed(part, suffix):
    """Las mismas piezas con sus clases, animaciones e ids propios, para convivir con otro idioma en un archivo."""
    names = set(re.findall(r"@keyframes ([\w-]+)", part.style)) | set(re.findall(r"\.([a-zA-Z][\w-]*)(?=[\s,{:.])", part.style))
    ids = set(re.findall(r'\bid="([^"]+)"', part.body))
    def css(text):
        text = re.sub(r"(@keyframes |\.|animation:|animation-name:)([a-zA-Z][\w-]*)", lambda m: m[1] + m[2] + (suffix if m[2] in names else ""), text)
        return re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{m[1]}{suffix if m[1] in ids else ''})", text)
    body = re.sub(r'\bclass="([^"]+)"', lambda m: 'class="' + " ".join(name + (suffix if name in names else "") for name in m[1].split()) + '"', part.body)
    body = re.sub(r'\b(id="|href="#)([^"]+)"', lambda m: f'{m[1]}{m[2]}{suffix if m[2] in ids else ""}"', body)
    body = re.sub(r'\b(style|clip-path|mask|fill|stroke)="([^"]*)"', lambda m: f'{m[1]}="{css(m[2])}"', body)
    return SimpleNamespace(**{**vars(part), "style": css(part.style), "body": body})


def translated(brief, lang):
    """El guion con los textos de `translations[lang]` en su sitio. Lo que no se tradujo queda igual."""
    def merge(own, other):
        if isinstance(own, dict) and isinstance(other, dict):
            return {**own, **{key: merge(own.get(key), value) for key, value in other.items()}}
        if isinstance(own, dict):  # una afirmación (`text`) o un lado de una comparación (`label`)
            return {**own, "text" if "text" in own else "label": other}
        if isinstance(own, list):
            return [merge(one, two) for one, two in zip(own, other, strict=True)]
        return other
    return {**merge({key: value for key, value in brief.items() if key != "translations"}, brief["translations"][lang]), "lang": lang}


def draw(name, brief, repo, narrow=False, art=None):
    """Una escena en todos los idiomas del guion."""
    def one(wanted, least=0):
        return RENDER[name](wanted, repo, narrow, art, least) if name == "hero" else RENDER[name](wanted, repo, narrow)
    own, others = one(brief), brief.get("translations") or {}
    versions = {brief["lang"]: brief, **{lang: translated(brief, lang) for lang in others}}
    drawn = {lang: one(version) for lang, version in versions.items()}
    if len({part.parts.body for part in drawn.values()}) == 1:
        return own
    if name == "hero":
        # El dibujo es común: todas las versiones reservan las líneas de la descripción más larga.
        least = max(part.parts.rows for part in drawn.values())
        drawn = {lang: one(version, least) for lang, version in versions.items()}
    return compose({lang: part.parts if lang == brief["lang"] else renamed(part.parts, f"-{lang}") for lang, part in drawn.items()})


RISE = "@keyframes rise{from{opacity:0;transform:translateY(10px)}}.rise{animation:rise .7s ease-out backwards}"


def typing(text, step):
    """CSS de la insignia que se escribe sola, en bucle: entera, luego borra y reescribe solo el final, y vuelta a empezar.

    El cursor va con las letras. Pasa casi todo el tiempo quieta y completa, y así se ve también sin animación.
    """
    n, write, erase = len(text), 0.055, 0.03
    # Lo que se reescribe: lo que sigue al último separador o, si no hay, la última palabra.
    cut = text.rfind(" · ") + 3 if " · " in text else text.rfind(" ") + 1
    cut = cut or n // 2
    # La espera depende del texto: varias portadas en una página no van a la vez.
    hold = 6 + zlib.crc32(text.encode()) % 30 / 10
    clock, moves, turns = 0.4, [], [[] for _ in text]
    for start, stop, wait in ((0, n, hold), (n, cut, 0.5), (cut, n, hold), (n, 0, 0.5)):
        pace = write if stop > start else erase
        for i in range(min(start, stop), max(start, stop)):
            turns[i].append((clock + (i - start + 1 if stop > start else start - i) * pace, int(stop > start)))
        moves.append((clock, start, stop, clock + abs(stop - start) * pace))
        clock = moves[-1][3] + wait
    css = []
    for i, steps in enumerate(turns):
        if text[i] != " ":
            frames = "".join(f"{100 * at / clock:.2f}%{{opacity:{shown}}}" for at, shown in steps)
            css.append(f"@keyframes k{i}{{0%{{opacity:0}}{frames}100%{{opacity:0}}}}.k{i}{{animation:k{i} {clock:.1f}s step-end infinite}}")
    # La posición final es la de reposo; el resto se mide hacia atrás desde ella.
    at = lambda place: f"transform:translateX({(place - n) * step:.1f}px)"
    path = "".join(
        f"{100 * begin / clock:.2f}%{{{at(start)};animation-timing-function:steps({abs(stop - start)})}}{100 * end / clock:.2f}%{{{at(stop)}}}"
        for begin, start, stop, end in moves
    )
    css.append(f"@keyframes pen{{0%{{{at(0)}}}{path}100%{{{at(0)}}}}}.pen{{animation:pen {clock:.1f}s infinite}}")
    # Mientras escribe o borra, el cursor no parpadea.
    busy = "".join(f"{100 * begin / clock:.2f}%{{opacity:1}}{100 * end / clock:.2f}%{{opacity:0}}" for begin, _, _, end in moves)
    css.append(f"@keyframes busy{{0%{{opacity:0}}{busy}100%{{opacity:0}}}}.busy{{opacity:0;animation:busy {clock:.1f}s step-end infinite}}")
    return "".join(css)


# ------------------------------- FONDOS -------------------------------
def orbita(w, h, accent):
    cx, cy = (w - 165, h / 2 - 14) if w == WIDE else (w - 60, 74)
    k = 1 if w == WIDE else 0.55
    parts = []
    for i, (rx, ry, tilt, seconds) in enumerate([(150, 80, -16, 14), (112, 58, 24, 10), (74, 38, -40, 7)]):
        rx, ry = rx * k, ry * k
        path = f"M{-rx:.1f} 0A{rx:.1f} {ry:.1f} 0 1 1 {rx:.1f} 0A{rx:.1f} {ry:.1f} 0 1 1 {-rx:.1f} 0"
        # animateMotion y no offset-path: funciona igual en todos los navegadores.
        parts.append(
            f'<g transform="translate({cx:g} {cy:g}) rotate({tilt})"><path d="{path}" fill="none" stroke="#fff" stroke-opacity="{0.22 - i * 0.05:.2f}"/>'
            f'<circle r="{(6 - i) * k + 1:.1f}" cx="{-rx:.1f}" fill="{accent if i == 0 else INK}" class="still"/>'
            f'<circle r="{(6 - i) * k + 1:.1f}" fill="{accent if i == 0 else INK}" class="moving"><animateMotion dur="{seconds}s" repeatCount="indefinite" path="{path}"/></circle></g>'
        )
    parts.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="{9 * k + 2:.1f}" fill="{accent}" class="pulse"/>')
    style = (
        ".still{display:none}@keyframes pulse{50%{opacity:.35}}.pulse{animation:pulse 3s ease-in-out infinite}"
        "@media (prefers-reduced-motion:reduce){.still{display:inline}.moving{display:none}}"
    )
    return style, "\n".join(parts)


def senal(w, h, accent):
    def wave(length, height, base):
        points = [(x, base + height * math.sin(2 * math.pi * x / length)) for x in range(0, w + length + 1, 8)]
        return "M" + "L".join(f"{x} {y:.1f}" for x, y in points)

    style = (
        "@keyframes a{to{transform:translateX(-240px)}}@keyframes b{to{transform:translateX(-160px)}}"
        ".a{animation:a 7s linear infinite}.b{animation:b 9s linear infinite}"
    )
    top = h - 74
    return style, (
        f'<path class="b" d="{wave(160, 7, top - 10)}" fill="none" stroke="#fff" stroke-opacity=".16"/>'
        f'<path class="a" d="{wave(240, 13, top)}" fill="none" stroke="{accent}" stroke-opacity=".7" stroke-width="2"/>'
    )


def blueprint(w, h, accent):
    cx, cy = (w - 150, h / 2 - 14) if w == WIDE else (w - 56, 70)
    k = 1 if w == WIDE else 0.55
    grid = "".join(f"M{x} 0V{h:g}" for x in range(24, w, 24)) + "".join(f"M0 {y}H{w}" for y in range(24, int(h), 24))
    style = (
        "@keyframes spin{to{transform:rotate(360deg)}}.spin{animation:spin 16s linear infinite}"
        "@keyframes ping{from{transform:scale(.4);opacity:.9}to{transform:scale(1.7);opacity:0}}.ping{opacity:0;animation:ping 3.2s ease-out infinite}"
    )
    return style, (
        f'<path d="{grid}" stroke="#fff" stroke-opacity=".045" fill="none"/>'
        f'<g transform="translate({cx:g} {cy:g}) scale({k})"><circle class="ping" r="46" fill="none" stroke="{accent}" stroke-width="2"/>'
        f'<circle class="spin" r="58" fill="none" stroke="{accent}" stroke-opacity=".8" stroke-width="1.5" stroke-dasharray="26 14 6 14"/>'
        f'<circle r="38" fill="none" stroke="#fff" stroke-opacity=".28"/><path d="M-84 0H84M0-84V84" stroke="#fff" stroke-opacity=".2"/>'
        f'<circle r="5" fill="{accent}"/></g>'
    )


MOTIFS = {"orbita": orbita, "senal": senal, "blueprint": blueprint}


ART_WIDE, ART_NARROW = 0.9, 0.85


def place_art(art, w, top, scale):
    """Coloca la ilustración de la IA: a la derecha en escritorio, bajo el texto en el teléfono."""
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", art.strip(), flags=re.S)
    k = scale * (ART_WIDE if w == WIDE else ART_NARROW)
    x, y = (w - 44 - 360 * k, top) if w == WIDE else ((w - 360 * k) / 2, top)
    return f'<svg x="{x:g}" y="{y:g}" width="{360 * k:.0f}" height="{270 * k:.0f}" viewBox="0 0 360 270">{inner}</svg>'


# ------------------------------- ESCENAS ------------------------------
def language_bar(languages, x, y, w, words, columns):
    """La barra ordena los lenguajes por bytes, como GitHub."""
    total = sum(languages.values())
    if not total:
        return "", 0
    ranked = sorted(languages.items(), key=lambda item: (-item[1], item[0]))
    shown = [(name, size / total, LANGUAGE_COLORS.get(name, DIM)) for name, size in ranked[:3] if size / total >= 0.01]
    rest = 1 - sum(share for _, share, _ in shown)
    if rest >= 0.005:
        shown.append((words["other"], rest, "#4b5563"))
    parts, at = ['<g class="grow">'], x
    for _, share, color in shown:
        parts.append(f'<rect x="{at:.1f}" y="{y:g}" width="{max(w * share, 0.5):.1f}" height="5" fill="{color}"/>')
        at += w * share
    parts.append("</g>")
    for i, (name, share, color) in enumerate(shown):
        left, top = x + (i % columns) * (w / columns), y + 25 + (i // columns) * 20
        percent = f"{share * 100:.0f} %" if share >= 0.01 else "<1 %"
        parts.append(f'<circle cx="{left + 4:.1f}" cy="{top - 4:g}" r="4" fill="{color}"/>' + label(left + 14, top, f"{name} {percent}", 12, MUTED))
    return "\n".join(parts), math.ceil(len(shown) / columns) * 20


def hero(brief, repo, narrow=False, art=None, least=0):
    """`least`: líneas que se reservan para la descripción, aunque ocupe menos."""
    accent, words = PALETTE[brief["accent"]], WORDS[brief["lang"]]
    w, pad = (NARROW, 26) if narrow else (WIDE, 44)
    sizes = cover(brief)
    scale = sizes["art"] / 100
    # Un dibujo más grande deja menos sitio al texto, para que no se pisen.
    room = w - 2 * pad if narrow else (min(400, w - 2 * pad - 28 - 360 * ART_WIDE * scale) if art else 520)
    wave = brief["motif"] == "senal" and not art
    has_languages = bool(sum(repo.languages.values()))
    size, title_rows = headline(brief["title"], sizes["title"], room - (90 if narrow and not art else 0))
    text_size = sizes["text"]
    rows = wrap(brief["tagline"]["text"], text_size, room, 6 if narrow or art else 4, split=True)
    kicker, written = brief.get("badge", {}).get("text", ""), ""
    y = 58 if narrow else 66
    body = []
    if kicker:
        kicker_size = min(13, (room - 14 - (80 if narrow and not art else 0)) / (len(kicker) * 0.62))
        if kicker_size < 9:
            raise ValueError(f"La insignia es demasiado larga: «{kicker}»")
        # Una letra por elemento, en rejilla fija: el tecleo no depende de la fuente.
        written = typing(kicker, kicker_size * 0.62)
        for i, ch in enumerate(kicker):
            if ch != " ":
                body.append(f'<text class="key k{i}" x="{pad + i * kicker_size * 0.62:.1f}" y="{y}" font-size="{kicker_size:.1f}" fill="{accent}" font-family="{MONO}">{escape(ch)}</text>')
        box = f'x="{pad + len(kicker) * kicker_size * 0.62 + 4:.1f}" y="{y - 11}" width="7" height="14" fill="{accent}"/>'
        body.append(f'<g class="pen"><rect class="caret" {box}<rect class="busy" {box}</g>')
        y += 14
    y += size
    for i, row in enumerate(title_rows):
        y += size * 1.12 if i else 0
        body.append(label(pad, y, row, size, INK, "rise", weight="700"))
    y += 12
    for i, row in enumerate(rows):
        y += text_size * 1.45
        body.append(f'<g class="rise" style="animation-delay:{300 + i * 160}ms">{label(pad, y, row, text_size, MUTED)}</g>')
    picture = ""
    # En el teléfono, sitio para tres líneas aunque haya menos: así varias portadas juntas miden lo mismo.
    y += max(max(least, 3 if art and narrow else 0) - len(rows), 0) * text_size * 1.45
    if art and narrow:
        picture = place_art(art, w, y + 14, scale)
        y += 270 * ART_NARROW * scale
    elif art:
        picture = place_art(art, w, 16, scale)
        y = max(y, 240, 16 + 270 * ART_WIDE * scale - 19)
    bar_y = y + 40 + (30 if wave else 0)
    bars, extra = language_bar(repo.languages, pad, bar_y, w - 2 * pad, words, 2 if narrow else 4) if has_languages else ("", 0)
    extra = max(extra, 40) if art and narrow and has_languages else extra
    h = bar_y + 28 + extra if has_languages else y + (90 if wave else 44)
    h = max(h, 250 if not narrow else 0)
    motif_style, motif = ("", picture) if art else MOTIFS[brief["motif"]](w, h if not has_languages else bar_y + 44, accent)
    style = (
        RISE + written + "@keyframes caret{50%{opacity:0}}.caret{animation:caret 1.1s steps(1) infinite}"
        f"@keyframes grow{{from{{transform:scaleX(0)}}}}.grow{{transform-origin:{pad}px 0;animation:grow 1.4s .5s ease-out backwards}}" + motif_style
    )
    title = f"{brief['title']}: {brief['tagline']['text']}"
    behind = "" if art else motif + "\n"
    drawing = document(w, h, title, style, behind + "\n".join(body) + "\n" + bars, picture=picture)
    drawing.parts.rows = len(rows)
    return drawing


def flow(brief, repo, narrow=False):
    """La línea avanza y las cajas se encienden en orden."""
    steps, accent = brief["flow"], PALETTE[brief["accent"]]
    n, seconds = len(steps), len(steps) * 1.6 + 1.2
    body, style = [], [RISE]
    if narrow:
        w, pad, box_h, gap = NARROW, 22, 66, 22
        h = 2 * 24 + n * box_h + (n - 1) * gap
        boxes = [(pad, 24 + i * (box_h + gap), w - 2 * pad, box_h) for i in range(n)]
        path = f"M{w / 2} {24 + box_h}V{h - 24 - box_h}"
    else:
        w, pad, gap = WIDE, 28, 26
        box_w, box_h = (w - 2 * pad - (n - 1) * gap) / n, 124
        h = box_h + 2 * 28
        boxes = [(pad + i * (box_w + gap), 28, box_w, box_h) for i in range(n)]
        path = f"M{pad + box_w} {h / 2}H{w - pad - box_w}"
    body.append(f'<path class="line" d="{path}" stroke="{accent}" stroke-opacity=".75" stroke-width="2" stroke-dasharray="4 6" fill="none"/>')
    style.append("@keyframes dash{to{stroke-dashoffset:-20}}.line{animation:dash .9s linear infinite}")
    lit = 100 * 1.5 / seconds
    style.append(f"@keyframes lit{{0%{{stroke:{accent};fill:#141926}}{lit:.1f}%{{stroke:{accent};fill:#141926}}{lit + 6:.1f}%,100%{{stroke:{LINE};fill:#0f1218}}}}")
    style.append(f".box{{fill:#0f1218;stroke:{LINE};stroke-width:1.5;animation:lit {seconds:g}s linear infinite}}")
    for i, (step, (x, y, bw, bh)) in enumerate(zip(steps, boxes)):
        body.append(f'<rect class="box" style="animation-delay:{i * 1.6:g}s" x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh}" rx="8"/>')
        body.append(label(x + 14, y + 25, f"{i + 1:02d}", 12, accent, mono=True))
        if narrow:
            size = fit(step["title"], 15, bw - 58, bold=True)
            body.append(label(x + 44, y + 26, step["title"], size, INK, weight="600"))
            if step.get("detail"):
                body.append(label(x + 44, y + 47, step["detail"], fit(step["detail"], 13, bw - 58, floor=11), MUTED))
        else:
            top = y + 50
            for row in wrap(step["title"], 15, bw - 26, 2, bold=True):
                body.append(label(x + 14, top, row, 15, INK, weight="600"))
                top += 19
            for row in wrap(step["detail"], 12, bw - 26, 3) if step.get("detail") else []:
                body.append(label(x + 14, top, row, 12, MUTED))
                top += 15
            if top - 15 > y + bh - 4:
                raise ValueError(f"El paso no cabe en su caja: «{step['title']}»")
    return document(w, h, " → ".join(step["title"] for step in steps), "\n".join(style), "\n".join(body))


def number(value, lang):
    """El valor tal como está en el guion, sin redondear; solo cambian los separadores."""
    exact = Decimal(str(value))
    text = f"{exact:,f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,")) if lang == "es" else text


def with_unit(value, item, lang):
    text = value if isinstance(value, str) else number(value, lang)
    return f"{text} {item['unit']}" if item.get("unit") else text


def metrics(brief, repo, narrow=False):
    """Comparaciones con barras a escala real y cifras sueltas. Se repite cada 9 s."""
    accent, lang = PALETTE[brief["accent"]], brief["lang"]
    w, pad = (NARROW, 24) if narrow else (WIDE, 40)
    inner = w - 2 * pad
    body, y = [], 14.0
    style = [
        RISE,
        f"@keyframes bar{{0%{{transform:scaleX(0)}}14%,100%{{transform:none}}}}.bar{{transform-origin:{pad}px 0;animation:bar 9s ease-out infinite backwards}}",
    ]
    stats = [item for item in brief["metrics"] if "value" in item]
    for item in (item for item in brief["metrics"] if "before" in item):
        for row in wrap(item["label"], 16, inner, 2, bold=True):
            y += 24
            body.append(label(pad, y, row, 16, INK, weight="600"))
        scale = item.get("max") or max(item["before"]["value"], item["after"]["value"])
        for side, color, delay in (("before", "#6b7588", 0), ("after", accent, 0.35)):
            entry = item[side]
            value = with_unit(entry["value"], item, lang)
            y += 26
            # El valor manda: la etiqueta usa el ancho que queda y baja de línea si hace falta.
            rows = wrap(entry["label"], 13, inner - width(value, 15, bold=True) - 14, 3)
            for row in rows[:-1]:
                body.append(label(pad, y, row, 13, MUTED))
                y += 17
            body.append(label(pad, y, rows[-1], 13, MUTED) + label(w - pad, y, value, 15, INK if side == "after" else MUTED, anchor="end", weight="700"))
            y += 8
            body.append(f'<rect x="{pad}" y="{y:g}" width="{inner}" height="8" rx="4" fill="#151922"/><rect class="bar" style="animation-delay:{delay}s" x="{pad}" y="{y:g}" width="{inner * entry["value"] / scale:.1f}" height="8" rx="4" fill="{color}"/>')
        y += 10
        for row in wrap(item["note"], 12, inner, 3) if item.get("note") else []:
            y += 17
            body.append(label(pad, y, row, 12, DIM))
        y += 20
    if stats:
        columns = min(len(stats), 2 if narrow else 4)
        cell = inner / columns
        tallest = 0
        for i, item in enumerate(stats):
            if i and i % columns == 0:
                y = tallest + 14
            x, top = pad + (i % columns) * cell, y + 40
            shown = with_unit(item["value"], item, lang)
            body.append(f'<g class="rise" style="animation-delay:{i * 0.15:.2f}s">' + label(x, top, shown, fit(shown, 34, cell - 12, bold=True), accent, weight="700"))
            for j, row in enumerate(wrap(item["label"], 13, cell - 16, 3)):
                body.append(label(x, top + 22 + j * 16, row, 13, MUTED))
            last = top + 22 + j * 16
            for row in wrap(item["note"], 12, cell - 16, 4) if item.get("note") else []:
                last += 16
                body.append(label(x, last, row, 12, DIM))
            tallest = max(tallest, last)
            body.append("</g>")
        y = tallest + 10
    spoken = []
    for item in brief["metrics"]:
        if "value" in item:
            spoken.append(f"{with_unit(item['value'], item, lang)} {item['label']}" + (f". {item['note']}" if item.get("note") else ""))
        else:
            pair = ", ".join(f"{item[side]['label']} {with_unit(item[side]['value'], item, lang)}" for side in ("before", "after"))
            spoken.append(f"{item['label']}: {pair}" + (f". {item['note']}" if item.get("note") else ""))
    return document(w, y + 16, " · ".join(spoken), "\n".join(style), "\n".join(body))


def terminal(brief, repo, narrow=False):
    accent, w = PALETTE[brief["accent"]], NARROW if narrow else WIDE
    lines, pad = brief["terminal"], 22 if narrow else 30
    longest = max(len(line["text"]) for line in lines) + 2
    size = min(15.0, (w - 2 * pad) / (longest * 0.62))
    if size < 7.5:
        raise ValueError("Hay un comando demasiado largo para la terminal")
    advance, gap = size * 0.62, 30
    h = 64 + len(lines) * gap + 10
    body = [f'<path d="M0 38H{w}" stroke="{LINE}"/>' + "".join(f'<circle cx="{pad + i * 17}" cy="19" r="5" fill="{color}"/>' for i, color in enumerate(("#475063", "#5b6579", accent)))]
    body.append(label(w - pad, 24, brief["title"], 12, DIM, anchor="end", mono=True))
    typed = sum(len(line["text"]) for line in lines) * 0.035 + len(lines) * 0.5
    seconds, clock = typed + 6, 0.3
    style = []
    for i, line in enumerate(lines):
        y = 70 + i * gap
        body.append(label(pad, y, "$", size, accent, mono=True))
        chars = "".join(f'<tspan x="{pad + (j + 2) * advance:.1f}">{escape(ch)}</tspan>' for j, ch in enumerate(line["text"]) if ch != " ")
        text_w = len(line["text"]) * advance + 6
        x = pad + 2 * advance - 2
        start, stop = 100 * clock / seconds, 100 * (clock + len(line["text"]) * 0.035) / seconds
        # Una tapa del color del fondo se retira letra a letra; sin animación no se ve.
        style.append(f"@keyframes t{i}{{0%{{transform:translateX(0);opacity:1}}{start:.2f}%{{transform:translateX(0);opacity:1;animation-timing-function:steps({len(line['text'])})}}{stop:.2f}%{{transform:translateX({text_w:.1f}px);opacity:1}}{stop + .01:.2f}%,100%{{transform:translateX({text_w:.1f}px);opacity:0}}}}.t{i}{{opacity:0;animation:t{i} {seconds:.1f}s infinite}}")
        body.append(f'<text y="{y}" font-size="{size:.1f}" fill="{INK}" font-family="{MONO}">{chars}</text><g class="t{i}"><rect x="{x:.1f}" y="{y - size:.1f}" width="{text_w:.1f}" height="{size * 1.4:.1f}" fill="{BG}"/><rect x="{x + 2:.1f}" y="{y - size * .85:.1f}" width="{advance * .8:.1f}" height="{size * 1.05:.1f}" fill="{accent}"/></g>')
        clock += len(line["text"]) * 0.035 + 0.5
    return document(w, h, "Terminal: " + " ; ".join(line["text"] for line in lines), "\n".join(style), "\n".join(body), themed=False)


def embed(path, size):
    """Imagen recortada al tamaño exacto y sin metadatos, dentro del propio SVG."""
    with Image.open(path) as source:
        source = source.convert("RGB")
        scale = max(size[0] / source.width, size[1] / source.height)
        image = source.resize((math.ceil(source.width * scale), math.ceil(source.height * scale)), Image.LANCZOS)
        left, top = (image.width - size[0]) // 2, (image.height - size[1]) // 2
        image = image.crop((left, top, left + size[0], top + size[1]))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=74, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def tour(brief, repo, narrow=False):
    """Las capturas pasan solas, con un acercamiento leve y su leyenda."""
    shots, accent = brief["tour"], PALETTE[brief["accent"]]
    w = NARROW if narrow else WIDE
    image_h, size = round(w * 9 / 16), 14 if narrow else 17
    rows = [wrap(shot["caption"], size, w - 48, 3) for shot in shots]
    tall = max(map(len, rows))
    h = image_h + 34 + tall * size * 1.35
    n, hold = len(shots), 4
    seconds = n * hold
    on, fade = 100 / n, 100 * 0.7 / seconds
    style = [
        f"@keyframes show{{0%{{opacity:0}}{fade:.2f}%,{on:.2f}%{{opacity:1}}{on + fade:.2f}%,100%{{opacity:0}}}}",
        f"@keyframes near{{0%{{transform:scale(1)}}{on + fade:.2f}%,100%{{transform:scale(1.045)}}}}",
        f".near{{transform-origin:{w / 2}px {image_h / 2}px;animation:near {seconds}s linear infinite backwards}}",
        ".hidden{opacity:0}",
    ]
    if n > 1:
        style.append(f".shot{{animation:show {seconds}s linear infinite backwards}}")
        # La primera arranca visible: así la portada nunca aparece vacía.
        style.append(f"@keyframes first{{0%,{on:.2f}%{{opacity:1}}{on + fade:.2f}%,{100 - fade:.2f}%{{opacity:0}}100%{{opacity:1}}}}.first{{animation-name:first}}")
    body = [f'<clipPath id="c"><path d="M0 {image_h}V10A10 10 0 0 1 10 0H{w - 10}A10 10 0 0 1 {w} 10V{image_h}Z"/></clipPath>']
    for i, shot in enumerate(shots):
        path = safe_file(repo.path, shot["image"])
        if path is None:
            raise ValueError(f"No existe la captura {shot['image']}")
        cls = "shot first" if i == 0 else "shot hidden"
        delay = f"animation-delay:{i * hold}s"
        pixels = (w, image_h) if not narrow else (640, 360)
        text = "".join(label(24, image_h + 28 + j * size * 1.35, row, size, INK) for j, row in enumerate(rows[i]))
        dots = "".join(f'<circle cx="{w - 24 - (n - 1 - j) * 13}" cy="{h - 14:g}" r="3" fill="{accent if j == i else "#3a4252"}"/>' for j in range(n)) if n > 1 else ""
        body.append(f'<g class="{cls}" style="{delay}"><g clip-path="url(#c)"><image class="near" style="{delay}" href="{embed(path, pixels)}" width="{w}" height="{image_h}"/></g>{text}{dots}</g>')
    return document(w, h, " · ".join(shot["caption"] for shot in shots), "\n".join(style), "\n".join(body))


def code(brief, repo, narrow=False):
    """Código real antes y después: aparece lo viejo, se marca lo que estorba y entra lo nuevo."""
    item, accent = brief["code"], PALETTE[brief["accent"]]
    w, pad = (NARROW, 22) if narrow else (WIDE, 30)
    size = 10.5 if narrow else 12.5
    line_h, advance = size * 1.62, size * 0.62
    columns = int((w - 2 * pad - 26) / advance)
    style = [
        "@keyframes in{0%{opacity:0;transform:translateX(-8px)}4%,100%{opacity:1;transform:none}}.in{animation:in 12s ease-out infinite backwards}",
        "@keyframes mark{0%,8%{opacity:0}14%,100%{opacity:1}}.mark{animation:mark 12s ease-out infinite backwards}",
    ]
    body, y = [], 14.0
    for row in wrap(item["title"], 16, w - 2 * pad, 2, bold=True):
        y += 24
        body.append(label(pad, y, row, 16, INK, weight="600"))
    order = 0
    for side, sign, color in (("before", "−", "#ff7b72"), ("after", "+", accent)):
        block = item[side]
        y += 30
        body.append(label(pad, y, block["label"], 12, color if side == "after" else MUTED, weight="600"))
        y += 10
        top, rows = y, []
        for number_, line in enumerate(block["code"].split("\n"), 1):
            indent = len(line) - len(line.lstrip())
            rest, first = line.rstrip(), True
            while True:
                cut = rest[:columns]
                if len(rest) > columns:
                    at = max(cut.rfind(" ", indent + 6), cut.rfind("(", indent + 6) + 1, cut.rfind(".", indent + 6))
                    cut = rest[:at] if at > indent else cut
                rows.append((number_, cut, first))
                rest = rest[len(cut):].lstrip()
                if not rest:
                    break
                rest, first = " " * (indent + 4) + rest, False
        height = len(rows) * line_h + 18
        panel = [f'<rect x="{pad}" y="{top:g}" width="{w - 2 * pad}" height="{height:.1f}" rx="7" fill="#0f1218" stroke="{LINE}"/>']
        for i, (number_, text, first) in enumerate(rows):
            base = top + 9 + (i + 0.72) * line_h
            delay = (0.12 * order) if side == "before" else 2.6 + 0.18 * i
            if number_ in block.get("mark", []):
                panel.append(f'<rect class="mark" style="animation-delay:{0 if side == "before" else delay:.2f}s" x="{pad + 1}" y="{base - line_h * 0.72:.1f}" width="{w - 2 * pad - 2}" height="{line_h:.1f}" fill="{color}" fill-opacity=".14"/>')
                if first:
                    panel.append(label(pad + 9, round(base, 1), sign, size, color, mono=True))
            # xml:space no hace falta: la sangría se convierte en posición.
            left = len(text) - len(text.lstrip())
            if text.strip():
                panel.append(f'<g class="in" style="animation-delay:{delay:.2f}s">{label(round(pad + 24 + left * advance, 1), round(base, 1), text.strip(), size, INK, mono=True)}</g>')
            order += 1
        body += panel
        y = top + height
    y += 4
    for row in wrap(item["note"], 12, w - 2 * pad, 4) if item.get("note") else []:
        y += 18
        body.append(label(pad, y, row, 12, DIM))
    spoken = f"{item['title']}. {item['before']['label']} → {item['after']['label']}" + (f". {item['note']}" if item.get("note") else "")
    return document(w, math.ceil(y + 20), spoken, "\n".join(style), "\n".join(body))


def limits(brief, repo, narrow=False):
    """Lo que el proyecto dice que no hace, o no hace todavía."""
    accent = PALETTE[brief["accent"]]
    w, pad = (NARROW, 24) if narrow else (WIDE, 40)
    columns, gap = (1, 0) if narrow else (2, 32)
    cell = (w - 2 * pad - gap) / columns
    body = [label(pad, 40, WORDS[brief["lang"]]["limits"], 16, INK, weight="600")]
    style = [RISE, "@keyframes ring{0%,100%{stroke-dashoffset:0}50%{stroke-dashoffset:12}}.ring{animation:ring 5s ease-in-out infinite}"]
    y, tallest = 66.0, 0
    for i, item in enumerate(brief["limits"]):
        if i % columns == 0 and i:
            y += tallest + 18
            tallest = 0
        x = pad + (i % columns) * (cell + gap)
        title = wrap(item["title"], 14, cell - 28, 2, bold=True)
        detail = wrap(item["detail"], 13, cell - 28, 3) if item.get("detail") else []
        part = [f'<circle class="ring" cx="{x + 7:.1f}" cy="{y + 9:g}" r="5.5" fill="none" stroke="{accent}" stroke-width="1.8" stroke-dasharray="9 3"/>']
        part += [label(x + 26, y + 14 + j * 18, row, 14, INK, weight="600") for j, row in enumerate(title)]
        below = y + 14 + len(title) * 18
        part += [label(x + 26, below + 1 + j * 17, row, 13, MUTED) for j, row in enumerate(detail)]
        tallest = max(tallest, len(title) * 18 + len(detail) * 17)
        body.append(f'<g class="rise" style="animation-delay:{i * 0.15:.2f}s">' + "".join(part) + "</g>")
    spoken = f"{WORDS[brief['lang']]['limits']}: " + " · ".join(" — ".join(filter(None, (item["title"], item.get("detail")))) for item in brief["limits"])
    return document(w, math.ceil(y + tallest + 24), spoken, "\n".join(style), "\n".join(body))


def history(brief, repo, narrow=False):
    """Cada torre es un periodo con commits, a escala desde cero. Una bola las recorre en orden."""
    lang, accent = brief["lang"], PALETTE[brief["accent"]]
    days = commit_days(repo.path)
    unit, step_years, bars = buckets(days)

    def when(i, year=False):
        return name(unit, step_years, bars[i][0], lang, year)

    def count_of(n):
        return f"{number(n, lang)} commit{'' if n == 1 else 's'}"

    w, pad = (NARROW, 24) if narrow else (WIDE, 40)
    total, peak = sum(n for _, n in bars), max(range(len(bars)), key=lambda i: bars[i][1])
    words = UNITS[lang]
    # Los lunes que agrupan una semana no son las fechas del proyecto: el rango usa los días reales.
    ends = (min(days), max(days)) if unit == "week" else (bars[0][0], bars[-1][0])
    span = " – ".join(name("day" if unit == "week" else unit, step_years, end, lang, True) for end in ends)
    summary = f"{count_of(total)} · " + (f"{len(bars)} {words[unit][len(bars) != 1]} {words['with']}".strip() if step_years == 1 else f"{step_years} {words['year'][1]} por torre" if lang == "es" else f"{step_years} years per tower")
    title = brief["history"].get("title") or WORDS[lang]["history"]
    body, y = [], 16.0
    for row in wrap(title, 16, w - 2 * pad, 2, bold=True):
        y += 24
        body.append(label(pad, y, row, 16, INK, weight="600"))
    for row in ([summary, span] if narrow else [f"{summary} · {span}"]):
        y += 20
        body.append(label(pad, y, row, 13, MUTED))
    step = min(92 if not narrow else 62, (w - 2 * pad) / len(bars))
    half = min(step * 0.46, 34)
    deep, tall = half * 0.5, 120 if narrow else 150
    ground = y + 66 + deep + tall
    left = (w - step * len(bars)) / 2 + step / 2
    n, hop = len(bars), 0.62
    seconds = n * hop + 4
    style = [
        "@keyframes up{0%{transform:translateY(var(--h))}7%,100%{transform:none}}.up{animation:up "
        f"{seconds:.2f}s cubic-bezier(.2,.8,.3,1) infinite backwards}}"
    ]
    # El suelo es una losa con la misma perspectiva que las torres.
    x0, x1 = left - half - 8, left + (n - 1) * step + half + 8
    body.append(f'<path d="M{x0:.1f} {ground:.1f}L{x0 + deep * 2:.1f} {ground - deep - 5:.1f}H{x1 - deep * 2:.1f}L{x1:.1f} {ground:.1f}L{x1 - deep * 2:.1f} {ground + deep + 5:.1f}H{x0 + deep * 2:.1f}Z" fill="#0f1218" stroke="{LINE}"/>')
    tops = []
    for i, (key, count) in enumerate(bars):
        x, height = left + i * step, max(3.0, tall * count / bars[peak][1])
        top = ground - height
        tops.append((x, top))
        color = accent if i == peak else "#5b6579"
        clip = f"M{x - half:.1f} {top - deep - 60:.1f}H{x + half:.1f}V{ground:.1f}L{x:.1f} {ground + deep:.1f}L{x - half:.1f} {ground:.1f}Z"
        body.append(
            f'<clipPath id="k{i}"><path d="{clip}"/></clipPath><g clip-path="url(#k{i})"><g class="up" style="--h:{height + 2 * deep:.1f}px;animation-delay:{i * hop:.2f}s">'
            f'<path d="M{x - half:.1f} {top:.1f}L{x:.1f} {top + deep:.1f}V{ground + deep:.1f}L{x - half:.1f} {ground:.1f}Z" fill="{color}"/>'
            f'<path d="M{x - half:.1f} {top:.1f}L{x:.1f} {top + deep:.1f}V{ground + deep:.1f}L{x - half:.1f} {ground:.1f}Z" fill="#000" fill-opacity=".28"/>'
            f'<path d="M{x + half:.1f} {top:.1f}L{x:.1f} {top + deep:.1f}V{ground + deep:.1f}L{x + half:.1f} {ground:.1f}Z" fill="{color}"/>'
            f'<path d="M{x + half:.1f} {top:.1f}L{x:.1f} {top + deep:.1f}V{ground + deep:.1f}L{x + half:.1f} {ground:.1f}Z" fill="#000" fill-opacity=".5"/>'
            f'<path d="M{x - half:.1f} {top:.1f}L{x:.1f} {top - deep:.1f}L{x + half:.1f} {top:.1f}L{x:.1f} {top + deep:.1f}Z" fill="{color}"/></g></g>'
        )
    # La bola: x avanza a ritmo constante e y sube y cae, con posición base en la última torre.
    end_x, end_y = tops[-1]
    across, bounce = [], []
    for i, (x, top) in enumerate(tops):
        at = 100 * (i * hop + 0.42) / seconds
        rest = at + 100 * 0.1 / seconds
        across.append(f"{at:.2f}%,{rest:.2f}%{{transform:translateX({x - end_x:.1f}px)}}")
        bounce.append(f"{at:.2f}%,{rest:.2f}%{{transform:translateY({top - end_y:.1f}px);animation-timing-function:cubic-bezier(.2,.7,.5,1)}}")
        if i + 1 < n:
            middle = rest + 100 * (hop - 0.1) / 2 / seconds
            bounce.append(f"{middle:.2f}%{{transform:translateY({min(top, tops[i + 1][1]) - end_y - 18:.1f}px);animation-timing-function:cubic-bezier(.5,0,.8,.3)}}")
    first_x, first_y = tops[0]
    style.append(f"@keyframes across{{0%{{transform:translateX({first_x - end_x:.1f}px)}}{''.join(across)}100%{{transform:none}}}}.across{{animation:across {seconds:.2f}s linear infinite}}")
    style.append(f"@keyframes bounce{{0%{{transform:translateY({first_y - end_y - 18:.1f}px);animation-timing-function:ease-in}}{''.join(bounce)}100%{{transform:none}}}}.bounce{{animation:bounce {seconds:.2f}s infinite}}")
    style.append(f"@keyframes seen{{0%{{opacity:0}}3%,97%{{opacity:1}}100%{{opacity:0}}}}.seen{{animation:seen {seconds:.2f}s linear infinite}}")
    radius = 5 if narrow else 7
    body.append(f'<g class="seen"><g class="across"><g class="bounce"><circle cx="{end_x:.1f}" cy="{end_y - radius:.1f}" r="{radius}" fill="{INK}"/></g></g></g>')
    peak_x, peak_top = tops[peak]
    shown = count_of(bars[peak][1])
    body.append(label(round(min(max(peak_x, pad + width(shown, 13, True) / 2), w - pad - width(shown, 13, True) / 2), 1), round(peak_top - deep - 36, 1), shown, 13, accent, anchor="middle", weight="700"))
    # Solo tres fechas: principio, pico y final.
    size, foot, drawn = 11, ground + deep + 26, []
    for i in (peak, 0, n - 1):
        text = when(i)
        x, room = tops[i][0], width(text, size) / 2 + 5
        if all(abs(x - other) > room + space for other, space in drawn) and pad / 2 < x - room and x + room < w - pad / 2:
            drawn.append((x, room))
            body.append(label(round(x, 1), round(foot, 1), text, size, accent if i == peak else DIM, anchor="middle"))
    spoken = f"{title}: {summary}, {span}. {when(peak, True)}: {shown}"
    return document(w, math.ceil(foot + 20), spoken, "\n".join(style), "\n".join(body))


RENDER = {"hero": hero, "tour": tour, "code": code, "terminal": terminal, "flow": flow, "metrics": metrics, "history": history, "limits": limits}


def pick(brief, repo):
    """Qué escenas van al README: portada, flujo, cifras y una sola demostración. El resto se pide a mano."""
    ready = available(brief)
    if brief.get("scenes"):
        return brief["scenes"]
    chosen = [name for name in ("hero", "flow", "metrics") if name in ready]
    # Si el README ya enseña esas capturas, repetirlas en movimiento no aporta.
    shown = shown_images(without_block(repo.readme))
    repeated = any(shot["image"].removeprefix("./") in shown for shot in brief.get("tour", []))
    demo = next((name for name in DEMOS if name in ready and not (name == "tour" and repeated)), None)
    return chosen + [demo] if demo else chosen


def render(brief, repo, art=None):
    """Devuelve {archivo: svg}, en el orden en que irán en el README, en ancho de escritorio y de teléfono."""
    files = {}
    for name in pick(brief, repo):
        files[f"{name}.svg"] = draw(name, brief, repo, art=art)
        files[f"{name}-mobile.svg"] = draw(name, brief, repo, True, art)
    return files


def aria(svg):
    return re.search(r'aria-label="([^"]*)"', svg).group(1)
