"""Paso 1: clona el repositorio y reúne hechos. Nunca ejecuta su código."""

import json
import os
import re
import shutil
import subprocess
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
START, END = "<!-- animated-readme:start -->", "<!-- animated-readme:end -->"
FOLDER = "assets/readme"
TEST_FILE = re.compile(r"(\.test\.|\.spec\.|_test\.|(^|/)test_)")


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
    tests: int = 0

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


def without_block(readme):
    """El README sin lo que insertó el kit: una escena no puede ser la prueba de sí misma."""
    if START in readme and END in readme:
        before, rest = readme.split(START, 1)
        return before + rest.split(END, 1)[1]
    return readme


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
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def inspect(slug, path, meta=None, languages=None):
    """Arma los hechos a partir de un clon que ya existe."""
    path = Path(path)
    files = _run("git", "-C", str(path), "ls-files").splitlines()
    name = next((f for f in files if f.lower() == "readme.md"), None)
    readme_file = safe_file(path, name) if name else None
    meta = meta or {}
    return Repo(
        slug=slug,
        path=path,
        commit=_run("git", "-C", str(path), "rev-parse", "HEAD"),
        description=meta.get("description") or "",
        homepage=meta.get("homepage") or "",
        languages=languages or {},
        readme=readme_file.read_text(encoding="utf-8", errors="replace") if readme_file else "",
        readme_name=name or "README.md",
        tests=sum(bool(TEST_FILE.search(f)) for f in files),
    )


def from_checkout(path):
    """Los mismos hechos, a partir de la carpeta de trabajo de quien ejecuta el kit."""
    path = Path(path).resolve()
    slug = os.environ.get("GITHUB_REPOSITORY") or parse_slug(_run("git", "-C", str(path), "remote", "get-url", "origin"))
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
