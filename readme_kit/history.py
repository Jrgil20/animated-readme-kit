"""La historia del proyecto según git. Estas cifras las calcula el código: la IA no las escribe."""

import subprocess
from collections import Counter
from datetime import date

MOST = 24
REFRESH = "chore: README animado al día"
MONTHS = {
    "es": "ene feb mar abr may jun jul ago sep oct nov dic".split(),
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
}
UNITS = {
    "es": {"day": ("día", "días"), "month": ("mes", "meses"), "year": ("año", "años"), "with": "con actividad"},
    "en": {"day": ("active day", "active days"), "month": ("active month", "active months"), "year": ("active year", "active years"), "with": ""},
}


def _git(path, *args):
    done = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise RuntimeError(f"No se pudo leer la historia: {done.stderr.strip()[:200]}")
    return done.stdout.strip()


def commit_days(path):
    """Días de los commits de la rama actual, sin fusiones ni las actualizaciones de este mismo kit."""
    if _git(path, "rev-parse", "--is-shallow-repository") == "true":
        raise ValueError("la copia del repositorio no trae su historia completa; en GitHub Actions usa `fetch-depth: 0`")
    log = _git(path, "log", "--no-merges", "--invert-grep", f"--grep=^{REFRESH}", "--format=%as", "HEAD")
    return [date.fromisoformat(day) for day in log.splitlines()]


def buckets(days):
    """Una torre por día activo; si son demasiados, por mes o por año. Los periodos sin commits no se dibujan."""
    for unit, key in (("day", lambda d: (d.year, d.month, d.day)), ("month", lambda d: (d.year, d.month)), ("year", lambda d: (d.year,))):
        count = Counter(key(day) for day in days)
        if len(count) <= MOST:
            break
    return unit, sorted(count.items())


def name(key, lang, year=False):
    if len(key) == 1:
        return str(key[0])
    month = MONTHS[lang][key[1] - 1]
    if len(key) == 2:
        return f"{month} {key[0]}"
    text = f"{key[2]} {month}" if lang == "es" else f"{month} {key[2]}"
    return f"{text} {key[0]}" if year else text
