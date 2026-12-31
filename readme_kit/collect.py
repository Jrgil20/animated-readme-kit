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
    """(línea, es_código), con vallas y código sangrado como los lee GitHub."""
    fence, paragraph, listed = None, False, False
    for line in text.splitlines(keepends=True):
        bare = line.strip()
        indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())
        mark = re.match(r"\s*(`{3,}|~{3,})(.*)", line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = None
            yield line, True
        elif mark and (indent < 4 or listed) and not (mark[1][0] == "`" and "`" in mark[2]):
            fence, paragraph = mark[1], False
            yield line, True
        elif bare and indent >= 4 and not paragraph and not listed:
            yield line, True
        else:
            if bare:
                listed = bool(re.match(r"\s*(?:[-*+]|\d+[.)])\s", line)) or (listed and (indent >= 2 or paragraph))
            paragraph = bool(bare) and not bare.startswith("#")
            yield line, False


def split_block(readme):
    """(antes, después) del bloque del kit, o None si no hay. Las marcas dentro de un ejemplo de código no cuentan."""
    found, at = [], 0
    for line, code in markdown_lines(readme):
        if not code and line.strip() in (START, END):
            found.append((line.strip(), at, at + len(line.rstrip("\r\n"))))
        at += len(line)
    if not found:
        return None
    if [mark for mark, _, _ in found] != [START, END]:
        raise ValueError("las marcas animated-readme del README están incompletas, repetidas o al revés; déjalas en una sola pareja")
    return readme[: found[0][1]], readme[found[1][2] :]


def without_block(readme):
    """El README sin lo que insertó el kit: una escena no puede ser la prueba de sí misma."""
    parts = split_block(readme)
    return "".join(parts) if parts else readme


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
        readme=raw.replace("\r\n", "\n"),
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
