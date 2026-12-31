"""Paso 1: clona el repositorio y reúne hechos. Nunca ejecuta su código."""

import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
START, END = "<!-- animated-readme:start -->", "<!-- animated-readme:end -->"
MARK = re.compile(r"<!-- animated-readme:(start|end)(?: ([a-z]+))? -->")
FOLDER = "assets/readme"


@dataclass
class Repo:
    slug: str
    path: Path
    commit: str
    description: str = ""
    homepage: str = ""
    languages: dict = field(default_factory=dict)
    readme: str = ""
    readme_name: str = "README.md"
    raw: str = ""  # el README con sus finales de línea originales; `readme` los lleva normalizados

    @property
    def name(self):
        return self.slug.split("/")[1]


def parse_slug(value):
    slug = re.sub(r"^(https?://github\.com/|git@github\.com:)", "", value.strip()).rstrip("/")
    slug = re.sub(r"\.git$", "", slug)
    if not SLUG.match(slug) or slug.split("/")[1] in {".", ".."}:
        raise ValueError(f"No es un repositorio de GitHub: {value}")
    return slug


def safe_file(root, relative):
    """Devuelve un archivo del repositorio, o None si no existe o se sale de él."""
    root = Path(root).resolve()
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or ".git" in target.relative_to(root).parts:
        return None
    return target if target.is_file() else None


def markdown_lines(text):
    """(línea, es_código), con vallas y código sangrado como los lee GitHub, también dentro de listas."""
    fence, paragraph, margins = None, False, []  # `margins`: dónde empieza el texto de cada lista abierta
    for line in text.splitlines(keepends=True):
        wide = line.expandtabs(4)
        bare = wide.strip()
        indent = len(wide) - len(wide.lstrip())
        if not bare:
            paragraph = False
            yield line, fence is not None
            continue
        if fence and indent < fence[1]:
            fence = None  # La lista que contenía la valla terminó.
        if fence:
            if indent - fence[1] < 4 and re.fullmatch(re.escape(fence[0]) + f"{re.escape(fence[0][0])}*", bare):
                fence = None
            yield line, True
            continue
        item = re.match(r"\s*(?:[-*+]|\d{1,9}[.)])(?: |$)", wide)
        # Un párrafo de la lista puede seguir sin sangría; una valla, un título, una cita o HTML la cierran.
        breaks = item or not paragraph or bare.startswith(("```", "~~~", "#", ">", "<"))
        while margins and indent < margins[-1] and breaks:
            margins.pop()
        margin = margins[-1] if margins else 0
        if indent - margin >= 4:
            yield line, not paragraph
            continue
        while item:
            rest = wide[item.end() :]
            gap = len(rest) - len(rest.lstrip())
            margin = item.end() + (gap if gap < 4 else 0)
            margins.append(margin)
            bare = rest.strip()
            item = re.compile(r"(?:[-*+]|\d{1,9}[.)])(?: |$)").match(wide, margin) if bare else None
        mark = re.match(r"(`{3,}|~{3,})(.*)", bare)
        if mark and not (mark[1][0] == "`" and "`" in mark[2]):
            fence, paragraph = (mark[1], margin), False
            yield line, True
        else:
            paragraph = bool(bare) and not bare.startswith("#")
            yield line, False


def blocks(readme):
    """(escena, inicio, fin) de cada bloque del kit; la portada va sin nombre. Las marcas con sangría o en código son un ejemplo."""
    found, at = [], 1 if readme.startswith("\ufeff") else 0
    for line, code in markdown_lines(readme[at:]):
        mark = None if code else MARK.fullmatch(line.rstrip())
        if mark:
            found.append((mark[1], mark[2], at, at + len(line.rstrip("\r\n"))))
        at += len(line)
    pairs = list(zip(found[::2], found[1::2]))
    names = [first[1] for first, _ in pairs]
    if len(found) % 2 or len(set(names)) != len(names) or any((a[0], b[0]) != ("start", "end") or a[1] != b[1] for a, b in pairs):
        raise ValueError("las marcas animated-readme del README están incompletas, repetidas o al revés; deja una pareja por bloque")
    return [(first[1], first[2], last[3]) for first, last in pairs]


def without_block(readme):
    """El README sin lo que insertó el kit: una escena no puede ser la prueba de sí misma."""
    for _, start, end in reversed(blocks(readme)):
        readme = readme[:start] + readme[end:]
    return readme


class SameHost(urllib.request.HTTPRedirectHandler):
    """Una redirección a otro servidor se llevaría la clave en la cabecera."""

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(request.full_url), urllib.parse.urlsplit(newurl)
        if (old.scheme, old.netloc) != (new.scheme, new.netloc):
            raise RuntimeError(f"{old.netloc} redirige a otro servidor ({new.netloc}); no se siguió para no entregarle la clave")
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def open_url(request, timeout):
    return urllib.request.build_opener(SameHost).open(request, timeout=timeout)


def _run(*args, **kwargs):
    done = subprocess.run(args, capture_output=True, text=True, timeout=300, **kwargs)
    if done.returncode:
        raise RuntimeError(f"Falló {args[0]} {args[1]}: {done.stderr.strip()[:300]}")
    return done.stdout.strip()


def api(path):
    """GitHub CLI si está disponible (sirve para privados); si no, la API pública."""
    if shutil.which("gh"):
        return json.loads(_run("gh", "api", path))
    headers = {"User-Agent": "animated-readme-kit"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    request = urllib.request.Request(f"https://api.github.com/{path}", headers=headers)
    with open_url(request, 30) as response:
        return json.load(response)


def find_readme(path):
    """El README de la carpeta de trabajo, esté o no añadido a git."""
    names = sorted(p.name for p in Path(path).iterdir() if p.is_file() and p.name.lower().split(".")[0] == "readme")
    markdown = [name for name in names if name.lower() == "readme.md"]
    if len(markdown) > 1:
        raise ValueError(f"hay más de un README: {', '.join(markdown)}; deja uno")
    if not markdown and names:
        raise ValueError(f"el README es {names[0]} y el kit solo trabaja con Markdown; conviértelo a README.md")
    return markdown[0] if markdown else None


def inspect(slug, path, meta=None, languages=None):
    """Arma los hechos a partir de un clon que ya existe."""
    path = Path(path).resolve()
    if subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True).returncode:
        raise ValueError(f"{slug} no tiene commits todavía; haz el primero y vuelve a intentarlo")
    name = find_readme(path)
    readme_file = safe_file(path, name) if name else None
    if name and readme_file is None:
        raise ValueError(f"{name} es un enlace que sale del repositorio")
    try:
        raw = readme_file.read_bytes().decode("utf-8") if readme_file else ""
    except UnicodeDecodeError:
        raise ValueError(f"{name} no está en UTF-8; conviértelo para no perder caracteres") from None
    meta = meta or {}
    return Repo(
        slug=slug,
        path=path,
        commit=_run("git", "-C", str(path), "rev-parse", "HEAD"),
        description=meta.get("description") or "",
        homepage=meta.get("homepage") or "",
        languages=languages or {},
        readme=raw.removeprefix("\ufeff").replace("\r\n", "\n"),
        readme_name=name or "README.md",
        raw=raw,
    )


def from_checkout(path, expected=None):
    """Los mismos hechos, a partir de la carpeta donde se va a escribir."""
    path = Path(path).resolve()
    if not (path / ".git").exists():
        raise ValueError(f"{path} no es un clon de git")
    slug = None if expected else os.environ.get("GITHUB_REPOSITORY")
    if not slug:
        remote = subprocess.run(["git", "-C", str(path), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        if not remote and not expected:
            raise ValueError(f"{path} no tiene remoto `origin`: no se sabe de qué repositorio es")
        slug = parse_slug(remote) if remote else expected
    if expected and slug.casefold() != expected.casefold():
        raise ValueError(f"{path} es un clon de {slug}, no de {expected}")
    return inspect(slug, path, api(f"repos/{slug}"), api(f"repos/{slug}/languages"))


def collect(value, cache):
    slug = parse_slug(value)
    target = Path(cache) / slug.replace("/", "__")
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0"}
    _run("git", "clone", "--quiet", "--filter=blob:none", f"https://github.com/{slug}.git", str(target), env=env)
    return inspect(slug, target, api(f"repos/{slug}"), api(f"repos/{slug}/languages"))
