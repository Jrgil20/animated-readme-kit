"""Revisión visual: congela las animaciones en varios instantes y mide desbordes."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .verify import Rejected

CHROME = ["google-chrome", "chromium", "chromium-browser", "google-chrome-stable", "chrome"]
MEASURE = """
const bad=[];document.querySelectorAll('svg').forEach(s=>{if(s.parentElement.closest('svg'))return;const f=s.getBoundingClientRect();
s.querySelectorAll('text').forEach(t=>{const r=t.getBoundingClientRect();if(r.width&&(r.left<f.left+2||r.right>f.right-2||r.bottom>f.bottom||r.top<f.top))bad.push(s.id+': texto cortado: '+t.textContent.slice(0,60))});
const seen=[...s.querySelectorAll('text:not(.key)')].filter(t=>t.checkVisibility({opacityProperty:true})).map(t=>[t,t.getBoundingClientRect()]).filter(([,r])=>r.width);
seen.forEach(([a,p],i)=>seen.slice(i+1).forEach(([b,q])=>{const x=Math.min(p.right,q.right)-Math.max(p.left,q.left),y=Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top);
if(x>2&&y>6)bad.push(s.id+': textos encimados: '+a.textContent.slice(0,40)+' / '+b.textContent.slice(0,40))}))});
"""


def find_chrome():
    import os

    path = os.environ.get("CHROME") or next((shutil.which(name) for name in CHROME if shutil.which(name)), None)
    if not path:
        raise RuntimeError("--preview necesita Chrome o Chromium; indica su ruta en la variable CHROME")
    return path


def isolate(svg, name):
    """Varias escenas comparten página: cada una va en su propio documento."""
    return svg.replace("<svg ", f'<svg id="{name}" ', 1)


def page(svg, name, seconds):
    freeze = "" if seconds is None else (
        f"document.getAnimations().forEach(a=>{{a.pause();a.currentTime={seconds * 1000}}});"
        f"document.querySelectorAll('svg').forEach(s=>{{if(!s.ownerSVGElement){{s.pauseAnimations();s.setCurrentTime({seconds})}}}});"
    )
    return (
        "<!doctype html><meta charset=utf-8><style>body{margin:0;background:#0d1117}svg{display:block}</style>"
        f"{isolate(svg, name)}<script>{freeze}{MEASURE}document.body.dataset.bad=JSON.stringify(bad)</script>"
    )


def as_theme(svg, theme):
    """Fuerza un tema sin depender del que tenga el equipo."""
    return svg.replace("(prefers-color-scheme:light)", "all" if theme == "light" else "not all")


def as_language(svg, lang):
    """Lo mismo con el idioma."""
    return re.sub(r'systemLanguage="(\w+)"', lambda found: "" if found[1] == lang else 'systemLanguage=""', svg)


def chrome(binary, source, *extra):
    done = subprocess.run([binary, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", *extra, source.as_uri()], capture_output=True, text=True, timeout=90)
    return done.stdout


def preview(files, folder, moments=(0.6, 3, 6.5)):
    binary, folder = find_chrome(), Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    problems, shots = [], []
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "scene.html"
        for name, svg in files.items():
            w, h = (round(float(v)) for v in re.search(r'viewBox="0 0 (\S+) ([^"]+)"', svg).groups())
            stem = name.removesuffix(".svg")
            languages = sorted(set(re.findall(r'systemLanguage="(\w+)"', svg)) | ({"en"} if "<switch>" in svg else set()))
            for lang in languages:
                target = folder / f"{stem}-{lang}.png"
                source.write_text(page(as_theme(as_language(svg, lang), "dark"), stem, moments[-1]), encoding="utf-8")
                chrome(binary, source, f"--window-size={max(w, 500)},{h}", "--force-device-scale-factor=2", f"--screenshot={target}")
                shots.append(target)
            for moment, theme in [*((moment, "dark") for moment in moments), (moments[-1], "light")]:
                source.write_text(page(as_theme(svg, theme), stem, moment), encoding="utf-8")
                target = folder / f"{stem}-{'light' if theme == 'light' else f'{moment:g}s'}.png"
                chrome(binary, source, f"--window-size={max(w, 500)},{h}", "--force-device-scale-factor=2", f"--screenshot={target}")
                shots.append(target)
            for lang in languages or [None]:
                source.write_text(page(as_language(svg, lang), stem, moments[-1]), encoding="utf-8")
                dom = chrome(binary, source, f"--window-size={max(w, 500)},{h}", "--dump-dom")
                found = re.search(r'data-bad="([^"]*)"', dom)
                if not found:
                    raise RuntimeError("Chrome no pudo medir la escena")
                problems += json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    if problems:
        raise Rejected([problem for problem in dict.fromkeys(problems)])
    return shots
