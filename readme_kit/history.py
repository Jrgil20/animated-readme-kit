"""La historia del proyecto según git. Estas cifras las calcula el código: la IA no las escribe."""

import subprocess
from collections import Counter
from datetime import date, timedelta

MOST = 24
REFRESH = "chore: README animado al día"
MONTHS = {
    "es": "ene feb mar abr may jun jul ago sep oct nov dic".split(),
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
}
UNITS = {
    "es": {"day": ("día", "días"), "week": ("semana", "semanas"), "month": ("mes", "meses"), "year": ("año", "años"), "with": "con actividad"},
    "en": {"day": ("active day", "active days"), "week": ("active week", "active weeks"), "month": ("active month", "active months"), "year": ("active year", "active years"), "with": ""},
}


def _git(path, *args):
    done = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise RuntimeError(f"No se pudo leer la historia: {done.stderr.strip()[:200]}")
    return done.stdout.rstrip("\n")


def commit_days(path):
    """Días de los commits de la rama actual, sin fusiones ni las actualizaciones de este mismo kit."""
    if _git(path, "rev-parse", "--is-shallow-repository") == "true":
        raise ValueError("la copia del repositorio no trae su historia completa; en GitHub Actions usa `fetch-depth: 0`")
    log = _git(path, "log", "--no-merges", "--format=%as%x09%s", "HEAD")
    # %as es el día en el calendario de quien hizo el commit.
    return [date.fromisoformat(day) for day, subject in (line.split("\t", 1) for line in log.splitlines()) if subject != REFRESH]


def buckets(days):
    """Una torre por día activo; si son demasiados, por semana, mes o años. Los periodos sin commits no se dibujan."""
    if len(set(days)) < 3:
        raise ValueError("`history` necesita commits en 3 días distintos o más")
    span = max(days).year - min(days).year + 1
    step = -(-span // MOST)
    first = min(days).year
    keys = (
        ("day", lambda d: d),
        ("week", lambda d: d - timedelta(days=d.weekday())),
        ("month", lambda d: d.replace(day=1)),
        ("year", lambda d: date(first + (d.year - first) // step * step, 1, 1)),
    )
    for unit, key in keys:
        count = Counter(key(day) for day in days)
        if len(count) <= MOST:
            return unit, step if unit == "year" else 1, sorted(count.items())


def name(unit, step, start, lang, year=False):
    month = MONTHS[lang][start.month - 1]
    if unit == "year":
        return str(start.year) if step == 1 else f"{start.year}–{start.year + step - 1}"
    if unit == "month":
        return f"{month} {start.year}"
    text = f"{start.day} {month}" if lang == "es" else f"{month} {start.day}"
    if unit == "week" and year:
        text = f"semana del {text}" if lang == "es" else f"week of {text}"
    return f"{text} {start.year}" if year else text
