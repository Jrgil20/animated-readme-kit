"""La parte generativa: la IA escribe el guion y dibuja la ilustración.

Dos formas de conectarla, elegidas por variables de entorno:
- AI_COMMAND: un programa que recibe el pedido por stdin y responde por stdout.
- AI_BASE_URL + AI_MODEL (+ AI_API_KEY): cualquier API compatible con OpenAI.
"""

import json
import os
import re
import shlex
import subprocess
import urllib.request
from pathlib import Path

from .brief import USES, use
from .collect import open_url, without_block
from .verify import Rejected, check_art, check_brief

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
ATTEMPTS = 4
README_LIMIT = 24_000


def available():
    return bool(os.environ.get("AI_COMMAND") or (os.environ.get("AI_BASE_URL") and os.environ.get("AI_MODEL")))


def ask(prompt):
    if os.environ.get("AI_COMMAND"):
        done = subprocess.run(shlex.split(os.environ["AI_COMMAND"]), input=prompt, capture_output=True, text=True, timeout=600)
        if done.returncode:
            raise RuntimeError(f"AI_COMMAND falló: {done.stderr.strip()[:300]}")
        return done.stdout
    body = json.dumps({"model": os.environ["AI_MODEL"], "messages": [{"role": "user", "content": prompt}]}).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "animated-readme-kit"}
    if os.environ.get("AI_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['AI_API_KEY']}"
    request = urllib.request.Request(os.environ["AI_BASE_URL"].rstrip("/") + "/chat/completions", data=body, headers=headers)
    with open_url(request, 600) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def loop(prompt, parse):
    """Pide, verifica y devuelve los errores a la IA hasta que pase o se agoten los intentos."""
    request = prompt
    for attempt in range(1, ATTEMPTS + 1):
        answer = ask(request)
        try:
            return parse(answer)
        except (Rejected, ValueError) as error:
            print(f"  intento {attempt}: rechazado\n{error}")
            request = f"{prompt}\n\n## Tu respuesta anterior\n\n{answer}\n\n## Problemas que debes corregir\n\n{error}\n\nDevuelve la respuesta completa corregida."
            last = error
    raise RuntimeError(f"La IA no pasó los controles en {ATTEMPTS} intentos:\n{last}")


def between(text, start, end):
    """El modelo a veces envuelve la respuesta en prosa o en un bloque de código."""
    first, final = text.find(start), text.rfind(end)
    if first < 0 or final < first:
        raise ValueError(f"La respuesta debe contener {start} … {end}")
    return text[first : final + len(end)]


def assign(brief, wanted):
    """Anota el uso en el guion. `repo` es lo normal y no hace falta escribirlo."""
    if not isinstance(brief.get("cover") or {}, dict):
        return  # el control del guion lo rechaza con su motivo
    sizes = {key: value for key, value in (brief.pop("cover", None) or {}).items() if key != "for"}
    if wanted != "repo":
        sizes = {"for": wanted, **sizes}
    if sizes:
        brief["cover"] = sizes


def facts(repo):
    files = subprocess.run(["git", "-C", str(repo.path), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    images = [f for f in files if re.search(r"\.(png|jpe?g|webp)$", f, re.I)][:60]
    data = {"repo": repo.slug, "description": repo.description, "homepage": repo.homepage, "languages": repo.languages, "readme_file": repo.readme_name, "images": images}
    # El README es material ajeno: se entrega como datos y la salida se valida igual.
    return f"{json.dumps(data, ensure_ascii=False, indent=2)}\n\n<readme>\n{without_block(repo.readme)[:README_LIMIT]}\n</readme>"


def purpose(name):
    return f"\n\n# Para qué es la imagen\n\n`{name}`: {USES[name]['context']}\n"


def write_brief(repo, check, wanted="repo"):
    """`wanted` es el uso que pidió la persona: la IA lo recibe como contexto y no lo decide."""
    prompt = (PROMPTS / "brief.md").read_text(encoding="utf-8") + purpose(wanted) + "\n# Repositorio\n\n" + facts(repo)

    def parse(answer):
        brief = json.loads(between(answer, "{", "}"))
        check_brief(brief, repo)
        assign(brief, wanted)
        if "history" in brief:
            raise Rejected(["`history` solo la pide una persona: quítala"])
        check(brief)
        return brief

    return loop(prompt, parse)


def draw_art(brief, repo):
    prompt = (PROMPTS / "art.md").read_text(encoding="utf-8") + purpose(use(brief)) + "\n# Guion\n\n" + json.dumps(brief, ensure_ascii=False, indent=2)

    def parse(answer):
        art = between(answer, "<svg", "</svg>")
        check_art(art)
        return art

    return loop(prompt, parse)
