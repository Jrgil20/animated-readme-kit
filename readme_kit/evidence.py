"""Qué dice de verdad el repositorio: lectura de fuentes, búsqueda de citas y comparación de cifras."""

import json
import re
from decimal import Decimal
from html import unescape

from .brief import HTML_IMAGE, IMAGE, plain
from .collect import FOLDER, safe_file, without_block

# «2D» y «3D» no son cifras. El signo cuenta solo si no separa un rango, una fecha o una palabra.
NUMBER = re.compile(r"(?<![\w.,])[-−](?=\d)\d+(?:[.,]\d+)*|(?<!\d)(?![23]D\b)\d+(?:[.,]\d+)*")


def readings(token):
    """Valores posibles de un número escrito. «10.900» es 10900 o 10.9 según el idioma; «1.5» nunca es 15."""
    negative, digits = token[0] in "-−", token.lstrip("-−")
    marks = re.findall(r"[.,]", digits)
    values = set()
    if not marks:
        values.add(Decimal(digits))
    elif len(marks) == 1:
        values.add(Decimal(digits.replace(",", ".")))
        if re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", digits):
            values.add(Decimal(re.sub(r"[.,]", "", digits)))
    elif re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?|[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?", digits):
        # Con varios separadores el último es decimal solo si es distinto de los demás.
        thousands = marks[0]
        values.add(Decimal(digits.replace(thousands, "").replace(",", ".")))
    else:
        return {token}  # Una versión como «1.2.3» solo es igual a sí misma.
    return {-value for value in values} if negative else values


def figures(text):
    return NUMBER.findall(text)


def values_in(text):
    return set().union(*(readings(token) for token in figures(text)))


def _read_with_alt(text):
    def alt(tag):
        found = re.search(r"""\balt=(["'])(.*?)\1""", tag[0], re.I | re.S)
        return f" {unescape(found[2])} " if found else ""

    return plain(HTML_IMAGE.sub(alt, IMAGE.sub(r" \1 ", text)))


def contains(source, piece, opening=False):
    """`piece` aparece entero: no corta una palabra ni una cifra. «Total 12» no está en «Total 123» ni en «Total 12,5»."""
    source, piece = source.casefold(), piece.casefold()
    if not piece:
        return False
    numbers = [found.span() for found in NUMBER.finditer(source)]
    for found in re.finditer(f"(?={re.escape(piece)})", source):
        start, end = found.start(), found.start() + len(piece)
        if opening and start:
            break
        # Un corte cae dentro de una palabra si tiene letras o cifras a los dos lados.
        cuts = [at for at in (start, end) if 0 < at < len(source) and re.fullmatch(r"\w\w", source[at - 1 : at + 1])]
        if not cuts and not any(a < at < b for at in (start, end) for a, b in numbers):
            return True
    return False


def matched(source, quote, alt=False):
    """El texto legible de la cita si aparece en la fuente; si no, None. `alt` admite además el texto alternativo."""
    for view in (plain, _read_with_alt) if alt else (plain,):
        seen = view(quote)
        if len(seen) >= 4 and contains(view(source), seen):
            return seen
    return None


def read_source(repo, name):
    """(texto, problema). Lo que generó este kit no puede ser prueba de sí mismo."""
    path = safe_file(repo.path, name)
    if path is None:
        return None, f"no existe el archivo {name}"
    if path.is_relative_to((repo.path / FOLDER).resolve()):
        return None, f"{FOLDER}/ lo genera este kit y no sirve como fuente"
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    return (without_block(text) if path.suffix.lower() == ".md" else text), None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from _strings(child)


def contains_code(source, name, code):
    """El fragmento debe ser continuo y exacto. En JSON y JSONL se busca en el texto ya decodificado."""
    if code in source:
        return True
    try:
        if name.endswith(".json"):
            return any(code in text for text in _strings(json.loads(source)))
        if name.endswith(".jsonl"):
            return any(code in text for line in source.splitlines() if line.strip() for text in _strings(json.loads(line)))
    except ValueError:
        pass
    return False
