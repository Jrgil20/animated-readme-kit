"""python -m readme_kit dueño/repositorio"""

import argparse
import json
import sys
from pathlib import Path

from . import generate
from .assemble import write
from .brief import draft
from .collect import FOLDER, collect, from_checkout
from .scenes import SCENES, available, pick, render
from .verify import check_art, check_brief, check_files

ROOT = Path(__file__).resolve().parent.parent


def build(repo, brief, art, out):
    check_brief(brief, repo)
    if art:
        check_art(art)
    files = render(brief, repo, art)
    check_files(files)
    write(out, repo.readme_name, repo.readme, files, brief.get("links", []))
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(prog="readme_kit", description="README animado a partir de un repositorio de GitHub")
    parser.add_argument("repo", nargs="?", help="dueño/repositorio o su URL")
    parser.add_argument("--out", help="carpeta de salida (por defecto, out/<repositorio>)")
    parser.add_argument("--into", help="clon local donde escribir el README y las imágenes")
    parser.add_argument("--briefs", default=ROOT / "briefs", type=Path, help="carpeta de guiones e ilustraciones")
    parser.add_argument("--redo", action="store_true", help="pide a la IA un guion y una ilustración nuevos")
    parser.add_argument("--no-ai", action="store_true", help="borrador sin IA: guion deducido y fondo de plantilla")
    parser.add_argument("--scenes", help=f"escenas y orden, separadas por comas, o `all`: {', '.join(SCENES)}")
    parser.add_argument("--refresh", metavar="CARPETA", help="regenera sin IA las escenas de un clon que ya las tiene")
    parser.add_argument("--preview", action="store_true", help="captura las escenas con Chrome o Chromium")
    args = parser.parse_args(argv)
    if bool(args.repo) == bool(args.refresh):
        parser.error("indica dueño/repositorio, o --refresh CARPETA")
    try:
        refresh(args.refresh) if args.refresh else run(args)
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(f"Error: {error}")


def run(args):
    print("1/5 Leyendo el repositorio")
    repo = collect(args.repo, ROOT / ".cache")
    key = repo.slug.replace("/", "__")
    script, drawing = args.briefs / f"{key}.json", args.briefs / f"{key}.svg"
    args.briefs.mkdir(parents=True, exist_ok=True)

    print("2/5 Guion")
    if args.no_ai:
        brief, art = draft(repo), None
    else:
        if script.exists() and not args.redo:
            brief = json.loads(script.read_text(encoding="utf-8"))
        else:
            need_ai()
            brief = generate.write_brief(repo, lambda candidate: render(candidate, repo))
            script.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("3/5 Ilustración")
        if drawing.exists() and not args.redo:
            art = drawing.read_text(encoding="utf-8")
        else:
            need_ai()
            art = generate.draw_art(brief, repo)
            drawing.write_text(art + "\n", encoding="utf-8")

    print("4/5 Escenas y controles")
    if args.scenes:
        asked = [name.strip() for name in args.scenes.split(",") if name.strip()]
        if "history" in asked or asked == ["all"]:
            brief.setdefault("history", {})
        brief["scenes"] = available(brief) if asked == ["all"] else ["hero", *(name for name in asked if name != "hero")]
    out = Path(args.into or args.out or ROOT / "out" / key)
    if args.into and not (out / ".git").exists():
        raise ValueError(f"{out} no es un clon de git")
    if args.into:
        # Se respeta el README local, que puede tener cambios sin subir.
        local = out / repo.readme_name
        repo.readme = local.read_text(encoding="utf-8") if local.exists() else f"# {repo.name}\n"
    files = build(repo, brief, art, out)
    if args.into:
        # El guion y el dibujo viajan con el proyecto: así se puede actualizar sin IA.
        source = out / FOLDER / "source"
        source.mkdir(parents=True, exist_ok=True)
        (source / "brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if art:
            (source / "art.svg").write_text(art.strip() + "\n", encoding="utf-8")
    print(f"5/5 README listo en {out / repo.readme_name}")
    for name, svg in files.items():
        print(f"    {name:<22} {len(svg.encode()) / 1024:>7.1f} KB")
    left = [name for name in available(brief) if name not in pick(brief, repo)]
    if left:
        print(f"    Disponibles y no usadas: {', '.join(left)} (--scenes para cambiarlas)")
    print(f"    Fuente: {repo.slug}@{repo.commit[:7]}")
    if args.preview:
        from .preview import preview

        for path in preview(files, out / "preview"):
            print(f"    {path}")


def refresh(folder):
    """Sin IA: vuelve a comprobar las citas contra el README de hoy y redibuja. Si algo ya no es cierto, falla."""
    folder = Path(folder)
    source = folder / FOLDER / "source"
    if not (source / "brief.json").exists():
        raise ValueError(f"{source} no tiene guion; genera antes el README con --into")
    repo = from_checkout(folder)
    brief = json.loads((source / "brief.json").read_text(encoding="utf-8"))
    art = source / "art.svg"
    build(repo, brief, art.read_text(encoding="utf-8") if art.exists() else None, folder)
    print(f"Escenas al día: {repo.slug}@{repo.commit[:7]}")


def need_ai():
    if not generate.available():
        raise RuntimeError("falta la IA. Define AI_COMMAND, o AI_BASE_URL y AI_MODEL. Si trabajas con un agente, pídele que siga SKILL.md. Para un borrador sin IA: --no-ai")


if __name__ == "__main__":
    main()
