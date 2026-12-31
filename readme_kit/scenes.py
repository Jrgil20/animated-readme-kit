"""Paso 3: las escenas. SVG con animación CSS, sin JavaScript ni recursos externos.

Regla de diseño: el estado base de cada elemento es el final. Si el visor no anima,
o la persona pidió menos movimiento, la imagen se lee completa.
"""

import base64
import io
import math
import re
from html import escape

from PIL import Image

from .collect import safe_file

BG, INK, MUTED, DIM, LINE = "#08090c", "#f2f5f9", "#98a2b3", "#7d8696", "#232833"
PALETTE = {"blue": "#4c8dff", "cyan": "#22d3ee", "violet": "#a78bfa", "amber": "#f0a44b", "green": "#3ecf8e"}
SANS = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "Consolas,'DejaVu Sans Mono',Menlo,monospace"
WIDE, NARROW = 840, 420
LANGUAGE_COLORS = {
    "TypeScript": "#3178c6", "Python": "#3572a5", "JavaScript": "#f1e05a", "Shell": "#89e051", "Go": "#00add8",
    "Rust": "#dea584", "Java": "#b07219", "C": "#8a8a8a", "C++": "#f34b7d", "C#": "#178600", "CSS": "#663399",
    "HTML": "#e34c26", "Jupyter Notebook": "#da5b0b", "Solidity": "#aa6746", "Astro": "#ff5a03", "Dockerfile": "#384d54",
}
WORDS = {"es": {"other": "Otros"}, "en": {"other": "Other"}}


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


def wrap(text, size, limit, lines, bold=False):
    """Parte en líneas que caben. Si no entra, falla: recortar cambiaría lo que se afirma."""
    rows, current = [], ""
    for word in text.split():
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


def label(x, y, text, size=15, fill=INK, cls="", anchor="", weight="", mono=False):
    extra = "".join(
        f' {key}="{value}"'
        for key, value in (("class", cls), ("text-anchor", anchor), ("font-weight", weight), ("font-family", MONO if mono else ""))
        if value
    )
    return f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{fill}"{extra}>{escape(text)}</text>'


def document(w, h, title, style, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:g}" viewBox="0 0 {w} {h:g}" role="img" aria-label="{escape(title)}">\n'
        f"<title>{escape(title)}</title>\n<style>\nsvg{{font-family:{SANS}}}\n{style}\n"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}\n</style>\n"
        f'<rect width="{w}" height="{h:g}" rx="10" fill="{BG}"/>\n{body}\n</svg>\n'
    )


RISE = "@keyframes rise{from{opacity:0;transform:translateY(10px)}}.rise{animation:rise .7s ease-out backwards}"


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


def place_art(art, w, top):
    """Coloca la ilustración de la IA: a la derecha en escritorio, bajo el texto en el teléfono."""
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", art.strip(), flags=re.S)
    x, y, k = (w - 400, 18, 1.06) if w == WIDE else (24, top, (NARROW - 48) / 360)
    return f'<svg x="{x}" y="{y:g}" width="{360 * k:.0f}" height="{270 * k:.0f}" viewBox="0 0 360 270">{inner}</svg>'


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


def hero(brief, repo, narrow=False, art=None):
    accent, words = PALETTE[brief["accent"]], WORDS[brief["lang"]]
    w, pad = (NARROW, 26) if narrow else (WIDE, 44)
    room = w - 2 * pad if narrow else (390 if art else 520)
    wave = brief["motif"] == "senal" and not art
    has_languages = bool(sum(repo.languages.values()))
    size = fit(brief["title"], 40 if narrow else 56, room - (90 if narrow and not art else 0), bold=True, floor=20)
    text_size = 16 if narrow else 19
    rows = wrap(brief["tagline"]["text"], text_size, room, 6 if narrow or art else 4)
    kicker = brief.get("badge", {}).get("text", "")
    y = 58 if narrow else 66
    body = []
    if kicker:
        kicker_size = min(13, (room - 14 - (80 if narrow and not art else 0)) / (len(kicker) * 0.62))
        if kicker_size < 9:
            raise ValueError(f"La insignia es demasiado larga: «{kicker}»")
        # Una letra por elemento, en rejilla fija: el tecleo no depende de la fuente.
        for i, ch in enumerate(kicker):
            if ch != " ":
                body.append(f'<text class="key" style="animation-delay:{i * 45}ms" x="{pad + i * kicker_size * 0.62:.1f}" y="{y}" font-size="{kicker_size:.1f}" fill="{accent}" font-family="{MONO}">{escape(ch)}</text>')
        body.append(f'<rect class="caret" x="{pad + len(kicker) * kicker_size * 0.62 + 4:.1f}" y="{y - 11}" width="7" height="14" fill="{accent}"/>')
        y += 14
    y += size
    body.append(label(pad, y, brief["title"], size, INK, "rise", weight="700"))
    y += 12
    for i, row in enumerate(rows):
        y += text_size * 1.45
        body.append(f'<g class="rise" style="animation-delay:{300 + i * 160}ms">{label(pad, y, row, text_size, MUTED)}</g>')
    picture = ""
    if art:
        picture = place_art(art, w, y + 14)
        y = y + 14 + 270 * (NARROW - 48) / 360 - 14 if narrow else max(y, 284)
    bar_y = y + 40 + (30 if wave else 0)
    bars, extra = language_bar(repo.languages, pad, bar_y, w - 2 * pad, words, 2 if narrow else 4) if has_languages else ("", 0)
    h = bar_y + 28 + extra if has_languages else y + (90 if wave else 44)
    h = max(h, 250 if not narrow else 0)
    motif_style, motif = ("", picture) if art else MOTIFS[brief["motif"]](w, h if not has_languages else bar_y + 44, accent)
    style = (
        RISE + "@keyframes key{from{opacity:0}}.key{animation:key 1ms backwards}@keyframes caret{50%{opacity:0}}.caret{animation:caret 1.1s steps(1) infinite}"
        f"@keyframes grow{{from{{transform:scaleX(0)}}}}.grow{{transform-origin:{pad}px 0;animation:grow 1.4s .5s ease-out backwards}}" + motif_style
    )
    title = f"{brief['title']}: {brief['tagline']['text']}"
    return document(w, h, title, style, motif + "\n" + "\n".join(body) + "\n" + bars)


def flow(brief, repo, narrow=False):
    """Un punto recorre los pasos y cada caja se enciende cuando llega."""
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
    style.append(f".box{{fill:#0f1218;stroke:{LINE};stroke-width:1.5;animation:lit {seconds:g}s linear infinite backwards}}")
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
    text = f"{value:,.1f}" if value % 1 else f"{value:,.0f}"
    return text.translate(str.maketrans(",.", ".,")) if lang == "es" else text


def metrics(brief, repo, narrow=False):
    """Comparaciones con barras a escala real y cifras sueltas. Se repite cada 9 s."""
    accent, lang = PALETTE[brief["accent"]], brief["lang"]
    w, pad = (NARROW, 24) if narrow else (WIDE, 40)
    inner = w - 2 * pad
    body, y = [], 14.0
    style = [
        RISE,
        f"@keyframes bar{{0%{{transform:scaleX(0)}}14%,100%{{transform:none}}}}.bar{{transform-origin:{pad}px 0;animation:bar 9s ease-out infinite}}",
    ]
    stats = [item for item in brief["metrics"] if "value" in item]
    for item in (item for item in brief["metrics"] if "before" in item):
        for row in wrap(item["label"], 16, inner, 2, bold=True):
            y += 24
            body.append(label(pad, y, row, 16, INK, weight="600"))
        scale = item.get("max") or max(item["before"]["value"], item["after"]["value"])
        for side, color, delay in (("before", "#475063", 0), ("after", accent, 0.35)):
            entry = item[side]
            value = number(entry["value"], lang) + (f" {item['unit']}" if item.get("unit") else "")
            y += 26
            body.append(label(pad, y, entry["label"], 13, MUTED) + label(w - pad, y, value, 15, INK if side == "after" else MUTED, anchor="end", weight="700"))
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
            x, top = pad + (i % columns) * cell, y + 40 + (i // columns) * 92
            shown = item["value"] if isinstance(item["value"], str) else number(item["value"], lang)
            body.append(f'<g class="rise" style="animation-delay:{i * 0.15:.2f}s">' + label(x, top, shown, fit(shown, 34, cell - 12, bold=True), accent, weight="700"))
            for j, row in enumerate(wrap(item["label"], 13, cell - 16, 3)):
                body.append(label(x, top + 22 + j * 16, row, 13, MUTED))
                tallest = max(tallest, top + 22 + j * 16)
            body.append("</g>")
        y = tallest + 10
    spoken = []
    for item in brief["metrics"]:
        if "value" in item:
            shown = item["value"] if isinstance(item["value"], str) else number(item["value"], lang)
            spoken.append(f"{shown} {item['label']}")
        else:
            unit = f" {item['unit']}" if item.get("unit") else ""
            pair = ", ".join(f"{item[side]['label']} {number(item[side]['value'], lang)}{unit}" for side in ("before", "after"))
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
    return document(w, h, "Terminal: " + " ; ".join(line["text"] for line in lines), "\n".join(style), "\n".join(body))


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


SCENES = {"hero": hero, "tour": tour, "terminal": terminal, "flow": flow, "metrics": metrics}


def render(brief, repo, art=None):
    """Devuelve {archivo: svg}. Cada escena sale en ancho de escritorio y de teléfono."""
    files = {}
    for name, scene in SCENES.items():
        if name == "hero" or brief.get(name):
            extra = {"art": art} if name == "hero" else {}
            files[f"{name}.svg"] = scene(brief, repo, **extra)
            files[f"{name}-mobile.svg"] = scene(brief, repo, narrow=True, **extra)
    return files


def aria(svg):
    return re.search(r'aria-label="([^"]*)"', svg).group(1)
